"""Issue #4197: EINE Stelle liefert die Fortbewegung fuer Trip und Orte (#4195)."""
from types import SimpleNamespace

import pytest

from app.loader import compare_preset_from_dict
from core.naismith import fortbewegung_von


def test_orte_gespeicherte_fortbewegung_ueberlebt_das_laden():
    preset = compare_preset_from_dict({"id": "c1", "fortbewegung": "mtb"})
    assert preset.fortbewegung == "mtb"
    assert fortbewegung_von(preset) == "mtb"
    assert fortbewegung_von(preset.raw) == "mtb"


@pytest.mark.parametrize("roh", [{}, {"fortbewegung": None}, {"fortbewegung": "boot"}])
def test_orte_ohne_gueltige_angabe_liefern_none(roh):
    assert fortbewegung_von(compare_preset_from_dict({"id": "c1", **roh})) is None


def test_trip_liefert_tempo_bzw_altfeld():
    trip = SimpleNamespace(stages=[], tempo={"fortbewegung": "ski", "grundtempo_kmh": 3})
    assert fortbewegung_von(trip) == "ski"
    alt = SimpleNamespace(stages=[], tempo=None, activity="fahrrad_20")
    assert fortbewegung_von(alt) == "rad"
