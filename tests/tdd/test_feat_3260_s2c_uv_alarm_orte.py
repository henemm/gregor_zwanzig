"""TDD RED — Issue #3260 Schritt 2, Scheibe C: UV-Alarm bei Orten,
Orte-Alarmaktivierung aus einer Quelle.

SPEC: docs/specs/modules/feat_3260_s2c_uv_alarm_orte.md (AC-1 bis AC-7)
Kontext: docs/context/feat-3260-s2c-uv-alarm-orte.md

Ursache (am Code belegt): ``CompareAlertService._display_config_from_active_
metrics`` listet nur IDs aus ``_ALERT_METRIC_TO_CATALOG_ID`` und aktiviert nur
ueber die eigene Tabelle ``_SUMMARY_KEY_TO_CATALOG_ID`` (ohne UV). Die Engine
(``ampel_alarm._aktiv``) haelt UV damit fuer inaktiv, obwohl die Ampel „Alarm
ab Gelb" traegt und UV in der Grundauswahl steht.

Jede Zusicherung wird dort gemessen, wo sie WIRKT: ueber den echten
Vergleichs-Einstieg ``check_all_compare_presets`` mit den DI-Naehten
``weather_source=``/``mail_sink=`` bzw. an den echten vier Kanal-Ausgaengen
(``tests/helpers/kanal_fake_transporte.py``: lokale HTTP-Server fuer Telegram
und seven.io, SMTP-Gegenstelle). Kein ``Mock()``/``patch()``/``MagicMock``;
``monkeypatch`` nur fuer die Engine-Naht ``ampel_alarm.AMPEL_FELDER`` (AC-6).
Persistenz unter der pytest-isolierten Datenwurzel (#1133), jede Kennung ist
ein frischer Nutzer.

Vorlage „Allgemein": UV gelb ab 3, Temperatur oben gelb ab 28, unten gelb ab
0, Bewoelkung gelb ab 60 %.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

from app.loader import get_data_dir, save_location
from app.user import SavedLocation

from tests.helpers.alert_log_fixtures import (
    LAT, LON, clean_compare_user, compare_data_root, read_log, settings_email_only,
)
from tests.helpers.compare_briefings import write_compare_briefings
from tests.helpers.kanal_fake_transporte import (
    KANAELE, KanalRig, kanal_auswahl, premium_profil_schreiben,
)

PRESET = "cp-3260-s2c"


def _uid(tag: str) -> str:
    return f"tdd-3260-s2c-{tag}-{uuid.uuid4().hex[:6]}"


def _ampel(alarm_ab: dict[str, str]) -> dict:
    return {"template": "allgemein",
            "metrics": {mid: {"alarm_ab": ab} for mid, ab in alarm_ab.items()}}


class _Quelle:
    """Deterministische ``LocationWeatherSource`` (DI-Naht, kein Mock)."""

    def __init__(self, **summary) -> None:
        self._summary = summary

    def fetch(self, point_id, lat, lon, start_hour=None, end_hour=None,
              elevation_m=None, user_id=None, target_date=None):
        from app.models import SegmentWeatherSummary
        from services.point_weather import PointWeatherData

        return PointWeatherData(
            id=point_id, name="Vergleichsort", lat=lat, lon=lon, timeseries=None,
            aggregated=SegmentWeatherSummary(**self._summary),
            fetched_at=datetime.now(timezone.utc), provider="tdd-3260-s2c",
        )


def _profil(uid: str) -> None:
    """Tarif premium (kein Tageslimit), Read-Modify-Write."""
    pfad = get_data_dir(uid) / "user.json"
    pfad.parent.mkdir(parents=True, exist_ok=True)
    profil = json.loads(pfad.read_text()) if pfad.exists() else {}
    profil.update({"tier": "premium", "language": "de"})
    pfad.write_text(json.dumps(profil))


def _vergleich(uid: str, *, alarm_ab: dict[str, str], anker: dict,
               auswahl: list[str] | None, kanaele: tuple[str, ...] = ("email",)) -> None:
    """Ein Orts-Vergleich mit gespeichertem Anker. ``auswahl=None`` =
    Legacy-Preset ohne gespeicherte Grundauswahl (``active_metrics`` fehlt)."""
    from services.compare_weather_snapshot import CompareWeatherSnapshotService

    clean_compare_user(uid)
    save_location(
        SavedLocation(id="loc-a", name="Vergleichsort", lat=LAT, lon=LON, elevation_m=1000),
        user_id=uid,
    )
    display_config: dict = {"ampel": _ampel(alarm_ab)}
    if auswahl is not None:
        display_config["active_metrics"] = list(auswahl)
    write_compare_briefings(compare_data_root() / uid, [{
        "id": PRESET, "name": "Vergleich UV", "user_id": uid,
        "location_ids": ["loc-a"], "schedule": "daily", "weekday": 4,
        "profil": "ALLGEMEIN", "hour_from": 9, "hour_to": 16,
        "empfaenger": [], "created_at": "2026-11-01T00:00:00Z",
        "alert_cooldown_minutes": 0,
        "alert_channels": kanal_auswahl(*kanaele),
        # #2801 (ADR-0131): ohne Wert gelten SMS „mittel", Premium-SMS „hoch";
        # ein Gelb-Wechsel ist „niedrig" und soll hier jeden Kanal erreichen.
        "alert_channel_thresholds": {k: "LOW" for k in kanaele if k != "email"},
        **{f"send_{k}": True for k in kanaele if k != "email"},
        "display_config": display_config,
    }])
    _profil(uid)
    CompareWeatherSnapshotService(user_id=uid).save(
        PRESET, "loc-a", _Quelle(**anker).fetch("loc-a", LAT, LON),
    )


def _lauf(uid: str, neu: dict) -> list[tuple[str, str]]:
    """Echter Alarm-Lauf ueber den Vergleichs-Einstieg; ``(Betreff, Klartext)``."""
    from services.compare_alert import CompareAlertService

    mails: list[tuple[str, str]] = []
    CompareAlertService(
        settings=settings_email_only(), user_id=uid, weather_source=_Quelle(**neu),
        mail_sink=lambda subject, body, **_kw: mails.append((subject, body)),
    ).check_all_compare_presets()
    return mails


def _alarm_eintraege(uid: str) -> list[dict]:
    log = read_log(uid)
    return [e for e in log["entries"] + log["not_delivered"] if (e.get("changes_count") or 0) > 0]


@pytest.fixture
def rig(monkeypatch):
    r = KanalRig(monkeypatch)
    yield r
    r.stoppen()


def _rig_lauf(rig: KanalRig, uid: str, neu: dict, *, smtp_host: str = "smtp.rig-1405.test"):
    from services.compare_alert import CompareAlertService

    CompareAlertService(
        settings=rig.settings(smtp_host=smtp_host,
                              premium_reply_at=datetime.now(timezone.utc) - timedelta(minutes=5)),
        user_id=uid, weather_source=_Quelle(**neu),
    ).check_all_compare_presets()


def _rig_vergleich(uid: str, **kw) -> None:
    _vergleich(uid, kanaele=KANAELE, **kw)  # raeumt den Nutzer zuerst auf
    premium_profil_schreiben(uid, reply_at=datetime.now(timezone.utc) - timedelta(minutes=5))


_UV_ALT = {"uv_index_max": 1.0, "gust_max_kmh": 10.0}
_UV_NEU = {"uv_index_max": 4.0, "gust_max_kmh": 10.0}


# ═══════════ AC-1 — UV in der Grundauswahl: Alarm an alle Alarm-Kanaele ══════

def test_ac1_uv_gruen_auf_gelb_alarmiert_alle_kanaele(rig):
    """AC-1: GIVEN ein Orts-Vergleich mit UV-Index in der Grundauswahl und
    „Alarm ab Gelb", Alarm-Kanaele E-Mail, Telegram, SMS, Premium-SMS / WHEN
    der UV-Index gegenueber dem Anker von 1 (gruen) auf 4 (gelb) steigt /
    THEN kommt an jedem der vier Kanaele der Alarm an, genau ein Alarm-Eintrag
    im Protokoll."""
    uid = _uid("ac1")
    try:
        _rig_vergleich(uid, alarm_ab={"uv_index": "yellow"}, anker=_UV_ALT,
                       auswahl=["uv_index_max", "gust_max_kmh"])
        _rig_lauf(rig, uid, _UV_NEU)
        for kanal in KANAELE:
            assert rig.anzahl_angenommen(kanal) >= 1, (
                f"AC-1: UV-Alarm nicht an {kanal} zugestellt: {rig!r}")
        assert rig.anzahl_angenommen("email") == 1, rig
        assert len(_alarm_eintraege(uid)) == 1, read_log(uid)
    finally:
        clean_compare_user(uid)


def test_ac1_kontrolle_boeen_im_selben_aufbau_erreichen_alle_kanaele(rig):
    """Kontrolle zu AC-1/AC-7: im selben Aufbau alarmiert die Boee gruen ->
    gelb (20 -> 40) an allen vier Kanaelen -- sonst bewiese das Rot von AC-1
    nur einen Aufbaufehler, nicht den stummen UV-Alarm."""
    uid = _uid("ac1-kontrolle")
    try:
        _rig_vergleich(uid, alarm_ab={"gust": "yellow"}, anker={"gust_max_kmh": 20.0},
                       auswahl=["uv_index_max", "gust_max_kmh"])
        _rig_lauf(rig, uid, {"gust_max_kmh": 40.0})
        for kanal in KANAELE:
            assert rig.anzahl_angenommen(kanal) >= 1, f"Kontrolle: {kanal} fehlt: {rig!r}"
    finally:
        clean_compare_user(uid)


def test_ac1_uv_alarm_nennt_den_stufenwechsel():
    """AC-1 (Inhalt, wie beim Trip): die zugestellte Meldung nennt den
    UV-Stufenwechsel von gruen auf gelb."""
    uid = _uid("ac1-text")
    try:
        _vergleich(uid, alarm_ab={"uv_index": "yellow"}, anker=_UV_ALT,
                   auswahl=["uv_index_max", "gust_max_kmh"])
        mails = _lauf(uid, _UV_NEU)
        assert mails, "AC-1: UV gruen -> gelb muss bei Orten alarmieren."
        assert "von grün auf gelb verschärft" in mails[-1][1], mails[-1][1]
    finally:
        clean_compare_user(uid)


# ═══════════ AC-2 — UV nicht in der Grundauswahl: stumm ═════════════════════

def test_ac2_uv_nicht_in_grundauswahl_bleibt_stumm():
    """AC-2: GIVEN „Alarm ab Gelb" auf UV, UV aber nicht in der Grundauswahl
    / WHEN der UV-Index von gruen auf gelb steigt / THEN kein Alarm."""
    uid = _uid("ac2")
    try:
        _vergleich(uid, alarm_ab={"uv_index": "yellow"}, anker=_UV_ALT,
                   auswahl=["gust_max_kmh"])
        assert _lauf(uid, _UV_NEU) == []
        assert _alarm_eintraege(uid) == []
    finally:
        clean_compare_user(uid)


# ═══════════ AC-3 — reine Vergleichsgroessen alarmieren nie ═════════════════

def test_ac3_reine_vergleichsgroessen_alarmieren_nie():
    """AC-3: GIVEN Ampel „Alarm ab Gelb" auf Sonnenstunden, Bewoelkung,
    Schneehoehe und Luftfeuchte, alle in der Grundauswahl / WHEN alle die
    Stufe wechseln / THEN kein Alarm."""
    uid = _uid("ac3")
    try:
        _vergleich(
            uid,
            alarm_ab={"sunshine": "yellow", "cloud_total": "yellow",
                      "snow_depth": "yellow", "humidity": "yellow"},
            anker={"sunny_hours": 8.0, "cloud_avg_pct": 10, "snow_depth_cm": 0.0,
                   "humidity_avg_pct": 40},
            auswahl=["sunny_hours_h", "cloud_avg_pct", "snow_depth_cm", "humidity_avg_pct"],
        )
        neu = {"sunny_hours": 0.0, "cloud_avg_pct": 95, "snow_depth_cm": 80.0,
               "humidity_avg_pct": 99}
        assert _lauf(uid, neu) == []
        assert _alarm_eintraege(uid) == []
    finally:
        clean_compare_user(uid)


# ═══════════ AC-4 — Legacy-Preset ohne Grundauswahl: wie bisher ══════════════

def test_ac4_legacy_preset_ohne_grundauswahl_alarmiert_uv_wie_bisher():
    """AC-4: GIVEN ein Legacy-Preset ohne gespeicherte Grundauswahl / WHEN
    der UV-Index von gruen auf gelb steigt / THEN Alarm wie vor der Aenderung
    (Vergleichs-Ergaenzung, UV aktiv)."""
    uid = _uid("ac4")
    try:
        _vergleich(uid, alarm_ab={"uv_index": "yellow"}, anker=_UV_ALT, auswahl=None)
        mails = _lauf(uid, _UV_NEU)
        assert mails and "von grün auf gelb verschärft" in mails[-1][1], mails
    finally:
        clean_compare_user(uid)


# ═══════════ AC-5 — nur Tagestiefst: nur Kaelte-Alarm aktiv ═════════════════

def test_ac5_nur_tagestiefst_hitze_bleibt_stumm():
    """AC-5 (Hitze-Seite): GIVEN nur die Tagestiefst-Temperatur ausgewaehlt,
    „Alarm ab Gelb" auf Temperatur / WHEN das Tageshoechst von 20 auf 29
    (gelb oben) steigt / THEN kein Alarm (``temperature`` nicht aktiv)."""
    uid = _uid("ac5-heiss")
    try:
        _vergleich(uid, alarm_ab={"temperature": "yellow"},
                   anker={"temp_max_c": 20.0, "temp_min_c": 10.0}, auswahl=["temp_min_c"])
        assert _lauf(uid, {"temp_max_c": 29.0, "temp_min_c": 10.0}) == []
        assert _alarm_eintraege(uid) == []
    finally:
        clean_compare_user(uid)


def test_ac5_nur_tagestiefst_kaelte_alarmiert():
    """AC-5 (Kaelte-Seite): GIVEN derselbe Aufbau / WHEN das Tagestiefst von
    10 auf -1 (gelb unten) faellt / THEN Alarm (``temperature_cold`` aktiv)."""
    uid = _uid("ac5-kalt")
    try:
        _vergleich(uid, alarm_ab={"temperature": "yellow"},
                   anker={"temp_max_c": 20.0, "temp_min_c": 10.0}, auswahl=["temp_min_c"])
        mails = _lauf(uid, {"temp_max_c": 20.0, "temp_min_c": -1.0})
        assert mails, "AC-5: Tagestiefst gruen -> gelb muss alarmieren."
    finally:
        clean_compare_user(uid)


# ═══════════ AC-6 — neue Ampel-Alarmgroesse wirkt ohne weitere Datei ════════

def test_ac6_neue_ampel_alarmgroesse_wirkt_fuer_orte(monkeypatch):
    """AC-6: GIVEN eine zusaetzliche Ampel-Alarmgroesse in ``AMPEL_FELDER``
    (Testkopie ueber die Engine-Naht: Regenwahrscheinlichkeit
    ``rain_probability`` auf ``pop_max_pct``, ohne ``alert_metric_for``,
    Aktivierung ueber den Katalog-Eintrag wie UV) und die Groesse in der
    Grundauswahl / WHEN die Regenwahrscheinlichkeit von 10 % (gruen) auf 50 %
    (gelb ab 30) steigt / THEN alarmiert der Orts-Vergleich -- ohne Eintrag in
    einer eigenen Orte-Liste."""
    from services import ampel_alarm

    # Statt ``cloud_total``: der Alarmtext braucht ein Katalog-``cmp``, das Bewoelkung fehlt.
    extra = ampel_alarm.AmpelFeld("rain_probability", "pop_max_pct", "oben", None, None, 0.0)
    monkeypatch.setattr(ampel_alarm, "AMPEL_FELDER", ampel_alarm.AMPEL_FELDER + (extra,))
    uid = _uid("ac6")
    try:
        _vergleich(uid, alarm_ab={"rain_probability": "yellow"}, anker={"pop_max_pct": 10},
                   auswahl=["pop_max_pct"])
        mails = _lauf(uid, {"pop_max_pct": 50})
        assert mails, "AC-6: neue Ampel-Alarmgroesse muss ohne weitere Datei fuer Orte wirken."
    finally:
        clean_compare_user(uid)


# ═══════════ AC-7 — zwei Nutzer, kein Uebersprechen ═════════════════════════

def _dateistand(wurzel: Path) -> dict[str, bytes]:
    return {str(p.relative_to(wurzel)): p.read_bytes()
            for p in sorted(wurzel.rglob("*")) if p.is_file()} if wurzel.exists() else {}


def test_ac7_uv_alarm_von_a_erreicht_nur_a(rig):
    """AC-7: GIVEN zwei Nutzer A und B mit je einem Orts-Vergleich mit
    UV-Alarm (eigene Mail-Ausgaenge) / WHEN bei A der UV-Index von gruen auf
    gelb steigt / THEN geht der Alarm nur an A; B erhaelt nichts und sein
    Datenbestand bleibt byte-gleich."""
    a, b = _uid("ac7-a"), _uid("ac7-b")
    try:
        for uid in (a, b):
            _rig_vergleich(uid, alarm_ab={"uv_index": "yellow"}, anker=_UV_ALT,
                           auswahl=["uv_index_max", "gust_max_kmh"])
        vorher_b = (_dateistand(get_data_dir(b)), _dateistand(compare_data_root() / b))
        _rig_lauf(rig, a, _UV_NEU, smtp_host="smtp-a.rig-1405.test")
        hosts = [e["host"] for e in rig.angenommen["email"]]
        assert hosts == ["smtp-a.rig-1405.test"], f"AC-7: Mail-Zustellung falsch: {rig!r}"
        assert len(_alarm_eintraege(a)) == 1, read_log(a)
        assert _alarm_eintraege(b) == []
        nachher_b = (_dateistand(get_data_dir(b)), _dateistand(compare_data_root() / b))
        assert nachher_b == vorher_b, "AC-7: Datenbestand von B wurde veraendert."
    finally:
        clean_compare_user(a)
        clean_compare_user(b)
