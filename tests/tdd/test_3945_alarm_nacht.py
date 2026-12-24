"""TDD RED -- Alarm bei Nacht-Tiefsttemperatur nach Farbwechsel (#3945, Teil 2).

SPEC: docs/specs/fast/feat-3945-alarm-schnee-nacht.md (AC-5 bis AC-8, AC-15, AC-16
und die Nacht-Anteile von AC-9 bis AC-12; AC-14 steht in
``test_3945_alarm_schneehoehe.py``).

Gemessen an der Wirkstelle: das Briefing laeuft durch den echten
``TripReportSchedulerService`` (Abruf, Versand, Schnappschuss), der Alarm durch
``TripAlertService.check_all_trips`` (gespeicherter Trip, geladener Schnappschuss,
echter Abruf- und Zwischenspeicherweg). Gestellt sind nur die Uhr, der
Wetteranbieter am Netzrand und die lokalen Kanal-Gegenstellen (``KanalRig``). Kein
``Mock()``/``patch()``/``MagicMock``, kein Netz; jede Kennung ist ein frischer Nutzer.

Etappe 08:00 -> 11:00 -> 15:00 Uhr (Ankunft), Ziel-Abschnitt bis 20:00 Uhr, Nacht ab
19:00 bis 06:00 Uhr. Wandern: unten rot < -8, orange < -3, gelb < 0. Skitouren:
unten -25/-18/-12, oben gelb >= 0, orange >= 2, rot >= 5. Alarm ab Orange.
"""
from __future__ import annotations

import json
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import pytest
from freezegun import freeze_time

from app.loader import get_snapshots_dir, save_trip
from app.models import (
    ForecastDataPoint, ForecastMeta, MetricConfig, NormalizedTimeseries, Provider,
    TripReportConfig,
)
from app.trip import Stage, Waypoint
from services.weather_cache import reset_shared_weather_cache_for_tests

from tests.helpers.alert_log_fixtures import LAT, LON
from tests.helpers.kanal_fake_transporte import (
    KANAELE, premium_profil_schreiben, premium_rueckadresse,
)
from tests.tdd._gsm7_charset import assert_gsm7_clean
from tests.tdd.test_3944_alarm_hoehengrenzen import (
    _eintraege, _mail, _pruefer, _sprache, _trip, _trip_konfig, _uid, rig,  # noqa: F401 -- Fixture
)
from tests.tdd.test_3945_alarm_schneehoehe import mit_stundenzeile

NACHT = "temp_night_min_c"
ZONE = ZoneInfo("Europe/Vienna")
TAG = date(2026, 7, 20)
MITTAG = "2026-07-20T10:00:00+00:00"        # 12:00 Uhr: Abschnitt 1 ist vorbei
NACH_ANKUNFT = "2026-07-20T16:30:00+00:00"  # 18:30 Uhr: nur das Ziel laeuft noch
NACH_ENDE = "2026-07-20T18:05:00+00:00"     # 20:05 Uhr: Ziel-Abschnitt beendet
VORABEND = "2026-07-19T16:00:00+00:00"      # Abend-Briefing fuer den Folgetag
SPAET_AM_ZIEL = "2026-07-20T19:30:00+00:00"  # 21:30 Uhr: Ankunft 21:00 war eben
SPAET_VORBEI = "2026-07-20T20:15:00+00:00"   # 22:15 Uhr: Ankunft + 1 h vorbei


# ───────────────────────────── Netzrand ──────────────────────────────────────

class NachtOpenMeteo:
    """Echter Provider-Fake: Stundenreihe nach Ortsstunde. ``nacht`` gilt ab
    ``nacht_ab`` bis 06:00 Uhr, sonst ``tag``; ``stunden`` setzt einzelne Stunden. ``abrufe`` = (Art, Schnee verlangt,
    Herkunft); Art „nacht" = Abruf ueber Mitternacht, „ziel" = Beginn 15:00 Uhr."""

    name = "openmeteo"

    def __init__(self) -> None:
        self.nacht, self.tag, self.boe, self.nacht_ab = -1.0, 10.0, 20.0, 21
        self.zone = ZONE
        self.stunden: dict[int, float] = {}
        self.kaputt: set[str] = set()
        # Fehler des gestoerten Abrufs; #3953 setzt hier die Anbieter-Ausnahme.
        self.fehler = lambda art: RuntimeError(f"Anbieter gestoert: {art}")
        self.laeufe = 0
        self.abrufe: list[tuple[str, bool, str]] = []

    def fetch_forecast(self, location, start=None, end=None,
                       enrich_ensemble: bool = True, enrich_snow: bool = True):
        from providers.call_log import resolve_call_source

        von, bis = start.astimezone(self.zone), end.astimezone(self.zone)
        art = "nacht" if bis.date() > von.date() else "ziel" if von.hour == 15 else "tag"
        self.abrufe.append((art, enrich_snow, resolve_call_source()))
        if art in self.kaputt:
            raise self.fehler(art)
        beginn = start.astimezone(timezone.utc).replace(minute=0, second=0, microsecond=0)
        punkte = []
        for i in range(int((end - beginn).total_seconds() // 3600) + 1):
            ts = beginn + timedelta(hours=i)
            h = ts.astimezone(self.zone).hour
            t2m = self.nacht if h >= self.nacht_ab or h <= 6 else self.tag
            punkte.append(ForecastDataPoint(ts=ts, t2m_c=self.stunden.get(h, t2m), wind10m_kmh=5.0,
                                            gust_kmh=self.boe, precip_1h_mm=0.0))
        return NormalizedTimeseries(
            meta=ForecastMeta(provider=Provider.OPENMETEO, model="test", grid_res_km=1.0),
            data=punkte)

    def nachtabrufe(self) -> list[tuple[str, bool, str]]:
        return [a for a in self.abrufe if a[0] == "nacht"]


@pytest.fixture
def netz(monkeypatch):
    import providers.base as register

    anbieter = NachtOpenMeteo()
    monkeypatch.delenv("GZ_TEST_FIXTURE_DIR", raising=False)
    if not register._PROVIDER_FACTORIES:
        register._load_providers()
    monkeypatch.setitem(register._PROVIDER_FACTORIES, "openmeteo", lambda: anbieter)
    reset_shared_weather_cache_for_tests()
    yield anbieter
    reset_shared_weather_cache_for_tests()


# ───────────────────────────── Trip und Laeufe ───────────────────────────────

def _nacht_trip(tag: str, template: str = "wandern", metrics=("temperature_night", "gust"),
                aus=(), ort=(LAT, LON), ankuenfte=("08:00", "11:00", "15:00")):
    trip = _trip(tag, template=template, metrics=metrics)
    trip.display_config.metrics += [MetricConfig(metric_id=m, enabled=False) for m in aus]
    trip.stages = [Stage(id="T1", name="Tag 1", date=TAG, waypoints=[
        Waypoint(id=f"G{i}", name=f"P{i}", lat=ort[0] + i / 50, lon=ort[1], elevation_m=1000 + 200 * i,
                 arrival_calculated=um) for i, um in enumerate(ankuenfte)])]
    trip.report_config = TripReportConfig(
        trip_id=tag, alert_on_changes=True, send_email=True, send_sms=True, send_telegram=True,
        send_premium_sms=True, morning_time=datetime(2026, 1, 1, 5).time(),
        evening_time=datetime(2026, 1, 1, 23).time())
    trip.official_alerts_enabled = False
    return trip


def _einstellungen(rig, uid: str, lang: str):  # noqa: F811
    seit = datetime.now(timezone.utc) - timedelta(minutes=5)
    premium_profil_schreiben(uid, reply_at=seit)
    _sprache(uid, lang)
    reset_shared_weather_cache_for_tests()
    return rig.settings(premium_reply_at=seit)


def _neu(rig, vorher: dict) -> dict[str, list[str]]:  # noqa: F811
    """Texte, die seit ``vorher`` zugestellt wurden, je Kanal."""
    import email

    def text(kanal, eintrag):
        if kanal != "email":
            return eintrag["text"]
        msg = email.message_from_string(eintrag["roh"])
        return next(t.get_payload(decode=True).decode() for t in msg.walk()
                    if t.get_content_type() == "text/plain")

    return {k: [text(k, e) for e in rig.angenommen[k][vorher[k]:]] for k in KANAELE}


def _briefing(rig, uid: str, trip, *, uhr: str = MITTAG, art: str = "morning",  # noqa: F811
              lang: str = "de") -> dict[str, list[str]]:
    """Ein regulaeres Briefing ueber den echten Versandweg; schreibt den Anker."""
    from services.trip_report_scheduler import TripReportSchedulerService

    vorher = {k: len(rig.angenommen[k]) for k in KANAELE}
    with freeze_time(uhr, tick=True):
        save_trip(trip, user_id=uid)
        einst = _einstellungen(rig, uid, lang)
        TripReportSchedulerService(settings=einst, user_id=uid)._send_trip_report(trip, art)
    assert (get_snapshots_dir(uid) / f"{trip.id}_{TAG}.json").exists(), "kein Schnappschuss"
    return _neu(rig, vorher)


def _alarm(rig, uid: str, netz, *, uhr: str | None = None, lang: str = "de",  # noqa: F811
           **wetter) -> dict[str, list[str]]:
    """Ein 15-Minuten-Lauf; ``wetter`` setzt nacht/tag/boe des Anbieters. Ohne
    ``uhr`` je Lauf 15 Minuten spaeter: Vergleichsbasis ist der NEUESTE Stand aus
    Briefing und Kanal-Merker (#3481)."""
    from services.trip_alert import TripAlertService

    netz.laeufe += 1
    uhr = uhr or (datetime.fromisoformat(MITTAG) + timedelta(minutes=15 * netz.laeufe)).isoformat()
    for name, wert in wetter.items():
        setattr(netz, name, wert)
    netz.abrufe.clear()
    vorher = {k: len(rig.angenommen[k]) for k in KANAELE}
    with freeze_time(uhr, tick=True):
        TripAlertService(settings=_einstellungen(rig, uid, lang), user_id=uid,
                         throttle_hours=0).check_all_trips()
    return _neu(rig, vorher)


def _aufbau(rig, tag: str, netz, nacht: float, lang: str = "de", **trip_args):  # noqa: F811
    uid, trip = _uid(tag), _nacht_trip(f"t-{tag}", **trip_args)
    netz.nacht = nacht
    _briefing(rig, uid, trip, lang=lang)
    return uid, trip


def _abschnitte(uid: str, trip) -> dict[str, float | None]:
    """{Abschnitt: gespeicherter Nachtwert} aus dem GELADENEN Schnappschuss."""
    from services.weather_snapshot import WeatherSnapshotService

    return {str(w.segment.segment_id): w.aggregated.temp_night_min_c
            for w in WeatherSnapshotService(user_id=uid).load_dated(trip.id, TAG)}


STUMM = {k: [] for k in KANAELE}


# ═══════════ AC-5 / AC-12 — Farbwechsel, Name, Einheit, Kuerzel ══════════════

@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac5_ac12_farbwechsel_alarmiert_einmal_in_allen_vier_kanaelen(rig, netz, lang):  # noqa: F811
    """-1 °C (gelb) -> -4 °C (orange): ein Alarm „Nacht"; das Tagestief (Temperatur
    ist mit an) bleibt still. Danach dieselbe Lage: nichts. 1 °C: Entwarnung."""
    uid, trip = _aufbau(rig, "n5", netz, -1.0, lang,
                        metrics=("temperature", "temperature_night", "gust"))
    assert _abschnitte(uid, trip) == {"1": None, "2": None, "Ziel": -1.0}
    neu = _alarm(rig, uid, netz, lang=lang, nacht=-4.0)
    assert {k: len(v) for k, v in neu.items()} == {k: 1 for k in KANAELE}, neu
    eintraege = _eintraege(uid)
    assert len(eintraege) == 1 and eintraege[0]["changes_count"] == 1, eintraege
    assert eintraege[0]["severity"] == "MODERATE", eintraege
    satz = ("Nacht von gelb auf orange verschärft: -1,0 °C → -4,0 °C" if lang == "de"
            else "Night worsened from yellow to orange: -1.0 °C → -4.0 °C")
    for kanal in ("email", "telegram"):
        text = neu[kanal][0]
        assert satz in text.replace("−", "-"), f"{kanal}: {text!r}"
        assert not re.search(r"\d\d:\d\d \|", text), f"{kanal}: Stundenzeile in {text!r}"
        assert "stärkste Stunde" not in text and "strongest hour" not in text, text
    for kanal in ("sms", "premium_sms"):
        text = neu[kanal][0]
        assert re.search(r"(?<!\w)N-1->-4:Y>O(?!@)", text), text
        assert len(text) <= 160
        assert_gsm7_clean(text, f"{kanal}/{lang}")
    assert _alarm(rig, uid, netz, lang=lang, nacht=-4.0) == STUMM
    entwarnung = _alarm(rig, uid, netz, lang=lang, nacht=1.0)
    wort = "Entwarnung Nacht" if lang == "de" else "All clear Night"
    assert wort in entwarnung["email"][0], entwarnung["email"]


# ═══════════ AC-6 — Skitouren: beide Seiten ══════════════════════════════════

@pytest.mark.parametrize("neu", [3.0, -20.0])
def test_ac6_skitouren_meldet_zu_warm_und_zu_kalt(rig, netz, neu):  # noqa: F811
    uid, _ = _aufbau(rig, "n6", netz, -3.0, template="skitouren")
    text = _alarm(rig, uid, netz, nacht=neu)["email"]
    assert len(text) == 1 and "Nacht von grün auf orange verschärft" in text[0], text
    assert f"-3,0 °C → {neu:.0f},0 °C" in text[0].replace("−", "-"), text


# ═══════════ AC-7 — nie geprueft, kein Nachtabruf ════════════════════════════

@pytest.mark.parametrize("args", [
    dict(template="wintersport"), dict(metrics=("gust",), aus=("temperature_night",)),
], ids=["wintersport", "abgewaehlt"])
def test_ac7_kein_alarm_und_kein_nachtabruf(rig, netz, args):  # noqa: F811
    uid, _ = _aufbau(rig, "n7", netz, -1.0, **args)
    assert _alarm(rig, uid, netz, nacht=-30.0) == STUMM
    assert netz.abrufe and netz.nachtabrufe() == []


def test_nachtabruf_ohne_schnee_mit_vorrang_herkunft_und_nutzer_des_alarms(
        rig, netz, monkeypatch):  # noqa: F811
    """Genau ein Nachtabruf je Lauf, mit den Rechten des Alarmabrufs."""
    from services.segment_weather import SegmentWeatherService

    uid, _ = _aufbau(rig, "n7b", netz, -1.0)
    echt, gesehen = SegmentWeatherService.fetch_segment_weather, []

    def aufzeichner(self, segment, **kw):
        if segment.end_time.astimezone(ZONE).date() > TAG:
            gesehen.append({k: kw.get(k) for k in (
                "priority", "user_id", "enrich_snow", "enrich_ensemble")})
        return echt(self, segment, **kw)

    monkeypatch.setattr(SegmentWeatherService, "fetch_segment_weather", aufzeichner)
    assert len(_alarm(rig, uid, netz, nacht=-4.0)["email"]) == 1
    assert gesehen == [dict(priority="alert_check", user_id=uid, enrich_snow=False,
                            enrich_ensemble=False)]
    (_, schnee, herkunft), = netz.nachtabrufe()
    andere = {h for art, _s, h in netz.abrufe if art != "nacht"}
    assert not schnee and {herkunft} == andere, netz.abrufe


# ═══════════ AC-8 — derselbe Wert wie im Briefing ════════════════════════════

@pytest.mark.parametrize("tag,neu_wetter", [
    (-12.0, {"nacht": -4.0}), (15.0, {"nacht": -4.0}), (15.0, {"stunden": {19: -4.0}}),
    (15.0, {"stunden": {5: -4.0}}),
], ids=["tag_kaelter", "tag_waermer", "kaelteste_stunde_19_uhr", "kaelteste_stunde_5_uhr"])
def test_ac8_alarm_nennt_den_nachtwert_des_briefings(rig, netz, tag, neu_wetter):  # noqa: F811
    """Abend-Briefing am Vortag, Alarm am Tag; danach zeigt ein Briefing mit
    denselben Daten denselben Nachtwert wie der Alarm (auch dieselbe Zeitzone)."""
    uid, trip = _uid("n8"), _nacht_trip("t-n8")
    netz.nacht, netz.tag, netz.nacht_ab = -1.0, tag, 19
    alt = _briefing(rig, uid, trip, uhr=VORABEND, art="evening")
    assert re.search(r"(?<!\w)N-1(?!\d)", alt["sms"][0]), alt["sms"]
    neu = _alarm(rig, uid, netz, **neu_wetter)
    assert len(neu["email"]) == 1 and "-1,0 °C → -4,0 °C" in neu["email"][0].replace("−", "-"), neu
    assert not re.search(r"\d\d:\d\d \|", neu["email"][0]), neu["email"]
    assert "N-1->-4:Y>O" in neu["sms"][0] and "@" not in neu["sms"][0], neu["sms"]
    uid2 = _uid("n8b")
    gleich = _briefing(rig, uid2, trip, uhr=VORABEND, art="evening")
    assert re.search(r"(?<!\w)N-4(?!\d)", gleich["sms"][0]), gleich["sms"]


# ═══════════ AC-9 / AC-10 — fehlender Wert ═══════════════════════════════════

def test_ac9_alter_schnappschuss_alarmiert_nur_die_boeen(rig, netz):  # noqa: F811
    uid, trip = _aufbau(rig, "n9", netz, -1.0)
    pfad = get_snapshots_dir(uid) / f"{trip.id}_{TAG}.json"
    daten = json.loads(pfad.read_text())
    for abschnitt in daten["segments"]:
        abschnitt["aggregated"].pop(NACHT, None)
    pfad.write_text(json.dumps(daten))
    assert set(_abschnitte(uid, trip).values()) == {None}
    text = _alarm(rig, uid, netz, nacht=-9.0, boe=70.0)["email"]
    assert len(text) == 1 and "Böen" in text[0] and "Nacht" not in text[0], text


def test_ac9_ac10_gescheiterter_nachtabruf_behaelt_den_vergleichswert(rig, netz):  # noqa: F811
    uid, _ = _aufbau(rig, "n10", netz, -1.0)
    netz.kaputt = {"nacht"}
    text = _alarm(rig, uid, netz, nacht=-4.0, boe=70.0)["email"]
    assert len(netz.nachtabrufe()) == 1
    assert len(text) == 1 and "Böen" in text[0] and "Nacht" not in text[0], text
    netz.kaputt = set()
    text = _alarm(rig, uid, netz)["email"]
    assert len(text) == 1 and "Nacht von gelb auf orange" in text[0], text


def test_fehlt_der_ziel_abschnitt_gibt_es_keinen_nachtabruf(rig, netz):  # noqa: F811
    """Der Nachtwert haengt nie an einem anderen Abschnitt als dem letzten."""
    from services.weather_snapshot import WeatherSnapshotService

    uid, trip = _aufbau(rig, "n10z", netz, -1.0)
    netz.kaputt = {"ziel"}
    text = _alarm(rig, uid, netz, nacht=-9.0, boe=70.0)["email"]
    assert netz.nachtabrufe() == []
    assert len(text) == 1 and "Nacht" not in text[0], text
    anker = WeatherSnapshotService(user_id=uid).load_alarm_anchor(trip.id, "email")
    # Issue #3953: das ausgefallene Ziel (und der beendete Abschnitt 1) bleiben erhalten.
    assert [(str(s.segment.segment_id), s.aggregated.temp_night_min_c) for s in anker] == [
        ("1", None), ("2", None), ("Ziel", -1.0)]


def test_nachtabruf_haelt_die_frist_des_laufs_ein(rig, netz):  # noqa: F811
    """Ist die Frist verbraucht, entfaellt der Nachtabruf; die frischen
    Abschnitte bleiben."""
    import time

    from services import parallel_fetch
    from services.trip_alert import TripAlertService

    uid, trip = _aufbau(rig, "n10f", netz, -1.0)
    netz.abrufe.clear()
    with freeze_time(MITTAG, tick=True):
        dienst = TripAlertService(settings=_einstellungen(rig, uid, "de"), user_id=uid)
        basis = dienst._get_cached_weather(trip, tagesgleicher_anker_noetig=True)
        frisch = dienst._fetch_fresh_weather(basis)
        jetzt = time.monotonic()
        aus = dienst._mit_frischem_nachtwert(frisch, basis, ZONE, "test", jetzt - 1)
        ein = dienst._mit_frischem_nachtwert(frisch, basis, ZONE, "test", jetzt + 20)
    assert parallel_fetch and netz.nachtabrufe() == [("nacht", False, "test")]
    assert [w.aggregated.temp_night_min_c for w in aus] == [None, None]
    assert [w.aggregated.temp_night_min_c for w in ein] == [None, -1.0]
    assert frisch[-1].aggregated.temp_night_min_c is None  # Original unberuehrt


def test_ac10_null_grad_ersetzt_den_alten_vergleichswert(rig, netz):  # noqa: F811
    """0,0 °C ist ein frischer Wert, kein Ausfall: der Merker traegt danach 0, nicht -1."""
    from services.weather_snapshot import WeatherSnapshotService

    uid, trip = _aufbau(rig, "n10n", netz, -1.0)
    text = _alarm(rig, uid, netz, nacht=0.0, boe=70.0)["email"]
    assert len(text) == 1 and "Böen" in text[0], text
    anker = WeatherSnapshotService(user_id=uid).load_alarm_anchor(trip.id, "email")
    assert anker[-1].aggregated.temp_night_min_c == 0.0


def test_null_grad_zaehlt_als_vergleichswert_und_als_neuer_wert(rig, netz):  # noqa: F811
    uid, _ = _aufbau(rig, "n0", netz, 0.0)
    text = _alarm(rig, uid, netz, nacht=-4.0)["email"]
    assert len(text) == 1 and "0,0 °C → -4,0 °C" in text[0].replace("−", "-"), text
    text = _alarm(rig, uid, netz, nacht=0.0)["email"]
    assert len(text) == 1 and "Entwarnung Nacht" in text[0], text


def test_ohne_datierten_schnappschuss_gilt_der_nachtwert_des_undatierten(rig, netz):  # noqa: F811
    """Fehlt der datierte Stand (Schreibfehler, Verlust), vergleicht der Alarm
    gegen den undatierten desselben Briefings."""
    uid, trip = _aufbau(rig, "n10u", netz, -1.0)
    (get_snapshots_dir(uid) / f"{trip.id}_{TAG}.json").unlink()
    text = _alarm(rig, uid, netz, nacht=-4.0)["email"]
    assert len(text) == 1 and "-1,0 °C → -4,0 °C" in text[0].replace("−", "-"), text


# ═══════════ Ortszeit in Suedamerika ═════════════════════════════════════════

@pytest.mark.parametrize("ort,zone,uhr", [
    # Chile, UTC-4, 13:15 Uhr: die Nacht beginnt 19:00 Uhr = 23:00 UTC und laeuft
    # ueber den UTC-Tageswechsel; in UTC endete sie schon um 02:00 Uhr Ortszeit.
    ((-33.64, -70.35), "America/Santiago", "2026-07-20T17:15:00+00:00"),
    # Peru, UTC-5, 19:30 Uhr am Etappentag, in UTC schon der Folgetag; der
    # Ziel-Abschnitt laeuft bis 20:00 Uhr = 01:00 UTC.
    ((-9.12, -77.60), "America/Lima", "2026-07-21T00:30:00+00:00"),
], ids=["nachtfenster_in_ortszeit", "etappentag_nach_utc_mitternacht"])
def test_nacht_und_etappentag_folgen_der_ortszeit(rig, netz, ort, zone, uhr):  # noqa: F811
    """Kaelteste Stunde ist 05:00 Uhr Ortszeit."""
    uid, trip = _uid("nsa"), _nacht_trip("t-nsa", ort=ort)
    netz.zone = ZoneInfo(zone)
    _briefing(rig, uid, trip, uhr="2026-07-20T17:00:00+00:00")
    assert _abschnitte(uid, trip) == {"1": None, "2": None, "Ziel": -1.0}
    text = _alarm(rig, uid, netz, uhr=uhr, stunden={5: -4.0})["email"]
    assert len(text) == 1 and "-1,0 °C → -4,0 °C" in text[0].replace("−", "-"), text


# ═══════════ AC-11 — zwei Nutzer ═════════════════════════════════════════════

@pytest.mark.parametrize("reihenfolge", [("a", "b"), ("b", "a")])
def test_ac11_nur_der_nutzer_mit_kaelterer_nacht_bekommt_den_alarm(
        rig, netz, reihenfolge):  # noqa: F811
    neu, uids = {"a": -4.0, "b": -1.0}, {}
    for wer in reihenfolge:
        uids[wer], _ = _aufbau(rig, f"n11{wer}", netz, -1.0)
    texte = {wer: _alarm(rig, uids[wer], netz, nacht=neu[wer]) for wer in reihenfolge}
    assert texte["b"] == STUMM and all(len(v) == 1 for v in texte["a"].values()), texte
    assert rig.angenommen["premium_sms"][-1]["to"] == premium_rueckadresse(uids["a"])
    assert len(_eintraege(uids["a"])) == 1 and _eintraege(uids["b"]) == []


# ═══════════ AC-15 / AC-16 — Pruefzeit und Sprung ════════════════════════════

def test_ac15_nach_der_ankunft_ja_nach_dem_ziel_abschnitt_nein(rig, netz):  # noqa: F811
    uid, _ = _aufbau(rig, "n15", netz, -1.0)
    assert _alarm(rig, uid, netz, uhr=NACH_ENDE, nacht=-4.0) == STUMM
    assert netz.nachtabrufe() == []
    text = _alarm(rig, uid, netz, uhr=NACH_ANKUNFT)["email"]
    assert len(text) == 1 and "-1,0 °C → -4,0 °C" in text[0].replace("−", "-"), text


def test_ac15_spaete_ankunft_prueft_bis_eine_stunde_danach(rig, netz):  # noqa: F811
    """Ankunft 21:00 Uhr, nach dem Tagesfenster: die Nacht beginnt 22:00 Uhr.
    Die Ankunftsstunde (-12 °C) gehoert nicht zur Nacht, 22:00 Uhr schon."""
    def spaet(tag):
        uid, trip = _aufbau(rig, tag, netz, -1.0, ankuenfte=("08:00", "11:00", "21:00"))
        # Ohne Abend-Briefing (23:00): sein Vorlauf wuerde um 22:15 den Lauf sperren.
        trip.report_config.evening_enabled = False
        save_trip(trip, user_id=uid)
        return uid

    uid = spaet("n15s")
    netz.stunden = {21: -12.0, 22: -4.0}
    texte = _alarm(rig, uid, netz, uhr=SPAET_AM_ZIEL)
    assert len(netz.nachtabrufe()) == 1
    assert all(len(v) == 1 for v in texte.values()), texte
    assert "-1,0 °C → -4,0 °C" in texte["email"][0].replace("−", "-"), texte["email"]

    netz.stunden = {}
    uid = spaet("n15v")
    assert _alarm(rig, uid, netz, uhr=SPAET_VORBEI, nacht=-4.0) == STUMM
    assert netz.nachtabrufe() == []


def test_ac16_weiter_rot_erst_ab_dem_sprung_der_tiefsttemperatur(rig, netz):  # noqa: F811
    uid, _ = _aufbau(rig, "n16", netz, -1.0)
    assert "auf rot" in _alarm(rig, uid, netz, nacht=-10.0)["email"][0]
    assert _alarm(rig, uid, netz, nacht=-10.0 - SPRUNG + 0.5) == STUMM
    text = _alarm(rig, uid, netz, nacht=-10.0 - SPRUNG)["email"]
    assert len(text) == 1 and "Nacht weiter rot" in text[0], text


#: Spalte „standard" der Vorgabentabelle fuer die Tiefsttemperatur.
SPRUNG = 5.0


# ═══════════ AC-12 — Alarm-Mail-Pruefer ══════════════════════════════════════

@pytest.mark.parametrize("lang", ["de", "en"])
@pytest.mark.parametrize("wert", [3.0, -20.0])
def test_ac12_pruefer_besteht_gegen_die_nacht_mail(rig, netz, lang, wert):  # noqa: F811
    uid, _ = _aufbau(rig, "n12p", netz, -3.0, lang, template="skitouren")
    assert len(_alarm(rig, uid, netz, lang=lang, nacht=wert)["email"]) == 1
    pruefer, wahl = _pruefer(), ("temperature_night",)

    def pruefe(metrics, template):
        ok, fehler, _ = pruefer.validate_message(
            _mail(rig), _trip_konfig(metrics, template=template), "trip")
        return ok, " ".join(fehler)

    ok, fehler = pruefe(wahl, "skitouren")
    assert ok, fehler
    # Gegenprobe: andere Grenzen, Alarm nie, abgewaehlt -> Befund. Wandern -8/-3/0 ohne
    # obere Seite: -3 = gelb (nicht unter -3), 3 = gruen, -20 = rot.
    farben = {3.0: {"de": "gelb → grün", "en": "yellow → green"},
              -20.0: {"de": "gelb → rot", "en": "yellow → red"}}[wert][lang]
    assert f"Soll-Farbe {farben}" in pruefe(wahl, "wandern")[1]
    assert "steht auf nie" in pruefe(wahl, "wintersport")[1]
    assert "ohne aktive Alarmquelle" in pruefe(("gust",), "skitouren")[1]
    # Ausdruecklich abgewaehlt gilt auch, wenn die Temperatur an ist.
    konfig = _trip_konfig(("temperature",), template="skitouren")
    konfig["display_config"]["metrics"].append({"metric_id": "temperature_night", "enabled": False})
    fehler = pruefer.validate_message(_mail(rig), konfig, "trip")[1]
    assert any("ohne aktive Alarmquelle" in f for f in fehler), fehler


@pytest.mark.parametrize("lang,label", [("de", "Nacht"), ("en", "Night")])
def test_ac12_pruefer_meldet_stundenzeilen_der_nacht(rig, netz, lang, label):  # noqa: F811
    """Buendel mit Boeen (die haben Stundenzeilen); eine unter der Nacht -> Befund."""
    uid, _ = _aufbau(rig, "n12s", netz, -1.0, lang)
    assert len(_alarm(rig, uid, netz, lang=lang, nacht=-4.0, boe=90.0)["email"]) == 1
    pruefer = _pruefer()
    konfig = _trip_konfig(("temperature_night", "gust"), template="wandern")
    ok, fehler, _ = pruefer.validate_message(_mail(rig), konfig, "trip")
    assert ok, fehler
    ok, fehler, _ = pruefer.validate_message(mit_stundenzeile(_mail(rig), label), konfig, "trip")
    befund = f"{label}: Stundenzeile 10:00 bei einer Größe ohne Tagesverlauf"
    assert not ok and fehler == [f"HTML: {befund}", f"Text: {befund}"], fehler


@pytest.mark.parametrize("auswahl", [
    None, ["gust_max_kmh"], [NACHT], [{"metric_id": "temperature_night", "aggregation": "min"}],
], ids=["nie_eingestellt", "nur_boeen", "nacht_als_schluessel", "nacht_als_objekt"])
@pytest.mark.parametrize("template", ["skitouren", "wintersport"])
def test_ac12_pruefer_lehnt_die_nacht_im_orts_vergleich_ab(rig, netz, template, auswahl):  # noqa: F811
    """Grund ist die Groesse selbst, egal was der Orts-Vergleich auswaehlt oder welche
    Vorlage gilt (Wintersport: im Trip „Alarm ab" nie)."""
    uid, _ = _aufbau(rig, "n12v", netz, -3.0, template="skitouren")
    assert len(_alarm(rig, uid, netz, nacht=-20.0)["email"]) == 1
    dc = {"ampel": {"template": template}}
    if auswahl is not None:
        dc["active_metrics"] = auswahl
    ok, fehler, _ = _pruefer().validate_message(
        _mail(rig), {"id": "cp", "display_config": dc}, "vergleich")
    assert not ok
    for art in ("HTML", "Text"):
        assert (f"{art}: Nacht: Ereignis zu temperature_night, aber die Größe gibt es im "
                "Orts-Vergleich nicht") in fehler, fehler


# ═══════════ Staging-Anker, Orts-Vergleich, Katalog ══════════════════════════

def test_ac12_staging_anker_loest_den_nacht_alarm_aus(rig, netz):  # noqa: F811
    from services.staging_weather_anchor import set_weather_anchor

    uid, trip = _uid("n12s"), _nacht_trip("t-n12s")
    netz.nacht = -4.0
    with freeze_time(MITTAG, tick=True):
        save_trip(trip, user_id=uid)
        _einstellungen(rig, uid, "de")
        antwort = set_weather_anchor(uid, "trip", trip.id, None, {NACHT: -3})
    assert (antwort["fresh"], antwort["anchor"]) == ({NACHT: -4.0}, {NACHT: -1.0})
    assert _abschnitte(uid, trip) == {"1": None, "2": None, "Ziel": -1.0}
    text = _alarm(rig, uid, netz)["email"]
    assert len(text) == 1 and "Nacht von gelb auf orange" in text[0], text


@pytest.mark.parametrize("auswahl", [None, ["temp_min_c", "gust_max_kmh"]])
def test_orts_vergleich_prueft_die_nacht_nie(auswahl):
    from services.ampel_alarm import alarmfaehige_felder
    from services.compare_alert import vergleich_alarm_groessen

    dc = {"ampel": {"template": "wandern"}}
    if auswahl is not None:
        dc["active_metrics"] = auswahl
    g = vergleich_alarm_groessen({"id": "cp", "display_config": dc})
    felder = {f.field for f, _ab in alarmfaehige_felder(
        g["ampel"], g["display_config"], g["supplement_missing_levels"])}
    assert "temp_min_c" in felder and NACHT not in felder, felder


def test_katalogbezug_erzeugt_keine_auswertung_und_keine_stelle():
    """AC-14: der Rueckweg Feld -> Metrik darf weder Auswertung noch Ausblick-
    oder Tabellenspalte freischalten und kein Kuerzel aendern."""
    from app.metric_catalog import (
        available_aggregations, get_metric, metric_and_aggregation_for_field, stellen_sperre,
    )

    assert metric_and_aggregation_for_field(NACHT)[0] == "temperature_night"
    assert available_aggregations("temperature_night") == []
    assert stellen_sperre("temperature_night", "outlook", "trip") == "kein_tageswert"
    assert get_metric("temperature_night").sms_code == ""
