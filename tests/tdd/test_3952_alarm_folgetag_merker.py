"""TDD RED -- Alarm-Merker gilt nur fuer den Etappentag, fuer den er gemeldet wurde (#3952).

SPEC: docs/specs/fast/alarm_folgetag_merker.md (AC-1 bis AC-5).

Wirkstelle wie ``test_3945_alarm_nacht.py``: echtes Briefing, echter Alarm-Lauf
(``TripAlertService.check_all_trips``), gespeicherter Merker. Gestellt sind nur Uhr,
Wetteranbieter am Netzrand und die Kanal-Gegenstellen. Ablauf: Trip mit zwei
Etappentagen und nur Abend-Briefing. Tag 1: Abend-Briefing um 18:00 Uhr (nennt fuer Tag 2
-1 °C), danach Alarm um 18:30 Uhr (Nacht -4 °C, der Merker entsteht nach dem Briefing). Tag 2: der Alarm muss
gegen -1 °C vergleichen, nicht gegen den Merker -4 °C vom Vortag.
"""
from __future__ import annotations

from datetime import timedelta

import pytest

from app.loader import save_trip
from app.trip import Stage

from tests.tdd.test_3944_alarm_hoehengrenzen import rig  # noqa: F401 -- Fixture
from tests.tdd.test_3945_alarm_nacht import (  # noqa: F401 -- Fixtures
    NACH_ANKUNFT, STUMM, TAG, VORABEND, _alarm, _briefing, _nacht_trip, _uid, netz,
)

NACHT = "temp_night_min_c:Ziel"
BOEEN = "gust_max_kmh:Ziel"
TAG2 = TAG + timedelta(days=1)
ABEND_1 = NACH_ANKUNFT                          # 18:30 Uhr Tag 1
BRIEFING = "2026-07-20T16:00:00+00:00"          # 18:00 Uhr Tag 1: Abend-Briefing fuer Tag 2
ABEND_2 = "2026-07-21T16:30:00+00:00"           # 18:30 Uhr Tag 2


def _zustand(uid: str, trip):
    from services.alert_state import AlertStateService

    dienst = AlertStateService(user_id=uid)
    return dienst, dienst.load(trip.id)


def _ohne(uid: str, trip, *felder: str) -> None:
    dienst, zustand = _zustand(uid, trip)
    for eintrag in zustand.values():
        if isinstance(eintrag, dict):
            for feld in felder:
                eintrag.pop(feld, None)
    dienst.save(trip.id, zustand)


def _zwei_tage(rig, netz, tag: str, **wetter):  # noqa: F811
    """Tag 1: Alarm (Merker entsteht); Abend-Briefing fuer Tag 2 mit dem alten Wert."""
    uid, trip = _uid(tag), _nacht_trip(f"t-{tag}")
    trip.stages.append(Stage(id="T2", name="Tag 2", date=TAG2, waypoints=trip.stages[0].waypoints))
    netz.nacht = -1.0
    _briefing(rig, uid, trip, uhr=VORABEND, art="evening")   # Tag 1
    _briefing(rig, uid, trip, uhr=BRIEFING, art="evening")   # Tag 2, vor dem Alarm: setzt den Merker zurueck
    assert len(_alarm(rig, uid, netz, uhr=ABEND_1, **wetter)["email"]) == 1  # Merker entsteht danach
    netz.nacht, netz.boe = -1.0, 20.0
    return uid, trip


def test_merker_traegt_den_etappentag(rig, netz):  # noqa: F811
    uid, trip = _zwei_tage(rig, netz, "f0", nacht=-4.0)
    assert _zustand(uid, trip)[1][NACHT]["stage_date"] == TAG.isoformat()


def test_ac1_nacht_merker_vom_vortag_verdeckt_den_briefing_wert_nicht(rig, netz):  # noqa: F811
    uid, trip = _zwei_tage(rig, netz, "f1", nacht=-4.0)
    text = _alarm(rig, uid, netz, uhr=ABEND_2, nacht=-4.0)["email"]
    assert len(text) == 1 and "Nacht von gelb auf orange" in text[0], text


def test_ac2_boeen_merker_vom_vortag_verdeckt_den_briefing_wert_nicht(rig, netz):  # noqa: F811
    uid, trip = _zwei_tage(rig, netz, "f2", boe=70.0)
    assert BOEEN in _zustand(uid, trip)[1]
    text = _alarm(rig, uid, netz, uhr=ABEND_2, boe=70.0)["email"]
    assert len(text) == 1 and "Böen" in text[0], text


def test_ac3_derselbe_wert_am_selben_etappentag_bleibt_still(rig, netz):  # noqa: F811
    uid, trip = _zwei_tage(rig, netz, "f3", nacht=-4.0)
    assert len(_alarm(rig, uid, netz, uhr=ABEND_2, nacht=-4.0)["email"]) == 1
    assert _alarm(rig, uid, netz, uhr=ABEND_2, nacht=-4.0) == STUMM


def test_ac4_altmerker_ohne_stage_date_vom_selben_tag_gilt(rig, netz):  # noqa: F811
    uid, trip = _zwei_tage(rig, netz, "f4a", nacht=-4.0)
    assert len(_alarm(rig, uid, netz, uhr=ABEND_2, nacht=-4.0)["email"]) == 1
    _ohne(uid, trip, "stage_date")
    assert _alarm(rig, uid, netz, uhr=ABEND_2, nacht=-4.0) == STUMM


def test_ac4_altmerker_ohne_stage_date_vom_vortag_gilt_nicht(rig, netz):  # noqa: F811
    uid, trip = _zwei_tage(rig, netz, "f4b", nacht=-4.0)
    _ohne(uid, trip, "stage_date")
    text = _alarm(rig, uid, netz, uhr=ABEND_2, nacht=-4.0)["email"]
    assert len(text) == 1 and "Nacht von gelb auf orange" in text[0], text


def test_ac4_merker_ohne_datum_und_ohne_zeit_gilt_wie_bisher(rig, netz):  # noqa: F811
    uid, trip = _zwei_tage(rig, netz, "f4c", nacht=-4.0)
    _ohne(uid, trip, "stage_date", "reported_at")
    assert _alarm(rig, uid, netz, uhr=ABEND_2, nacht=-4.0) == STUMM


def test_ac5_ohne_etappentag_gilt_der_merker_unveraendert():
    """Ortsvergleich: ohne ``tag`` bleibt der Merker Bezug, auch mit altem stage_date."""
    from services.ampel_alarm import _bezug

    feld = type("F", (), {"field": "temp_night_min_c"})()
    alt = {"unten": (-1.0, None)}
    zustand = {NACHT: {"last_reported_value": -4.0, "stage_date": "2020-01-01",
                       "reported_at": "2020-01-01T10:00:00+00:00"}}
    assert _bezug(feld, alt, "Ziel", zustand) == {"unten": (-4.0, None)}
    assert _bezug(feld, alt, "Ziel", zustand, "2026-07-21") == alt


def _bezug_mit(eintrag: dict, tag: str = "2026-07-21", zone=None):
    from services.ampel_alarm import _bezug

    feld = type("F", (), {"field": "temp_night_min_c"})()
    return _bezug(feld, {"unten": (-1.0, None)}, "Ziel", {NACHT: eintrag}, tag, zone)


def test_merker_desselben_tages_ist_bezug():
    """Mutationsfund F001: der Merker vom selben Etappentag gilt als Bezug."""
    erwartet = {"unten": (-4.0, None)}
    assert _bezug_mit({"last_reported_value": -4.0, "stage_date": "2026-07-21"}) == erwartet


def test_altmerker_ortsdatum_zaehlt_in_der_zone():
    """Mutationsfund F002: 23:30 UTC ist in Ortszeit (UTC+2) schon der Folgetag."""
    from zoneinfo import ZoneInfo

    eintrag = {"last_reported_value": -4.0, "reported_at": "2026-07-20T23:30:00+00:00"}
    zone = ZoneInfo("Europe/Berlin")
    assert _bezug_mit(eintrag, "2026-07-21", zone) == {"unten": (-4.0, None)}
    assert _bezug_mit(eintrag, "2026-07-20", zone) == {"unten": (-1.0, None)}


def test_altmerker_mit_unlesbarem_zeitstempel_gilt_wie_bisher():
    """Mutationsfund F002: kaputtes ``reported_at`` fuehrt nicht zum Absturz."""
    erwartet = {"unten": (-4.0, None)}
    assert _bezug_mit({"last_reported_value": -4.0, "reported_at": "kein-datum"}) == erwartet
    assert _bezug_mit({"last_reported_value": -4.0, "reported_at": None}) == erwartet


def test_stage_date_geht_dem_zeitstempel_vor():
    """Mutationsfund M6: ``stage_date`` entscheidet, auch wenn ``reported_at`` anders datiert."""
    eintrag = {"last_reported_value": -4.0, "stage_date": "2026-07-21",
               "reported_at": "2026-07-19T10:00:00+00:00"}
    assert _bezug_mit(eintrag) == {"unten": (-4.0, None)}
    eintrag["stage_date"] = "2026-07-19"
    assert _bezug_mit(eintrag) == {"unten": (-1.0, None)}
