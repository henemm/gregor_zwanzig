"""TDD RED — Issue #16, AC-2/AC-3: Etappenfeld ``night_watch`` im Python-Loader.

SPEC: docs/specs/modules/feat_16_nacht_ueberwachen.md

Echter Loader, echte Datei: ``night_watch: true`` ueberlebt Laden und Speichern
(Read-Modify-Write), ein Bestandstrip bekommt das Feld nie (weder null noch
false), ein ungueltiger Wert gilt als "aus".
"""
from __future__ import annotations

import json

import pytest

from tests.helpers.briefing_imminent_fixtures import (
    clean_uid, fresh_uid, load_trip_obj, read_trip_raw, write_trip,
)


@pytest.fixture
def uid():
    u = fresh_uid("nw16")
    clean_uid(u)
    yield u
    clean_uid(u)


def _mit_feld(uid: str, trip_id: str, wert) -> None:
    from app.loader import get_briefings_dir

    pfad = get_briefings_dir(uid) / f"{trip_id}.json"
    data = json.loads(pfad.read_text())
    data["stages"][1]["night_watch"] = wert
    pfad.write_text(json.dumps(data))


def _speichern(uid: str, trip) -> None:
    from app.loader import save_trip

    save_trip(trip, user_id=uid)


def test_feld_true_ueberlebt_laden_und_speichern(uid):
    write_trip(uid, "t16a", morgen_stunde=6, abend_stunde=18)
    _mit_feld(uid, "t16a", True)
    trip = load_trip_obj(uid, "t16a")
    assert trip.stages[1].night_watch is True
    assert trip.stages[0].night_watch is None
    _speichern(uid, trip)
    roh = read_trip_raw(uid, "t16a")
    assert roh["stages"][1]["night_watch"] is True
    assert "night_watch" not in roh["stages"][0]


def test_bestand_ohne_feld_bleibt_ohne_feld(uid):
    write_trip(uid, "t16b", morgen_stunde=6, abend_stunde=18)
    trip = load_trip_obj(uid, "t16b")
    assert all(s.night_watch is None for s in trip.stages)
    _speichern(uid, trip)
    roh = read_trip_raw(uid, "t16b")
    assert all("night_watch" not in s for s in roh["stages"])


@pytest.mark.parametrize("wert", [False, "ja", 1, None, "true"])
def test_ungueltiger_oder_falscher_wert_gilt_als_aus(uid, wert):
    write_trip(uid, "t16c", morgen_stunde=6, abend_stunde=18)
    _mit_feld(uid, "t16c", wert)
    trip = load_trip_obj(uid, "t16c")
    assert not trip.stages[1].night_watch
    _speichern(uid, trip)
    assert "night_watch" not in read_trip_raw(uid, "t16c")["stages"][1]
