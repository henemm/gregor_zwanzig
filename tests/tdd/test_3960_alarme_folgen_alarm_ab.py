"""Issue #3960: alle Alarme folgen „Alarm ab", die alten Stufen wirken nicht mehr.

SPEC: docs/specs/fast/feat-3960-alarme-folgen-alarm-ab.md (AC-1 bis AC-6, AC-8;
AC-7, die Nacht-Warnung, steht in ``test_feat16_night_watch_alarm.py``, die
Trip-Uebersicht zu AC-5 in den Modelltests des Frontends).

Jeder Fall laeuft ueber den echten Weg: das Abo liegt als Datei beim Nutzer,
wird mit dem echten Lader gelesen und vom Alarm-Lauf geprueft
(``check_and_send_alerts`` bzw. ``check_all_compare_presets``). Beobachtet
wird, welche Groessen das Alarm-Protokoll des Nutzers als gemeldet nennt und ob
eine Mail hinausging. Kein Mock; Wetter und Versand ueber die vorhandenen
DI-Naehte.
"""
from __future__ import annotations

import json
import uuid
from datetime import datetime, timedelta

import pytest

from app.loader import get_data_dir, load_trip, save_location, save_trip
from app.models import MetricConfig, ThunderLevel, TripReportConfig, UnifiedWeatherDisplayConfig
from app.trip import Stage, Trip, Waypoint
from app.user import SavedLocation
from tests.helpers.alert_log_fixtures import (
    LAT, LON, compare_data_root, read_log, settings_email_only, weather,
)
from tests.helpers.briefing_zeiten import briefing_zeiten_fuer_trip
from tests.helpers.compare_briefings import write_compare_briefings
from tests.helpers.ortstag import ortstag
from tests.tdd.test_alarm_folgt_ampel_stufenwechsel import _Quelle

ARTEN = ["trip", "orte"]
TH, RAIN = "thunder_onset_utc", "precip_heavy_onset_utc"
#: Protokoll-Paare der beiden Beginn-Alarme.
GEWITTER, REGEN = ("thunder", "onset"), ("precipitation", "onset")

#: Katalog-Groesse -> Kennungen in der Auswahl eines Orte-Abos.
_ORTE_AUSWAHL = {
    "thunder": ["thunder_level_max"], "precipitation": ["precip_sum_mm"],
    "freezing_level": ["freezing_level_m"], "gust": ["gust_max_kmh"],
    "temperature": ["temp_max_c"], "wind": ["wind_max_kmh"],
}
_ID = "abo-3960"


def _uid(tag: str) -> str:
    uid = f"tdd-3960-{tag}-{uuid.uuid4().hex[:6]}"
    pfad = get_data_dir(uid) / "user.json"
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps({"tier": "premium"}))
    return uid


def _ampel(alarm_ab: dict[str, str]) -> dict:
    return {"template": "allgemein", "metrics": {m: {"alarm_ab": ab} for m, ab in alarm_ab.items()}}


def _trip_ablegen(uid: str, auswahl: dict[str, bool], alarm_ab: dict[str, str], stufen) -> None:
    stage = Stage(id="T1", name="Tag 1", date=ortstag(LAT, LON), waypoints=[
        Waypoint(id="G1", name="Start", lat=LAT, lon=LON, elevation_m=1000.0)])
    trip = Trip(
        id=_ID, name="Abo 3960", stages=[stage], official_warnings=None, corridors=[],
        display_config=UnifiedWeatherDisplayConfig(
            trip_id=_ID, metric_alert_levels=stufen, ampel=_ampel(alarm_ab),
            metrics=[MetricConfig(metric_id=m, enabled=an) for m, an in auswahl.items()]),
    )
    morgen, abend = briefing_zeiten_fuer_trip(trip)
    trip.report_config = TripReportConfig(
        trip_id=_ID, send_email=True, alert_on_changes=True, morning_time=morgen, evening_time=abend)
    trip.alert_cooldown_minutes = 0
    trip.official_alert_triggers_enabled = False
    save_trip(trip, user_id=uid)


def _orte_ablegen(uid: str, auswahl: dict[str, bool], alarm_ab: dict[str, str], stufen) -> None:
    save_location(SavedLocation(id="loc-a", name="Ort A", lat=LAT, lon=LON, elevation_m=1000), user_id=uid)
    dc: dict = {"ampel": _ampel(alarm_ab),
                "active_metrics": [k for m, an in auswahl.items() if an for k in _ORTE_AUSWAHL[m]]}
    if stufen is not None:
        dc["metric_alert_levels"] = stufen
    write_compare_briefings(compare_data_root() / uid, [{
        "id": _ID, "name": "Abo 3960", "user_id": uid, "location_ids": ["loc-a"],
        "schedule": "daily", "weekday": 4, "profil": "ALLGEMEIN", "hour_from": 9, "hour_to": 16,
        "empfaenger": ["dummy@example.com"], "created_at": "2026-08-01T00:00:00Z",
        "alert_cooldown_minutes": 0, "display_config": dc,
    }])


def _abo(art: str, uid: str, *, auswahl, alarm_ab, stufen=None) -> None:
    (_trip_ablegen if art == "trip" else _orte_ablegen)(uid, auswahl, alarm_ab, stufen)


def _alarm_lauf(art: str, uid: str, alt: dict, neu: dict) -> list[str]:
    """Ein Alarm-Lauf ueber das gespeicherte Abo; Rueckgabe: die Mails."""
    mails: list[str] = []

    def senke(subject, body, **_kw):
        mails.append(subject)

    if art == "trip":
        from services.trip_alert import TripAlertService

        TripAlertService(
            settings=settings_email_only(), user_id=uid, throttle_hours=0, mail_sink=senke,
        ).check_and_send_alerts(
            load_trip(get_data_dir(uid) / "briefings" / f"{_ID}.json", user_id=uid),
            [weather(1, **alt)], fresh_weather=[weather(1, **neu)])
    else:
        from services.compare_alert import CompareAlertService
        from services.compare_weather_snapshot import CompareWeatherSnapshotService

        CompareWeatherSnapshotService(user_id=uid).save(
            _ID, "loc-a", _Quelle(**alt).fetch("loc-a", LAT, LON))
        CompareAlertService(
            settings=settings_email_only(), user_id=uid, weather_source=_Quelle(**neu),
            mail_sink=senke).check_all_compare_presets()
    return mails


def _gemeldet(art: str, alt: dict, neu: dict, **abo) -> set[tuple[str, str]]:
    """Welche Groessen (Metrik, Auswertung) meldet der Alarm-Lauf eines frischen
    Nutzers mit diesem Abo? Mail und Protokoll muessen zueinander passen."""
    uid = _uid(art)
    _abo(art, uid, **abo)
    mails = _alarm_lauf(art, uid, alt, neu)
    paare = {(m["metric_id"], m["aggregation"])
             for e in read_log(uid)["entries"] for m in e.get("metrics", [])}
    assert bool(mails) is bool(paare), (mails, paare)
    return paare


def _beginn(gewitter: float | None = None, regen: float | None = None) -> dict:
    basis = datetime(2026, 8, 20)
    return {f: basis + timedelta(hours=h) for f, h in ((TH, gewitter), (RAIN, regen)) if h is not None}


BEIDE = {"thunder": True, "precipitation": True}


# ═══ AC-1: „Nie" schaltet den Beginn-Alarm ab ════════════════════════════════


@pytest.mark.parametrize("art", ARTEN)
@pytest.mark.parametrize("groesse,feld,paar", [
    ("thunder", TH, GEWITTER), ("precipitation", RAIN, REGEN)])
@pytest.mark.parametrize("von,nach", [(16, 12), (12, 16)])
def test_ac1_nie_schaltet_den_beginn_alarm_ab(art, groesse, feld, paar, von, nach):
    basis = datetime(2026, 8, 20)
    alt, neu = {feld: basis.replace(hour=von)}, {feld: basis.replace(hour=nach)}
    auswahl = {groesse: True}
    # Positivkontrolle: dieselbe Lage alarmiert mit „Orange".
    assert _gemeldet(art, alt, neu, auswahl=auswahl, alarm_ab={groesse: "orange"}) == {paar}
    assert _gemeldet(art, alt, neu, auswahl=auswahl, alarm_ab={groesse: "never"}) == set()


# ═══ AC-2: Orange, Rot, Vorlage: ab 1 h frueher, ab 3 h spaeter ══════════════


@pytest.mark.parametrize("art", ARTEN)
@pytest.mark.parametrize("alarm_ab", [
    {}, {"thunder": "orange", "precipitation": "orange"},
    {"thunder": "red", "precipitation": "red"}], ids=["vorlage", "orange", "rot"])
@pytest.mark.parametrize("verschiebung,meldet", [
    (-1, True), (-0.5, False), (2, False), (2.5, False), (3, True)])
def test_ac2_grenzen_der_verschiebung(art, alarm_ab, verschiebung, meldet):
    nach = 12 + verschiebung
    assert _gemeldet(art, _beginn(12, 12), _beginn(nach, nach), auswahl=BEIDE,
                     alarm_ab=alarm_ab) == ({GEWITTER, REGEN} if meldet else set())


# ═══ AC-3: je Groesse einzeln; abgewaehlt meldet nie ═════════════════════════


@pytest.mark.parametrize("art", ARTEN)
@pytest.mark.parametrize("alarm_ab,soll", [
    ({"thunder": "orange", "precipitation": "orange"}, {GEWITTER, REGEN}),
    ({"thunder": "never", "precipitation": "orange"}, {REGEN}),
    ({"thunder": "orange", "precipitation": "never"}, {GEWITTER}),
    ({"thunder": "never", "precipitation": "never"}, set()),
])
def test_ac3_jede_groesse_folgt_ihrem_eigenen_alarm_ab(art, alarm_ab, soll):
    assert _gemeldet(art, _beginn(16, 16), _beginn(12, 12), auswahl=BEIDE, alarm_ab=alarm_ab) == soll


@pytest.mark.parametrize("art", ARTEN)
@pytest.mark.parametrize("abgewaehlt,soll", [("thunder", {REGEN}), ("precipitation", {GEWITTER})])
def test_ac3_abgewaehlte_groesse_meldet_nie_einen_beginn(art, abgewaehlt, soll):
    assert _gemeldet(
        art, _beginn(16, 16), _beginn(12, 12), auswahl={**BEIDE, abgewaehlt: False},
        alarm_ab={"thunder": "orange", "precipitation": "orange"}) == soll


# ═══ AC-4: gespeicherte alte Stufen aendern nichts ═══════════════════════════

_GROESSEN = ("thunder_onset", "precipitation_heavy_onset", "thunder_level", "precipitation_sum",
             "precipitation_change", "freezing_level", "wind_gust", "wind_change", "temperature_max")
STUFEN = {
    "off": {g: "off" for g in _GROESSEN},
    "entspannt": {g: "entspannt" for g in _GROESSEN},
    "sensibel": {g: "sensibel" for g in _GROESSEN},
    "alt_schluessel_off": {"snow_line": "off", "gust_max_kmh": "off"},
}
_ALLES = {"thunder": True, "precipitation": True, "freezing_level": True, "gust": True, "wind": True,
          "temperature": True}
_ORANGE = {m: "orange" for m in _ALLES}
#: Alt/neu und die gemeldeten Groessen OHNE alte Stufen. Verschiebungen um 1 h
#: nach vorn (entspannt schwiege) und 2 h nach hinten (sensibel meldete).
LAGEN = {
    "beginn_1h_frueher": (_beginn(12, 12), _beginn(11, 11), {GEWITTER, REGEN}),
    "beginn_2h_spaeter": (_beginn(12, 12), _beginn(14, 14), set()),
    "beginn_3h_spaeter": (_beginn(12, 12), _beginn(15, 15), {GEWITTER, REGEN}),
    "nullgradgrenze": ({"freezing_level_m": 1250}, {"freezing_level_m": 900}, {("freezing_level", "min")}),
    "uebrige": (
        {"gust_max_kmh": 20.0, "thunder_level_max": ThunderLevel.NONE, "precip_sum_mm": 0.0},
        {"gust_max_kmh": 50.0, "thunder_level_max": ThunderLevel.HIGH, "precip_sum_mm": 7.0},
        {("gust", "max"), ("thunder", "max"), ("precipitation", "sum")}),
}


@pytest.mark.parametrize("art", ARTEN)
@pytest.mark.parametrize("lage", LAGEN)
@pytest.mark.parametrize("stufen", [None, *STUFEN])
def test_ac4_alte_stufen_aendern_keinen_alarm(art, lage, stufen):
    alt, neu, soll = LAGEN[lage]
    assert _gemeldet(art, alt, neu, auswahl=_ALLES, alarm_ab=_ORANGE,
                     stufen=STUFEN.get(stufen)) == soll


@pytest.mark.parametrize("stufen", [None, {"thunder_onset": "sensibel", "wind_gust": "standard"}])
def test_ac4_leere_metrik_auswahl_meldet_keinen_beginn(stufen):
    """Ein Abo mit leerer Auswahl bekommt keine neuen Beginn-Alarme, auch nicht
    ueber alte Stufen (Orte; am Trip ergaenzt der Lader die Anlege-Auswahl)."""
    assert _gemeldet("orte", _beginn(16, 16), _beginn(12, 12), auswahl={},
                     alarm_ab={}, stufen=stufen) == set()


@pytest.mark.parametrize("stufen", [None, *STUFEN])
@pytest.mark.parametrize("alarm_ab,soll", [
    ({}, {GEWITTER, REGEN}), ({"thunder": "never"}, {REGEN})])
def test_ac4_orte_abo_ohne_auswahl_folgt_ebenso_alarm_ab(stufen, alarm_ab, soll):
    """Orte-Abo, das die Groessen nie eingestellt hat (kein ``active_metrics``)."""
    uid = _uid("legacy")
    _abo("orte", uid, auswahl=BEIDE, alarm_ab=alarm_ab, stufen=STUFEN.get(stufen))
    pfad = get_data_dir(uid) / "briefings" / f"{_ID}.json"
    preset = json.loads(pfad.read_text())
    del preset["display_config"]["active_metrics"]
    pfad.write_text(json.dumps(preset))
    _alarm_lauf("orte", uid, _beginn(12, 12), _beginn(11, 11))
    assert {(m["metric_id"], m["aggregation"]) for e in read_log(uid)["entries"]
            for m in e["metrics"]} == soll


# ═══ AC-5: alte Stufen sind keine Alarmquelle ════════════════════════════════


@pytest.mark.parametrize("stufen", [None, *STUFEN])
@pytest.mark.parametrize("alarm_ab,alarmiert", [("never", False), ("orange", True), ("red", True)])
def test_ac5_alarmquelle_ohne_wetteraenderungen(stufen, alarm_ab, alarmiert):
    """„Wetteraenderungen" aus: Quelle ist allein eine gewaehlte Groesse, deren
    „Alarm ab" nicht „Nie" ist. Gemessen an der Regel und am Alarm-Lauf."""
    from services.trip_alert import trip_alarmquelle_aktiv

    uid = _uid("ac5")
    _abo("trip", uid, auswahl={"gust": True}, alarm_ab={"gust": alarm_ab}, stufen=STUFEN.get(stufen))
    pfad = get_data_dir(uid) / "briefings" / f"{_ID}.json"
    roh = json.loads(pfad.read_text())
    roh["report_config"]["alert_on_changes"] = False
    pfad.write_text(json.dumps(roh))
    trip = load_trip(pfad, user_id=uid)
    assert (trip.display_config.metric_alert_levels is None) is (stufen is None), "Messaufbau"
    assert trip_alarmquelle_aktiv(trip) is alarmiert
    mails = _alarm_lauf("trip", uid, {"gust_max_kmh": 20.0}, {"gust_max_kmh": 70.0})
    assert bool(mails) is alarmiert


# ═══ AC-6: Test-Alarm eines Orte-Abos ════════════════════════════════════════


@pytest.mark.parametrize("auswahl", [None, _ALLES, {"temperature": True}, {}],
                         ids=["nie_eingestellt", "alles", "nur_temperatur", "leer"])
@pytest.mark.parametrize("stufen", STUFEN)
def test_ac6_test_alarm_wie_ohne_alte_stufen(auswahl, stufen):
    from services.alert_test_service import AlertTestService
    from tests.tdd._compare_kette_fixtures import preset_laden

    def beispiele(alte_stufen):
        uid = _uid("ac6")
        _abo("orte", uid, auswahl=auswahl or {}, alarm_ab={}, stufen=alte_stufen)
        preset = preset_laden(uid, _ID)
        if auswahl is None:
            del preset["display_config"]["active_metrics"]
        return [(c.metric, c.threshold, c.old_value, c.new_value)
                for c in AlertTestService(uid, settings_email_only()).beispiel_aenderungen(preset, "1")]

    ohne = beispiele(None)
    assert ohne, "Messaufbau: der Test-Alarm nennt immer mindestens ein Beispiel"
    assert beispiele(STUFEN[stufen]) == ohne


# ═══ AC-8: gespeicherte Stufen bleiben je Nutzer erhalten ════════════════════


@pytest.mark.parametrize("art", ARTEN)
def test_ac8_speichern_erhaelt_die_alten_stufen_je_nutzer(art):
    """Zwei Nutzer mit derselben Abo-Kennung; jeder laedt und speichert mit einer
    anderen Aenderung (die Schreibwege des Go-Servers prueft
    ``internal/handler/alte_stufen_bleiben_3960_test.go``)."""
    from services.scheduler_dispatch_service import save_compare_preset_pause

    stufen = {_uid("a"): {"thunder_onset": "off", "freezing_level": "off", "wind_gust": "sensibel"},
              _uid("b"): {"thunder_level": "entspannt", "precipitation_heavy_onset": "sensibel"}}
    pfade = {uid: get_data_dir(uid) / "briefings" / f"{_ID}.json" for uid in stufen}
    for uid, s in stufen.items():
        _abo(art, uid, auswahl=_ALLES, alarm_ab=_ORANGE, stufen=s)
    for uid, s in stufen.items():
        andere = {u: p.read_bytes() for u, p in pfade.items() if u != uid}
        if art == "trip":
            trip = load_trip(pfade[uid], user_id=uid)
            trip.name = f"Neu {uid}"
            save_trip(trip, user_id=uid)
        else:
            assert save_compare_preset_pause(uid, _ID) is True
        gespeichert = json.loads(pfade[uid].read_text())
        assert gespeichert["display_config"]["metric_alert_levels"] == s
        assert gespeichert["name"] == f"Neu {uid}" if art == "trip" else gespeichert["paused_at"]
        assert {u: pfade[u].read_bytes() for u in andere} == andere
