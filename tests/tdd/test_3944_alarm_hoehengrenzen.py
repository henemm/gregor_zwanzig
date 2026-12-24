"""TDD RED -- Alarm bei Nullgrad- und Schneefallgrenze nach Farbwechsel (#3944).

SPEC: docs/specs/fast/feat-3944-alarm-hoehengrenzen.md (AC-1 bis AC-12), Teil
von docs/specs/modules/feat_2799_s7_ampel_weitere.md (AC-13/14/17/19/24/25).

Gemessen an der Wirkstelle: echte Einstiege ``TripAlertService
.check_and_send_alerts`` und ``CompareAlertService.check_all_compare_presets``
mit Fixture-Wetter; gelesen wird, was an den vier Kanal-Ausgaengen ankommt
(``tests/helpers/kanal_fake_transporte.py``: lokale Gegenstellen) bzw. was in
der ``mail_sink``-Naht landet. Kein ``Mock()``/``patch()``/``MagicMock``, kein
Netz; jede Kennung ist ein frischer Nutzer.

Vorlage Alpen-Trekking, relativ zur hoechsten Stelle: Nullgradgrenze unten rot
< -300, orange < 0, gelb < 300; Schneefallgrenze unten rot < -500, orange < 0,
gelb < 300. Skitouren: Nullgradgrenze oben gelb >= 300, orange >= 800, rot >=
1500. „Alarm ab" ist ueberall Orange.
"""
from __future__ import annotations

import email
import importlib.util
import json
import re
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest
from freezegun import freeze_time

from app.loader import get_data_dir, save_location
from app.models import (
    ForecastDataPoint, ForecastMeta, MetricConfig, NormalizedTimeseries, Provider,
    SegmentWeatherSummary, TripReportConfig, UnifiedWeatherDisplayConfig,
)
from app.trip import Stage, Trip, Waypoint
from app.user import SavedLocation
from output.renderers.email.design_tokens import tone_css

from tests.helpers.alert_log_fixtures import (
    LAT, LON, clean_compare_user, compare_data_root, read_log, settings_email_only, weather,
)
from tests.helpers.briefing_zeiten import briefing_zeiten_fuer_trip
from tests.helpers.compare_briefings import write_compare_briefings
from tests.helpers.kanal_fake_transporte import (
    KANAELE, KanalRig, kanal_auswahl, premium_profil_schreiben, premium_rueckadresse,
)
from tests.helpers.ortstag import ortstag
from tests.tdd._gsm7_charset import assert_gsm7_clean

WURZEL = Path(__file__).resolve().parents[2]
PRESET = "cp-3944"
#: Feste Uhr für die Prüfer-Tests mit drei Stundenzeilen: ab 22 Uhr UTC liefen
#: sie sonst über Mitternacht, und das lehnt der Prüfer ab (#3954).
VORMITTAG = "2026-12-23T09:00:00+00:00"
FZ, SL = "freezing_level_m", "snowfall_limit_m"
#: Feld -> (Katalog-ID, Name DE, Name EN, SMS-Kuerzel, Symbol)
GRENZE = {
    FZ: ("freezing_level", "Nullgradgrenze", "Freezing lvl", "FZ", "🏔️"),
    SL: ("snowfall_limit", "Schneefallgrenze", "Snow line", "SL", "🌨️"),
}


def _uid(tag: str) -> str:
    return f"tdd-3944-{tag}-{uuid.uuid4().hex[:6]}"


@pytest.fixture
def rig(monkeypatch):
    r = KanalRig(monkeypatch)
    yield r
    r.stoppen()


# ───────────────────────────── Wetter und Trip ───────────────────────────────

def _reihe(werte: dict, faktor: dict | None = None) -> NormalizedTimeseries:
    """Drei Stunden ab der laufenden; jede traegt die Werte aus ``werte``.
    ``faktor`` = {Stundenindex: Wert} ueberschreibt einzelne Stunden."""
    start = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    punkte = []
    for i in range(3):
        felder = {k: v for k, v in werte.items() if k in (FZ, SL)}
        for k in felder:
            felder[k] = (faktor or {}).get(i, felder[k])
        punkte.append(ForecastDataPoint(ts=start + timedelta(hours=i), t2m_c=5.0, **felder))
    return NormalizedTimeseries(
        meta=ForecastMeta(provider=Provider.OPENMETEO, model="test", grid_res_km=1.0),
        data=punkte,
    )


def _wetter(werte: dict, faktor: dict | None = None):
    sw = weather(1, **werte)
    sw.timeseries = _reihe(werte, faktor)
    return sw


def _trip(trip_id: str, *, hoehen=(1000, 2400), template: str = "alpen-trekking",
          metrics=("freezing_level",), kanaele=KANAELE, levels: dict | None = None) -> Trip:
    heute = ortstag(LAT, LON)
    stage = Stage(id="T1", name="Tag 1", date=heute, waypoints=[
        Waypoint(id=f"G{i}", name=f"P{i}", lat=LAT, lon=LON + i / 100, elevation_m=h)
        for i, h in enumerate(hoehen)])
    # Eine zweite, viel hoehere Etappe: ihre Hoehe darf nie zaehlen.
    morgen = Stage(id="T2", name="Tag 2", date=heute + timedelta(days=1), waypoints=[
        Waypoint(id="H1", name="Hoch", lat=LAT, lon=LON, elevation_m=4500)])
    trip = Trip(
        id=trip_id, name="Hoehen", stages=[stage, morgen], official_warnings=None, corridors=[],
        display_config=UnifiedWeatherDisplayConfig(
            trip_id=trip_id,
            metrics=[MetricConfig(metric_id=m, enabled=True) for m in metrics],
            metric_alert_levels=levels,
            ampel={"template": template},
        ),
    )
    frueh, abend = briefing_zeiten_fuer_trip(trip)
    trip.report_config = TripReportConfig(
        trip_id=trip_id, send_email=True, alert_on_changes=True,
        morning_time=frueh, evening_time=abend,
    )
    trip.alert_cooldown_minutes = 0
    trip.official_alert_triggers_enabled = False
    trip.alert_channels = kanal_auswahl(*kanaele)
    trip.alert_channel_thresholds = {"sms": "LOW", "premium_sms": "LOW"}
    return trip


def _profil(uid: str) -> None:
    pfad = get_data_dir(uid) / "user.json"
    if not pfad.exists():
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_text(json.dumps({"tier": "premium"}))


def _mails(uid: str, trip: Trip, alt: dict, neu: dict) -> list[tuple[str, str]]:
    """Ein Alarm-Lauf nur per E-Mail; ``(Betreff, Klartext)`` je Zustellung."""
    from services.trip_alert import TripAlertService

    _profil(uid)
    trip.alert_channels = kanal_auswahl("email")
    mails: list[tuple[str, str]] = []
    TripAlertService(
        settings=settings_email_only(), user_id=uid, throttle_hours=0,
        mail_sink=lambda subject, body, **_kw: mails.append((subject, body)),
    ).check_and_send_alerts(trip, [_wetter(alt)], fresh_weather=[_wetter(neu)])
    return mails


def _sprache(uid: str, lang: str) -> None:
    pfad = get_data_dir(uid) / "user.json"
    profil = json.loads(pfad.read_text())
    profil["language"] = lang
    pfad.write_text(json.dumps(profil))


def _rig_trip(rig: KanalRig, uid: str, trip: Trip, alt, neu, lang: str = "de") -> None:
    from services.trip_alert import TripAlertService

    jetzt = datetime.now(timezone.utc)
    premium_profil_schreiben(uid, reply_at=jetzt - timedelta(minutes=5))
    _sprache(uid, lang)
    TripAlertService(
        settings=rig.settings(premium_reply_at=jetzt - timedelta(minutes=5)),
        user_id=uid, throttle_hours=0,
    ).check_and_send_alerts(trip, [_wetter(alt)], fresh_weather=[_wetter(neu)])


def _mail(rig: KanalRig) -> email.message.Message:
    assert rig.angenommen["email"], f"E-Mail nicht zugestellt: {rig!r}"
    return email.message_from_string(rig.angenommen["email"][-1]["roh"])


def _texte(rig: KanalRig) -> dict[str, str]:
    for kanal in KANAELE:
        assert rig.angenommen[kanal], f"{kanal} nicht zugestellt: {rig!r}"
    teile = {t.get_content_type(): t.get_payload(decode=True).decode()
             for t in _mail(rig).walk() if not t.is_multipart()}
    return {
        "html": teile["text/html"], "email": teile["text/plain"],
        "telegram": "\n".join(n["text"] for n in rig.angenommen["telegram"]),
        "sms": rig.angenommen["sms"][-1]["text"],
        "premium_sms": rig.angenommen["premium_sms"][-1]["text"],
    }


def _eintraege(uid: str) -> list[dict]:
    log = read_log(uid)
    return [e for e in log["entries"] + log["not_delivered"] if (e.get("changes_count") or 0) > 0]


# ──────────────────────────────── Vergleich ──────────────────────────────────

class _Quelle:
    """Deterministische Wetterquelle je Ort (DI-Naht ``weather_source``)."""

    def __init__(self, je_ort: dict[str, dict], spaet: dict | None = None) -> None:
        self._je_ort = je_ort
        self._spaet = spaet  # Stundenwerte nach dem Ende des Tagesfensters

    def fetch(self, point_id, lat, lon, start_hour=None, end_hour=None,
              elevation_m=None, user_id=None, target_date=None):
        from services.point_weather import PointWeatherData

        werte = self._je_ort[point_id]
        reihe = _reihe(werte)
        start = reihe.data[0].ts
        if self._spaet:
            reihe.data.append(ForecastDataPoint(
                ts=start + timedelta(hours=6), t2m_c=5.0, **self._spaet))
        return PointWeatherData(
            id=point_id, name=point_id, lat=lat, lon=lon, timeseries=reihe,
            aggregated=SegmentWeatherSummary(**werte),
            fenster=(start, start + timedelta(hours=3)),  # wie CompareLocationWeatherSource
            fetched_at=datetime.now(timezone.utc), provider="tdd-3944",
        )


def _preset(uid: str, hoehen: dict[str, int | None], auswahl: list[str],
            template: str = "alpen-trekking") -> dict:
    return {
        "id": PRESET, "name": "Vergleich 3944", "user_id": uid,
        "location_ids": list(hoehen), "schedule": "daily", "weekday": 4,
        "profil": "ALLGEMEIN", "hour_from": 9, "hour_to": 16,
        "empfaenger": [], "created_at": "2026-11-01T00:00:00Z",
        "alert_cooldown_minutes": 0,
        "alert_channels": kanal_auswahl(*KANAELE),
        "alert_channel_thresholds": {k: "LOW" for k in KANAELE if k != "email"},
        **{f"send_{k}": True for k in KANAELE if k != "email"},
        "display_config": {"active_metrics": auswahl, "ampel": {"template": template}},
    }


def _vergleich(rig: KanalRig, uid: str, hoehen: dict[str, int | None], alt: dict, neu: dict,
               auswahl: list[str], lang: str = "de", spaet: tuple = (None, None)) -> dict:
    """Echter Orte-Lauf; ``hoehen`` = {Ortskennung: Hoehe}, Ortsname = „Ort <id>".
    ``spaet`` = (alte, neue) Stundenwerte nach dem Ende des Tagesfensters."""
    from services.compare_alert import CompareAlertService
    from services.compare_weather_snapshot import CompareWeatherSnapshotService

    clean_compare_user(uid)
    for lid, hoehe in hoehen.items():
        save_location(SavedLocation(id=lid, name=f"Ort {lid}", lat=LAT, lon=LON,
                                    elevation_m=hoehe), user_id=uid)
    preset = _preset(uid, hoehen, auswahl)
    write_compare_briefings(compare_data_root() / uid, [preset])
    premium_profil_schreiben(uid, reply_at=datetime.now(timezone.utc) - timedelta(minutes=5))
    _sprache(uid, lang)
    anker = _Quelle({lid: alt for lid in hoehen}, spaet[0])
    for lid in hoehen:
        CompareWeatherSnapshotService(user_id=uid).save(PRESET, lid, anker.fetch(lid, LAT, LON))
    CompareAlertService(
        settings=rig.settings(premium_reply_at=datetime.now(timezone.utc) - timedelta(minutes=5)),
        user_id=uid, weather_source=_Quelle({lid: neu for lid in hoehen}, spaet[1]),
    ).check_all_compare_presets()
    return preset


# ═════════════════ AC-1 / AC-3 — Farbwechsel in allen vier Kanaelen ══════════

@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("feld", [FZ, SL])
def test_ac1_ac3_ac9_farbwechsel_alarmiert_einmal_in_allen_vier_kanaelen(rig, feld, lang):
    """AC-1/AC-3 GIVEN hoechste Stelle 2400 m, Vorlage Alpen-Trekking / WHEN
    die Grenze von 2500 (gelb) auf 2300 m (orange) faellt / THEN genau EIN
    Alarm mit Stufe orange auf allen vier Kanaelen, keiner aus der Δ-Logik.
    AC-9: Hoehen in m ueber Meer, kein Abstand zur Bezugshoehe (±100)."""
    mid, de, en, kuerzel, symbol = GRENZE[feld]
    uid = _uid("ac1")
    _rig_trip(rig, uid, _trip("t-ac1", metrics=(mid,)), {feld: 2500}, {feld: 2300}, lang)
    texte = _texte(rig)
    for kanal in KANAELE:
        assert rig.anzahl_angenommen(kanal) == 1, rig
    eintraege = _eintraege(uid)
    assert len(eintraege) == 1 and eintraege[0]["changes_count"] == 1, eintraege
    assert eintraege[0]["severity"] == "MODERATE", eintraege

    von, bis = ("2.500 m", "2.300 m") if lang == "de" else ("2,500 m", "2,300 m")
    satz = (f"{de} von gelb auf orange verschärft: {von} → {bis}" if lang == "de"
            else f"{en} worsened from yellow to orange: {von} → {bis}")
    for kanal in ("html", "email", "telegram"):
        assert satz in texte[kanal], f"{kanal}/{lang}: {satz!r} fehlt in {texte[kanal]!r}"
        klar = re.sub(r"<[^>]+>", " ", texte[kanal])
        assert re.search(r"\d\d:\d\d\W+2500\W+2300\b", klar), f"{kanal}: Stundenzeile {klar!r}"
        assert not re.search(r"(?<![\d.,])[+−-]?100 ?m\b", texte[kanal]), texte[kanal]
    assert symbol in texte["telegram"], texte["telegram"]
    for kanal, grenze in (("sms", 140), ("premium_sms", 153)):
        assert f"{kuerzel}2500->2300:Y>O" in texte[kanal], texte[kanal]
        assert len(texte[kanal]) <= grenze, texte[kanal]
        assert_gsm7_clean(texte[kanal], f"{kanal}/{lang}")
    for kanal in ("html", "email"):  # Δ-Logik spricht von der Alarm-Schwelle
        assert "Alarm-Schwelle" not in texte[kanal] and "alert threshold" not in texte[kanal]


@pytest.mark.parametrize("feld", [FZ, SL])
def test_ac1_zweiter_lauf_mit_gleichem_wert_meldet_nichts(feld):
    uid = _uid("ac1b")
    trip = _trip("t-ac1b", metrics=(GRENZE[feld][0],))
    erst = _mails(uid, trip, {feld: 2500}, {feld: 2300})
    assert len(erst) == 1 and "von gelb auf orange" in erst[0][1], erst
    assert _mails(uid, trip, {feld: 2500}, {feld: 2300}) == []


# ═════════════════ AC-2 — Entwarnung, stumm im gruenen Bereich ═══════════════

def test_ac2_entwarnung_beim_rueckgang_unter_alarm_ab():
    uid = _uid("ac2")
    trip = _trip("t-ac2")
    assert len(_mails(uid, trip, {FZ: 2500}, {FZ: 2300})) == 1
    mails = _mails(uid, trip, {FZ: 2500}, {FZ: 2500})
    assert len(mails) == 1, mails
    assert "Entwarnung Nullgradgrenze: von orange auf gelb entspannt" in mails[0][1], mails


def test_ac2_grosse_hoehenaenderung_im_gruenen_meldet_nicht():
    """3900 -> 3300 m (beides ueber 2700 m, gruen): frueher Δ-Alarm (600 m)."""
    uid = _uid("ac2g")
    trip = _trip("t-ac2g", levels={"freezing_level": "sensibel"})
    assert _mails(uid, trip, {FZ: 3900}, {FZ: 3300}) == []
    assert _eintraege(uid) == []


def test_ac3_abgewaehlte_schneefallgrenze_alarmiert_nicht():
    uid = _uid("ac3")
    trip = _trip("t-ac3", metrics=("freezing_level",))
    assert _mails(uid, trip, {SL: 2500}, {SL: 2300}) == []
    trip.display_config.metrics.append(MetricConfig(metric_id="snowfall_limit", enabled=False))
    assert _mails(uid, trip, {SL: 2500}, {SL: 2300}) == []
    trip.display_config.metrics[-1] = MetricConfig(metric_id="snowfall_limit", enabled=True)
    assert len(_mails(uid, trip, {SL: 2500}, {SL: 2300})) == 1


# ═════════════════════ AC-4 — Skitouren: Grenzen oben ════════════════════════

def test_ac4_skitouren_alarmiert_bei_steigender_nullgradgrenze():
    uid = _uid("ac4")
    trip = _trip("t-ac4", template="skitouren")
    mails = _mails(uid, trip, {FZ: 2800}, {FZ: 3300})
    assert len(mails) == 1, mails
    assert "Nullgradgrenze von gelb auf orange verschärft: 2.800 m → 3.300 m" in mails[0][1], mails
    assert _eintraege(uid)[-1]["severity"] == "MODERATE"


@pytest.mark.parametrize("alt,neu", [(2800, 2300), (3300, 3250), (4500, 4000)])
def test_ac4_skitouren_sinkende_nullgradgrenze_alarmiert_nicht(alt, neu):
    uid = _uid("ac4s")
    assert _mails(uid, _trip("t-ac4s", template="skitouren"), {FZ: alt}, {FZ: neu}) == []


def test_ac4_skitouren_grosser_sprung_nach_oben_ist_weiter_rot():
    """Richtung des Sprungs folgt der Seite der erreichten Farbe (oben)."""
    uid = _uid("ac4j")
    mails = _mails(uid, _trip("t-ac4j", template="skitouren"), {FZ: 4000}, {FZ: 4400})
    assert len(mails) == 1 and "weiter rot, großer Sprung" in mails[0][1], mails


def test_ac4_ereigniszeit_nennt_die_stunde_mit_dem_schlechtesten_wert():
    """Skitouren: schlechteste Stunde ist die mit der HOECHSTEN Grenze."""
    from services.trip_alert import TripAlertService

    for template, werte, schlecht in (
        ("skitouren", (2800, 3300), {0: 3000, 1: 3600, 2: 3300}),
        ("alpen-trekking", (2500, 2300), {0: 2400, 1: 2100, 2: 2300}),
    ):
        uid = _uid("ac4t")
        trip = _trip("t-ac4t", template=template, kanaele=("email",))
        frisch = _wetter({FZ: werte[1]}, schlecht)
        TripAlertService(
            settings=settings_email_only(), user_id=uid, throttle_hours=0,
            mail_sink=lambda *_a, **_kw: None,
        ).check_and_send_alerts(trip, [_wetter({FZ: werte[0]})], fresh_weather=[frisch])
        eintrag = _eintraege(uid)[-1]
        soll = frisch.timeseries.data[1].ts.replace(tzinfo=timezone.utc)
        assert datetime.fromisoformat(eintrag["event_at"]) == soll, (template, eintrag)


def test_eigene_grenzen_auf_beiden_seiten_werden_beide_bewertet():
    """Seite „beide": eigene Ampel mit Grenzen unten UND oben, je ein Alarm."""
    grenzen = {"lower": {"red": -300, "orange": 0, "yellow": 300},
               "upper": {"yellow": 800, "orange": 1000, "red": 1500}}
    for neu, richtung in ((2300, "unten"), (3500, "oben")):
        uid = _uid("beide")
        trip = _trip("t-beide")
        trip.display_config.ampel = {
            "template": "alpen-trekking", "metrics": {"freezing_level": grenzen}}
        mails = _mails(uid, trip, {FZ: 2900}, {FZ: neu})
        assert len(mails) == 1 and "von grün auf orange" in mails[0][1], (richtung, mails)


# ═════════════════════ AC-5 — ohne Hoehe nur die Boeen ═══════════════════════

_STURZ_ALT = {FZ: 3500, SL: 3300, "gust_max_kmh": 20.0}
_STURZ_NEU = {FZ: 900, SL: 700, "gust_max_kmh": 60.0}


@pytest.mark.parametrize("hoehen", [(None, None), (None,), ()])
def test_ac5_etappe_ohne_hoehe_alarmiert_nur_die_boeen(hoehen):
    uid = _uid("ac5")
    trip = _trip("t-ac5", hoehen=hoehen, metrics=("freezing_level", "snowfall_limit", "gust"))
    mails = _mails(uid, trip, _STURZ_ALT, _STURZ_NEU)
    assert len(mails) == 1, mails
    text = "\n".join(mails[0])
    assert "Böen" in text and "Nullgrad" not in text and "Schneefall" not in text, text


def test_ac5_teils_fehlende_hoehe_nutzt_die_bekannten_wegpunkte():
    uid = _uid("ac5t")
    mails = _mails(uid, _trip("t-ac5t", hoehen=(None, 2400, 1000)), {FZ: 2500}, {FZ: 2300})
    assert len(mails) == 1 and "von gelb auf orange" in mails[0][1], mails


def test_ac5_ort_ohne_hoehe_alarmiert_nur_die_boeen(rig):
    uid = _uid("ac5o")
    try:
        _vergleich(rig, uid, {"a": None}, _STURZ_ALT, _STURZ_NEU, [FZ, SL, "gust_max_kmh"])
        texte = _texte(rig)
        assert "Böen" in texte["email"], texte["email"]
        for kanal, text in texte.items():
            assert "Nullgrad" not in text and "Schneefall" not in text, (kanal, text)
    finally:
        clean_compare_user(uid)


# ═════════════════════ AC-6 — 0 und fehlend sind kein Wert ═══════════════════

@pytest.mark.parametrize("alt,neu", [(2500, 0), (0, 2300), (0.4, 2300), (None, 2300), (2500, None)])
def test_ac6_schneefallgrenze_null_oder_fehlend_alarmiert_nicht(alt, neu):
    uid = _uid("ac6")
    trip = _trip("t-ac6", metrics=("snowfall_limit",))
    assert _mails(uid, trip, {SL: alt}, {SL: neu}) == []
    # Kontrolle im selben Aufbau: echte Werte alarmieren.
    assert len(_mails(uid, trip, {SL: 2500}, {SL: 2300})) == 1


def test_ac6_null_im_melde_gedaechtnis_ist_kein_vergleichswert():
    from services.alert_state import AlertStateService

    uid = _uid("ac6m")
    trip = _trip("t-ac6m", metrics=("snowfall_limit",))
    AlertStateService(user_id=uid).save(trip.id, {
        f"{SL}:1": {"last_reported_value": 0.0,
                    "reported_at": datetime.now(timezone.utc).isoformat()}})
    assert _mails(uid, trip, {SL: 2500}, {SL: 2300}) == []
    # 0 als Zahl waere rot: gelb danach ergaebe eine falsche Entwarnung.
    assert _mails(uid, trip, {SL: 2500}, {SL: 2500}) == []
    AlertStateService(user_id=uid).save(trip.id, {})
    assert len(_mails(uid, trip, {SL: 2500}, {SL: 2300})) == 1


@pytest.mark.parametrize("null", [0, 0.4])
def test_ac6_nullstunde_steht_nicht_in_der_nachricht(null):
    """Eine Stunde mit (gerundet) 0, also ohne Schneefall, ist weder
    „staerkste Stunde" noch eine Stundenzeile."""
    from services.trip_alert import TripAlertService

    uid = _uid("ac6h")
    trip = _trip("t-ac6h", metrics=("snowfall_limit",), kanaele=("email",))
    frisch = _wetter({SL: 2300}, {0: null, 1: 2300, 2: 2350})
    mails: list = []
    TripAlertService(
        settings=settings_email_only(), user_id=uid, throttle_hours=0,
        mail_sink=lambda subject, body, **_kw: mails.append(body),
    ).check_and_send_alerts(trip, [_wetter({SL: 2500})], fresh_weather=[frisch])
    assert len(mails) == 1, mails
    zeilen = re.findall(r"^\d\d:\d\d \| .*$", mails[0], re.M)
    assert [z[8:] for z in zeilen] == ["2500 → 2300", "2500 → 2350"], mails[0]
    ist = datetime.fromisoformat(_eintraege(uid)[-1]["event_at"])
    assert ist == frisch.timeseries.data[1].ts.replace(tzinfo=timezone.utc)


# ═════════════════════ AC-7 — zwei Nutzer, eigene Etappenhoehe ═══════════════

@pytest.mark.parametrize("reihenfolge", [("a", "b"), ("b", "a")])
def test_ac7_nur_der_nutzer_mit_stufenwechsel_bekommt_den_alarm(rig, reihenfolge):
    kennung = {"a": _uid("ac7-a"), "b": _uid("ac7-b")}
    hoehe = {"a": (1000, 2400), "b": (800, 1600)}
    for wer in reihenfolge:
        _rig_trip(rig, kennung[wer], _trip("t-ac7", hoehen=hoehe[wer]), {FZ: 2500}, {FZ: 2300})
    for kanal in KANAELE:
        assert rig.anzahl_versuche(kanal) == 1, rig
    assert rig.angenommen["premium_sms"][0]["to"] == premium_rueckadresse(kennung["a"])
    assert len(_eintraege(kennung["a"])) == 1
    assert _eintraege(kennung["b"]) == []


# ═════════════════════ AC-8 — Orte mit eigener Hoehe ═════════════════════════

def _toenung(html: str) -> list[str | None]:
    """Hintergrund der neuen Werte (2. Zahl) je Stundenzeile, in Reihenfolge."""
    out = []
    for zelle in re.findall(r"<td[^>]*>\d\d:\d\d</td><td[^>]*>(.*?)</td>", html):
        treffer = re.search(r"background:(#[0-9a-fA-F]{6})", zelle.split(" → ")[-1])
        out.append(treffer[1] if treffer else None)
    return out


@pytest.mark.parametrize("folge", [("a", "b"), ("b", "a")])
@pytest.mark.parametrize("feld", [FZ, SL])
def test_ac8_nur_der_hoehere_ort_wird_genannt(rig, feld, folge):
    uid = _uid("ac8")
    hoehe = {"a": 2400, "b": 1600}
    try:
        _vergleich(rig, uid, {o: hoehe[o] for o in folge}, {feld: 2500}, {feld: 2300}, [feld])
        texte = _texte(rig)
        for kanal in ("html", "email", "telegram"):
            assert "Ort a" in texte[kanal] and "Ort b" not in texte[kanal], texte[kanal]
        assert GRENZE[feld][3] + "2300:Y>O" in texte["sms"], texte["sms"]
        assert set(_toenung(texte["html"])) == {tone_css("orange")[0]}, texte["html"]
    finally:
        clean_compare_user(uid)


@pytest.mark.parametrize("folge", [("a", "b"), ("b", "a")])
def test_ac8_stundenzeilen_tragen_je_ort_die_farbe_nach_dessen_hoehe(rig, folge):
    """1350 m: Ort a (2400 m) rot, Ort b (1600 m) orange -- in EINER Mail."""
    uid = _uid("ac8f")
    hoehe, farbe = {"a": 2400, "b": 1600}, {"a": "red", "b": "orange"}
    try:
        _vergleich(rig, uid, {o: hoehe[o] for o in folge}, {FZ: 2500}, {FZ: 1350}, [FZ])
        html = _texte(rig)["html"]
        stellen = {o: html.index(f"Ort {o} · Nullgradgrenze") for o in folge}
        for ort in folge:
            ende = min([p for p in stellen.values() if p > stellen[ort]], default=len(html))
            ist = _toenung(html[stellen[ort]:ende])
            assert len(ist) == 3 and set(ist) == {tone_css(farbe[ort])[0]}, (ort, ist)
    finally:
        clean_compare_user(uid)


@pytest.mark.parametrize("feld", [FZ, SL])
def test_ac8_stundenzeilen_der_orte_bleiben_im_tagesfenster(rig, feld):
    """Eine Stunde nach dem Tagesfenster bestimmt den Alarm nicht und steht
    auch nicht in seinen Zeilen; andere Groessen (Boeen) bleiben ungefiltert."""
    uid = _uid("ac8w")
    try:
        _vergleich(
            rig, uid, {"a": 2400}, {feld: 2500, "gust_max_kmh": 20.0},
            {feld: 2300, "gust_max_kmh": 60.0}, [feld, "gust_max_kmh"],
            spaet=({feld: 2900, "gust_kmh": 20.0}, {feld: 1000, "gust_kmh": 60.0}))
        zeilen = re.findall(r"^\d\d:\d\d \| (.*)$", _texte(rig)["email"], re.M)
        assert sorted(zeilen) == ["20 → 60"] + ["2500 → 2300"] * 3, zeilen
    finally:
        clean_compare_user(uid)


# ═════════════════════ AC-9 — Alarm-Mail-Pruefer ═════════════════════════════

def _pruefer():
    pfad = WURZEL / ".claude" / "hooks" / "deviation_alert_mail_validator.py"
    spec = importlib.util.spec_from_file_location("deviation_validator_3944", pfad)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _trip_konfig(metrics, hoehen=(1000, 2400), template="alpen-trekking") -> dict:
    return {
        "id": "t", "name": "Hoehen",
        "stages": [{"id": "T1", "date": "2026-12-23", "waypoints": [
            {"id": f"G{i}", "elevation_m": h} for i, h in enumerate(hoehen)]}],
        "display_config": {"metrics": [{"metric_id": m, "enabled": True} for m in metrics],
                           "ampel": {"template": template}},
        "report_config": {"alert_on_changes": True},
    }


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("feld", [FZ, SL])
def test_ac9_pruefer_besteht_gegen_die_trip_mail(rig, feld, lang):
    mid = GRENZE[feld][0]
    with freeze_time(VORMITTAG, tick=True):
        _rig_trip(rig, _uid("ac9"), _trip("t-ac9", metrics=(mid,)),
                  {feld: 2500}, {feld: 2300}, lang)
    assert len(_toenung(_texte(rig)["html"])) == 3  # die Mail trägt ihre Stundenzeilen
    pruefer = _pruefer()
    ok, fehler, _ = pruefer.validate_message(_mail(rig), _trip_konfig((mid,)), "trip")
    assert ok, fehler
    # Gegenprobe: falsche Hoehe, abgewaehlte Metrik -> Befund.
    ok, fehler, _ = pruefer.validate_message(_mail(rig), _trip_konfig((mid,), (1600,)), "trip")
    assert not ok and any("Soll-Farbe" in f for f in fehler), fehler
    ok, fehler, _ = pruefer.validate_message(_mail(rig), _trip_konfig(("gust",)), "trip")
    assert not ok and any("ohne aktive Alarmquelle" in f for f in fehler), fehler


@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("feld", [FZ, SL])
def test_ac9_pruefer_besteht_gegen_die_orte_mail(rig, feld, lang):
    uid = _uid("ac9o")
    try:
        with freeze_time(VORMITTAG, tick=True):
            preset = _vergleich(rig, uid, {"a": 2400, "b": 1600}, {feld: 2500}, {feld: 1350},
                                [feld], lang)
        assert len(_toenung(_texte(rig)["html"])) == 6  # drei Stundenzeilen je Ort
        pruefer = _pruefer()
        ok, fehler, _ = pruefer.validate_message(_mail(rig), preset, "vergleich")
        assert ok, fehler
        abgewaehlt = {**preset, "display_config": {
            **preset["display_config"], "active_metrics": ["gust_max_kmh"]}}
        ok, fehler, _ = pruefer.validate_message(_mail(rig), abgewaehlt, "vergleich")
        assert not ok and any("ohne aktive Alarmquelle" in f for f in fehler), fehler
    finally:
        clean_compare_user(uid)


@pytest.mark.parametrize("kontext", ["trip", "vergleich"])
def test_ac9_pruefer_meldet_unmoegliche_farbe(rig, kontext):
    """Steigende Grenze mit „verschärft" passt zu keiner Hoehe (Grenzen unten)."""
    _rig_trip(rig, _uid("ac9f"), _trip("t-ac9f"), {FZ: 2500}, {FZ: 2300})
    roh = _mail(rig)
    for teil in roh.walk():
        if not teil.is_multipart():
            inhalt = teil.get_payload(decode=True).decode()
            del teil["Content-Transfer-Encoding"]
            assert "2.500 m ↓ 2.300 m" in inhalt
            teil.set_payload(inhalt.replace("2.500 m ↓ 2.300 m", "2.300 m ↑ 2.500 m"), "utf-8")
    konfig = _trip_konfig(("freezing_level",))
    if kontext == "vergleich":
        konfig["display_config"] = {"active_metrics": [FZ], "ampel": {"template": "alpen-trekking"}}
    ok, fehler, _ = _pruefer().validate_message(roh, konfig, kontext)
    assert not ok and any("Kopfzeilen-Ampel" in f for f in fehler), fehler


# ═════════════════════ AC-10 — ADR und Glossar ═══════════════════════════════

def test_ac10_adr_nachtrag_und_glossar():
    # doc-compliance-test
    adr = (WURZEL / "docs/adr/0019-nullgradgrenze-eine-alert-metrik.md").read_text("utf-8")
    nachtrag = adr.split("## Nachtrag", 1)[1]
    assert "Schneefallgrenze ist eigenständige Alarm-Metrik" in nachtrag
    assert "feat_2799_s7_ampel_weitere" in nachtrag
    glossar = (WURZEL / "docs/reference/i18n_glossar.md").read_text("utf-8")
    for de, en in (("Nullgradgrenze", "freezing level"),
                   ("über höchster Stelle", "above highest point"), ("m rel.", "m rel.")):
        assert f"| {de} | {en} |" in glossar, de


# ═════════════════════ AC-11 / AC-12 — Puffer und Sprung ═════════════════════

@pytest.mark.parametrize("feld", [FZ, SL])
def test_ac11_puffer_50_m_beim_alarm_und_bei_der_entwarnung(feld):
    uid = _uid("ac11")
    trip = _trip("t-ac11", metrics=(GRENZE[feld][0],))
    anker = {feld: 2420}
    assert _mails(uid, trip, anker, {feld: 2380}) == []
    assert _mails(uid, trip, anker, {feld: 2351}) == []
    alarm = _mails(uid, trip, anker, {feld: 2340})
    assert len(alarm) == 1 and "von gelb auf orange" in alarm[0][1], alarm
    assert _mails(uid, trip, anker, {feld: 2430}) == []
    assert _mails(uid, trip, anker, {feld: 2450}) == []
    ende = _mails(uid, trip, anker, {feld: 2451})
    assert len(ende) == 1 and "Entwarnung" in ende[0][1], ende


def _trip_ampel(tag: str, feld: str, **eigene) -> Trip:
    """Trip, dessen Ampel fuer ``feld`` von der Vorlage Skitouren abweicht."""
    mid = GRENZE[feld][0]
    trip = _trip(tag, metrics=(mid,))
    trip.display_config.ampel = {"template": "skitouren", "metrics": {mid: eigene}}
    return trip


@pytest.mark.parametrize("feld,alarm,puffer,grenze", [
    (FZ, 2760, 2680, 2650), (SL, 2460, 2380, 2350)])
def test_ac11_puffer_gilt_auch_fuer_die_obere_grenze(feld, alarm, puffer, grenze):
    """Skitouren, Alarm ab Gelb: sind alle Stunden wieder gruen, zaehlt oben die
    HOECHSTE Stunde, nicht die niedrigste (sonst Entwarnung trotz Puffer)."""
    uid, trip = _uid("ac11o"), _trip_ampel("t-ac11o", feld, alarm_ab="yellow")
    anker, spitze = _tag(feld, [2000] * 3), _tag(feld, [2000, alarm, 2000])
    mails = _tag_mails(uid, trip, anker, spitze)
    assert len(mails) == 1 and "von grün auf gelb" in mails[0], mails
    for ruhe in (puffer, alarm, grenze):
        assert _tag_mails(uid, trip, anker, _tag(feld, [2000, ruhe, 2000])) == [], ruhe
    frisch = _tag(feld, [2000, grenze - 1, 2000])
    ende = _tag_mails(uid, trip, anker, frisch)
    von, bis = (f"{w:,} m".replace(",", ".") for w in (alarm, grenze - 1))
    assert len(ende) == 1 and "Entwarnung" in ende[0] and f"{von} → {bis}" in ende[0], ende
    ist = datetime.fromisoformat(_eintraege(uid)[-1]["event_at"])
    assert ist == frisch.timeseries.data[1].ts.replace(tzinfo=timezone.utc)
    # Auch auf der Bezugsseite zaehlt oben die hoechste Stunde.
    assert _tag_mails(_uid("ac11a"), trip, spitze, _tag(feld, [2000, puffer, 2000])) == []


@pytest.mark.parametrize("feld", [FZ, SL])
def test_ac11_obere_grenzen_ohne_gelb_kein_hin_und_her(feld):
    uid = _uid("ac11g")
    trip = _trip_ampel(
        "t-ac11g", feld, alarm_ab="orange",
        lower={"yellow": None, "orange": None, "red": None},
        upper={"yellow": None, "orange": 800, "red": 1500})
    laeufe = [_tag_mails(uid, trip, _tag(feld, [2000] * 3), _tag(feld, [2000, spitze, 2000]))
              for spitze in (3260, 3170, 3260)]
    assert [len(m) for m in laeufe] == [1, 0, 0], laeufe


@pytest.mark.parametrize("alt,neu,soll,stunde", [
    # Die schlechtere Seite liefert Farbe, Werte und Zeit.
    ((2900, 2900, 2900), (2300, 2900, 4000), "von grün auf rot verschärft: 2.900 m → 4.000 m", 2),
    ((2900, 2900, 2900), (2900, 2000, 3500), "von grün auf rot verschärft: 2.900 m → 2.000 m", 1),
    ((2900, 2950, 3000), (2900, 2000, 3000), "von grün auf rot verschärft: 2.900 m → 2.000 m", 1),
    # Der Bezug war auf der anderen Seite gefaerbt: seine Farbe, sein Wert.
    ((2300, 2900, 2900), (2900, 2900, 4000), "von orange auf rot verschärft: 2.300 m → 4.000 m", 2),
    # Beide Seiten rot, nur die untere wird deutlich schlimmer.
    ((2000, 2900, 4000), (1600, 2900, 4000), "weiter rot, großer Sprung", 0),
])
def test_beide_seiten_haben_je_einen_eigenen_wert(alt, neu, soll, stunde):
    uid = _uid("seiten")
    trip = _trip_ampel("t-seiten", FZ, lower={"red": -300, "orange": 0, "yellow": 300},
                       upper={"yellow": 800, "orange": 1000, "red": 1500})
    # Beide Seiten unveraendert gefaerbt: Ruhe.
    assert _tag_mails(uid, trip, _tag(FZ, neu), _tag(FZ, neu)) == []
    frisch = _tag(FZ, neu)
    mails = _tag_mails(uid, trip, _tag(FZ, alt), frisch)
    assert len(mails) == 1 and soll in mails[0], mails
    ist = datetime.fromisoformat(_eintraege(uid)[-1]["event_at"])
    assert ist == frisch.timeseries.data[stunde].ts.replace(tzinfo=timezone.utc)
    # Gemeldet ist gemeldet: derselbe Stand bleibt danach still.
    assert _tag_mails(uid, trip, _tag(FZ, alt), frisch) == []


@pytest.mark.parametrize("reihe", [True, False])
@pytest.mark.parametrize("template,ruhig,knapp,daneben", [
    ("alpen-trekking", 2420, 2350.4, 2350.6), ("skitouren", 3100, 3249.6, 3249.4)])
def test_f009_ganze_meter_entscheiden_am_puffer(template, ruhig, knapp, daneben, reihe):
    """Erst runden, dann bewerten (wie die Anzeige): 2350,4 m ist 2350 m und
    loest aus. Gilt fuer die Stundenreihe und fuer den Rueckfall aufs Aggregat."""
    for wert, alarme in ((knapp, 1), (daneben, 0)):
        frisch = _tag(FZ, [wert] * 3, reihe=reihe)
        frisch.aggregated.freezing_level_m = wert
        mails = _tag_mails(_uid("f009"), _trip("t-f009", template=template),
                           _tag(FZ, [ruhig] * 3), frisch)
        assert len(mails) == alarme, (wert, mails)


@pytest.mark.parametrize("template,stunden", [
    ("alpen-trekking", (2500, 2300, 2300)), ("skitouren", (2800, 3300, 3300))])
def test_f010_bei_gleichstand_gilt_die_frueheste_stunde(template, stunden):
    uid, frisch = _uid("f010"), _tag(FZ, stunden)
    mails = _tag_mails(uid, _trip("t-f010", template=template),
                       _tag(FZ, [stunden[0]] * 3), frisch)
    assert len(mails) == 1, mails
    ist = datetime.fromisoformat(_eintraege(uid)[-1]["event_at"])
    assert ist == frisch.timeseries.data[1].ts.replace(tzinfo=timezone.utc)


@pytest.mark.parametrize("feld,rot", [(FZ, 2000), (SL, 1800)])
def test_ac12_weiter_rot_erst_ab_400_m_tiefer(feld, rot):
    uid = _uid("ac12")
    trip = _trip("t-ac12", metrics=(GRENZE[feld][0],))
    anker = {feld: 2500}
    assert len(_mails(uid, trip, anker, {feld: rot})) == 1
    assert _mails(uid, trip, anker, {feld: rot - 200}) == []
    assert _mails(uid, trip, anker, {feld: rot - 399}) == []
    sprung = _mails(uid, trip, anker, {feld: rot - 400})
    assert len(sprung) == 1 and "weiter rot, großer Sprung" in sprung[0][1], sprung


# ═════════════ Alarmquellen-Gate und Grundauswahl ohne Punktbezug ════════════

def test_gate_erkennt_nur_schneefallgrenze_als_aktive_alarmquelle():
    """``alarmfaehige_felder`` antwortet ohne Hoehe: ein Trip, dessen einzige
    alarmfaehige Metrik eine der beiden Grenzen ist, hat eine Alarmquelle."""
    from services.trip_alert import ampel_alarmquelle_aktiv

    for mid in ("snowfall_limit", "freezing_level"):
        trip = _trip("t-gate", metrics=(mid,))
        assert ampel_alarmquelle_aktiv(trip) is True, mid
        trip.display_config.ampel["metrics"] = {mid: {"alarm_ab": "never"}}
        assert ampel_alarmquelle_aktiv(trip) is False, mid


# ═════════════ F001 — „Alarm ab: Nie“ schaltet den Alarm ab (#3960) ══════════

def test_f001_alarm_ab_nie_schaltet_nur_den_nullgrad_alarm_ab():
    from services.trip_alert import ampel_alarmquelle_aktiv

    uid = _uid("f001")
    trip = _trip("t-f001")
    trip.display_config.ampel["metrics"] = {"freezing_level": {"alarm_ab": "never"}}
    assert ampel_alarmquelle_aktiv(trip) is False
    assert _mails(uid, trip, {FZ: 2500}, {FZ: 2300}) == []
    # Die Schneefallgrenze ist eine eigene Metrik (ADR-0019) und bleibt an.
    trip.display_config.metrics.append(MetricConfig(metric_id="snowfall_limit", enabled=True))
    assert ampel_alarmquelle_aktiv(trip) is True
    mails = _mails(uid, trip, {FZ: 2500, SL: 2500}, {FZ: 2300, SL: 2300})
    assert len(mails) == 1 and "Schneefallgrenze" in mails[0][1], mails
    assert "Nullgradgrenze" not in mails[0][1], mails


@pytest.mark.parametrize("levels", [
    None, {"freezing_level": "off"}, {"snow_line": "off"}, {"freezing_level": "entspannt"},
    {"wind_gust": "off"}, {"freezing_level": "standard", "snow_line": "off"}])
def test_f001_alte_stufen_lassen_den_nullgrad_alarm_an(levels):
    mails = _mails(_uid("f001k"), _trip("t-f001k", levels=levels), {FZ: 2500}, {FZ: 2300})
    assert len(mails) == 1, (levels, mails)


@pytest.mark.parametrize("ab,alarme", [("never", 0), ("orange", 1)])
@pytest.mark.parametrize("stufe", ["off", "standard"])
def test_f001_alarm_ab_statt_stufe_auch_im_orts_vergleich(rig, monkeypatch, stufe, ab, alarme):
    uid = _uid("f001o")
    echt = _preset

    def mit_stufe(*args, **kwargs):
        p = echt(*args, **kwargs)
        dc = p["display_config"]
        dc["metric_alert_levels"] = {"freezing_level": stufe}
        dc["ampel"] = {**(dc.get("ampel") or {}), "metrics": {"freezing_level": {"alarm_ab": ab}}}
        return p

    monkeypatch.setitem(globals(), "_preset", mit_stufe)
    try:
        _vergleich(rig, uid, {"a": 2400}, {FZ: 2500}, {FZ: 2300}, [FZ])
        assert rig.anzahl_angenommen("email") == alarme, rig
    finally:
        clean_compare_user(uid)


def test_f001_alarm_ab_nie_gilt_auch_ohne_wetter_auswahl():
    """Vergleich, der die Groessen nie eingestellt hat (``display_config`` None)."""
    from app.ampel import resolve_ampel
    from services.ampel_alarm import alarmfaehige_felder

    an, aus = (
        {f.field for f, _ab in alarmfaehige_felder(resolve_ampel({"display_config": {"ampel": {
            "template": "alpen-trekking", "metrics": {"freezing_level": {"alarm_ab": ab}}}}}),
            None, True)}
        for ab in ("orange", "never"))
    assert an - aus == {FZ} and SL in aus


# ═════════════ F002 — die schaerfste Stunde entscheidet ══════════════════════

def _tag(feld: str, stunden, *, reihe: bool = True, ausserhalb=None):
    """Abschnitt mit Stundenreihe und dem Aggregat der ECHTEN Tagesregel.
    ``ausserhalb``: Wert einer Stunde nach dem Ende des Abschnitts."""
    from services.weather_metrics import summarize_points

    sw = _wetter({feld: stunden[0]}, dict(enumerate(stunden)))
    sw.aggregated = summarize_points(sw.timeseries.data)
    if ausserhalb is not None:
        spaet = sw.timeseries.data[0].ts + timedelta(hours=6)
        sw.timeseries.data.append(ForecastDataPoint(ts=spaet, t2m_c=5.0, **{feld: ausserhalb}))
    if not reihe:
        sw.timeseries.data = []
    return sw


def _tag_mails(uid: str, trip: Trip, alt, neu) -> list[str]:
    from services.trip_alert import TripAlertService

    _profil(uid)
    trip.alert_channels = kanal_auswahl("email")
    mails: list[str] = []
    TripAlertService(
        settings=settings_email_only(), user_id=uid, throttle_hours=0,
        mail_sink=lambda subject, body, **_kw: mails.append(body),
    ).check_and_send_alerts(trip, [alt], fresh_weather=[neu])
    return mails


_SPITZEN = [
    ("skitouren", SL, 2300, 3300, "grün auf rot"),
    ("skitouren", FZ, 2500, 4000, "grün auf rot"),
    ("alpen-trekking", FZ, 2900, 1900, "grün auf rot"),
]


@pytest.mark.parametrize("template,feld,ruhig,spitze,farben", _SPITZEN)
def test_f002_eine_scharfe_stunde_genuegt(template, feld, ruhig, spitze, farben):
    """Mittel bzw. Minimum des Abschnitts bleiben unter Orange; die Briefings
    zeigen die schaerfste Stunde, der Alarm muss dasselbe tun."""
    mid, name, *_ = GRENZE[feld]
    uid = _uid("f002")
    trip = _trip("t-f002", template=template, metrics=(mid,))
    frisch = _tag(feld, [ruhig, spitze, ruhig])
    mails = _tag_mails(uid, trip, _tag(feld, [ruhig] * 3), frisch)
    assert len(mails) == 1, mails
    von, bis = (f"{w:,} m".replace(",", ".") for w in (ruhig, spitze))
    assert f"{name} von {farben} verschärft: {von} → {bis}" in mails[0], mails
    zeilen = re.findall(r"^\d\d:\d\d \| (.*)$", mails[0], re.M)
    assert zeilen == [f"{ruhig} → {spitze}"], mails[0]
    ist = datetime.fromisoformat(_eintraege(uid)[-1]["event_at"])
    assert ist == frisch.timeseries.data[1].ts.replace(tzinfo=timezone.utc)
    # Gleicher Stand: Ruhe. Zurueck auf ruhig: Entwarnung mit denselben Werten.
    assert _tag_mails(uid, trip, _tag(feld, [ruhig] * 3), frisch) == []
    ende = _tag_mails(uid, trip, _tag(feld, [ruhig] * 3), _tag(feld, [ruhig] * 3))
    assert len(ende) == 1 and f"Entwarnung {name}" in ende[0], ende


@pytest.mark.parametrize("template,feld,ruhig,spitze,_f", _SPITZEN)
def test_f002_bezugsseite_gilt_nach_derselben_regel(template, feld, ruhig, spitze, _f):
    """War die scharfe Stunde schon im Briefing, ist ein ganzer Tag auf
    demselben Wert keine Verschaerfung."""
    trip = _trip("t-f002b", template=template, metrics=(GRENZE[feld][0],))
    assert _tag_mails(_uid("f002b"), trip, _tag(feld, [ruhig, spitze, ruhig]),
                      _tag(feld, [spitze] * 3)) == []


def test_f002_ohne_stundenreihe_gilt_das_aggregat():
    trip = _trip("t-f002c")
    mails = _tag_mails(_uid("f002c"), trip, _tag(FZ, [2900] * 3, reihe=False),
                       _tag(FZ, [2900, 1900, 2900]))
    assert len(mails) == 1 and "2.900 m → 1.900 m" in mails[0], mails
    mails = _tag_mails(_uid("f002d"), trip, _tag(FZ, [2900] * 3, reihe=False),
                       _tag(FZ, [2300] * 3, reihe=False))
    assert len(mails) == 1 and "2.900 m → 2.300 m" in mails[0], mails


def test_f002_stunden_ausserhalb_des_abschnitts_zaehlen_nicht():
    trip = _trip("t-f002e")
    ruhig = _tag(FZ, [2900] * 3, ausserhalb=2900)
    assert _tag_mails(_uid("f002e"), trip, ruhig, _tag(FZ, [2900] * 3, ausserhalb=1500)) == []
    # Spiegelbild: eine scharfe Stunde ausserhalb macht den Bezug nicht rot.
    mails = _tag_mails(_uid("f002f"), trip, _tag(FZ, [2900] * 3, ausserhalb=1500),
                       _tag(FZ, [1900] * 3))
    assert len(mails) == 1 and "2.900 m → 1.900 m" in mails[0], mails


def test_f002_gemeldeter_wert_ist_vorrang_bezug_mit_puffer():
    """Melde-Gedaechtnis und Puffer gelten fuer die schaerfste Stunde."""
    uid, trip = _uid("f002g"), _trip("t-f002g")
    anker = _tag(FZ, [2900] * 3)
    assert _tag_mails(uid, trip, anker, _tag(FZ, [2900, 2380, 2900])) == []
    assert len(_tag_mails(uid, trip, anker, _tag(FZ, [2900, 2340, 2900]))) == 1
    assert _tag_mails(uid, trip, anker, _tag(FZ, [2900, 2450, 2900])) == []
    ende = _tag_mails(uid, trip, anker, _tag(FZ, [2900, 2460, 2900]))
    assert len(ende) == 1 and "2.340 m → 2.460 m" in ende[0], ende


def test_f002_orts_vergleich_bewertet_nur_das_tagesfenster():
    """Der Orts-Anker traegt kein Fenster: es gilt das des frischen Punkts."""
    from app.ampel import resolve_ampel
    from services.ampel_alarm import ampel_changes
    from services.point_weather import AlertEvaluationConfig, TripSegmentWeatherAdapter

    ampel = resolve_ampel({"display_config": {"ampel": {"template": "alpen-trekking"}}})
    config = AlertEvaluationConfig(supplement_missing_levels=True, ampel=ampel)
    alt = TripSegmentWeatherAdapter.to_points([_tag(FZ, [2900] * 3, ausserhalb=1500)])
    alt[0].fenster = None
    neu = TripSegmentWeatherAdapter.to_points([_tag(FZ, [1900] * 3)], bezug_m=2400)
    ch, = ampel_changes(alt, neu, config, {}, ampel)
    assert (ch.old_value, ch.new_value, ch.stufe_von, ch.stufe_bis) == (2900, 1900, "green", "red")


@pytest.mark.parametrize("feld,template,ruhig,spitze", [
    (FZ, "alpen-trekking", 2900, 1900), (SL, "skitouren", 2300, 3300)])
def test_f002_pruefer_besteht_gegen_die_mail_der_schaerfsten_stunde(
        rig, feld, template, ruhig, spitze):
    from services.trip_alert import TripAlertService

    uid, mid = _uid("f002p"), GRENZE[feld][0]
    jetzt = datetime.now(timezone.utc)
    premium_profil_schreiben(uid, reply_at=jetzt - timedelta(minutes=5))
    TripAlertService(
        settings=rig.settings(premium_reply_at=jetzt - timedelta(minutes=5)),
        user_id=uid, throttle_hours=0,
    ).check_and_send_alerts(
        _trip("t-f002p", template=template, metrics=(mid,)), [_tag(feld, [ruhig] * 3)],
        fresh_weather=[_tag(feld, [ruhig, spitze, ruhig])])
    ok, fehler, _ = _pruefer().validate_message(
        _mail(rig), _trip_konfig((mid,), template=template), "trip")
    assert ok, fehler
    assert _toenung(_texte(rig)["html"]) == [tone_css("red")[0]]


# ═════════════ F004 — Toenung und Stundenauswahl der Trip-Mail ═══════════════

@pytest.mark.parametrize("neu,farbe", [(2300, "orange"), (1900, "red")])
def test_f004_trip_mail_toent_die_stundenzeilen(rig, neu, farbe):
    _rig_trip(rig, _uid("f004"), _trip("t-f004"), {FZ: 2500}, {FZ: neu})
    html = _texte(rig)["html"]
    assert _toenung(html) == [tone_css(farbe)[0]] * 3, html
    alt = re.findall(r"background:(#[0-9a-fA-F]{6});padding:0 4px;\">2500<", html)
    assert alt == [tone_css("yellow")[0]] * 3, html


def test_f004_stundenzeilen_nur_fuer_stunden_mit_farbwechsel():
    """Eine Stunde, die im Gruenen um 100 m rutscht, steht nicht in der Mail."""
    mails = _tag_mails(_uid("f004b"), _trip("t-f004b"), _tag(FZ, [2500, 3500, 3500]),
                       _tag(FZ, [2300, 3400, 3500]))
    assert len(mails) == 1, mails
    assert re.findall(r"^\d\d:\d\d \| (.*)$", mails[0], re.M) == ["2500 → 2300"], mails[0]


# ═════════════ F005 — Alarm-Vorschau faerbt wie der Versand ══════════════════

@pytest.mark.parametrize("tage,farbe", [(0, "orange"), (1, "red")])
def test_f005_trip_vorschau_nutzt_die_hoehe_der_etappe_des_bezugstags(tage, farbe):
    from app.models import ChangeSeverity, WeatherChange
    from output.renderers.alert.render import render_email
    from services.validator_render_service import _deviation_preview_message

    msg = _deviation_preview_message(
        _trip("t-f005"), [WeatherChange(
            metric=FZ, old_value=2500, new_value=2300, delta=-200, threshold=400,
            severity=ChangeSeverity.MODERATE, direction="decrease", segment_id="1")],
        [], user_id=None, tz=timezone.utc, stand_at="08:00", now_utc=datetime.now(timezone.utc),
        bezugstag=ortstag(LAT, LON) + timedelta(days=tage),
        series=([_wetter({FZ: 2500})], [_wetter({FZ: 2300})]))
    assert set(_toenung(render_email(msg)[0])) == {tone_css(farbe)[0]}


@pytest.mark.parametrize("hoehe", [2400, None])
def test_f005_orte_vorschau_traegt_die_ortshoehe(hoehe):
    from services.alert_preview_hours import compare_preview_point
    from services.compare_weather_snapshot import CompareWeatherSnapshotService

    uid = _uid("f005o")
    try:
        ort = SavedLocation(id="a", name="Ort a", lat=LAT, lon=LON, elevation_m=hoehe)
        quelle = _Quelle({"a": {FZ: 2500}})
        CompareWeatherSnapshotService(user_id=uid).save(PRESET, "a", quelle.fetch("a", LAT, LON))
        punkt, anker = compare_preview_point(
            _preset(uid, {"a": hoehe}, [FZ]), PRESET, ort, user_id=uid, fetch=quelle.fetch)
        assert anker is not None and punkt.bezug_m == hoehe
    finally:
        clean_compare_user(uid)
