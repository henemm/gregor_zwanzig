"""#3776: Profil Sommer-Trekking bekommt die Grundauswahl der Vorlage Alpen-Trekking.

SPEC: docs/specs/modules/fix_3776_sommer_trekking_vorlage.md (AC-1 .. AC-5)

Kern-Schicht, ohne Mock: rohe Trip-Dicts laufen durch den echten Lader
(``app.loader.load_trip_from_dict``); erwartete Metriklisten stehen von Hand
im Test (Register-Folge), damit ein Fehler in ``WEATHER_TEMPLATES`` oder in
der Zuordnung nicht still in die Erwartung wandert.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

_ROOT = Path(__file__).resolve().parents[2]
_SRC = _ROOT / "src"
if str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from app.loader import load_trip_from_dict  # noqa: E402

#: Vorlagen in Register-Folge, von Hand (Stand WEATHER_TEMPLATES 2026-12-04).
ALPEN_TREKKING = ["temperature", "temperature_night", "wind_chill", "wind", "gust",
                  "precipitation", "rain_probability", "thunder", "snowfall_limit",
                  "cloud_total", "cloud_low", "visibility", "uv_index", "freezing_level"]
ALLGEMEIN = ["temperature", "temperature_night", "wind", "gust", "precipitation",
             "rain_probability", "cloud_total", "sunshine"]
WANDERN = ["temperature", "temperature_night", "humidity", "wind", "gust", "precipitation",
           "rain_probability", "cloud_total", "sunshine", "uv_index"]
WINTERSPORT = ["temperature", "temperature_night", "wind_chill", "wind", "gust",
               "precipitation", "cloud_total", "visibility", "sunshine", "snow_depth",
               "fresh_snow"]

#: Bisherige Ampel-Zuordnung (vor #3776), von Hand: Profilwert -> Vorlage.
AMPEL_BISHER = {
    "summer_trekking": "alpen-trekking",
    "wandern": "wandern",
    "wintersport": "wintersport",
    "allgemein": "allgemein",
}


def _trip(**extra) -> dict:
    trip = {
        "id": "t3776",
        "name": "Testtrip 3776",
        "stages": [{
            "id": "T1", "name": "Tag 1", "date": "2026-07-15",
            "waypoints": [{"id": "G1", "name": "Start", "lat": 47.0, "lon": 11.0,
                           "elevation_m": 2000}],
        }],
    }
    trip.update(extra)
    return trip


def _aktiv(trip) -> list[str]:
    return [m.metric_id for m in trip.display_config.metrics if m.enabled]


# --- AC-1 -------------------------------------------------------------------

def test_ac1_sommer_trekking_ohne_display_config_alpen_trekking():
    """GIVEN Profil summer_trekking ohne display_config/weather_config
    WHEN geladen THEN genau die 14 Metriken der Vorlage Alpen-Trekking."""
    trip = load_trip_from_dict(_trip(aggregation={"profile": "summer_trekking"}))
    assert _aktiv(trip) == ALPEN_TREKKING


def test_ac1_sommer_trekking_nur_placements_alpen_trekking():
    """GIVEN display_config traegt nur ``placements`` (keine Anzeige-Einstellung)
    WHEN geladen THEN ebenfalls Alpen-Trekking, placements bleibt erhalten."""
    placements = {"rows": [{"metric_id": "wind", "places": {"email": True}}]}
    trip = load_trip_from_dict(_trip(aggregation={"profile": "summer_trekking"},
                                     display_config={"placements": placements}))
    assert _aktiv(trip) == ALPEN_TREKKING
    assert trip.display_config.placements == placements


# --- AC-2 -------------------------------------------------------------------

@pytest.mark.parametrize("profil,erwartet", [
    ("wandern", WANDERN),
    ("wintersport", WINTERSPORT),
    ("allgemein", ALLGEMEIN),
])
def test_ac2_andere_profile_eigene_vorlage(profil, erwartet):
    trip = load_trip_from_dict(_trip(aggregation={"profile": profil}))
    assert _aktiv(trip) == erwartet


@pytest.mark.parametrize("extra", [{}, {"aggregation": {}}, {"aggregation": {"profile": None}}],
                         ids=["ohne_aggregation", "ohne_profil", "profil_null"])
def test_ac2_ohne_profil_allgemein(extra):
    trip = load_trip_from_dict(_trip(**extra))
    assert _aktiv(trip) == ALLGEMEIN


# --- AC-3 -------------------------------------------------------------------

def test_ac3_unbekanntes_profil_laedt_mit_allgemein():
    trip = load_trip_from_dict(_trip(aggregation={"profile": "gibt_es_nicht"}))
    assert _aktiv(trip) == ALLGEMEIN


@pytest.mark.parametrize("wert", ["gibt_es_nicht", "", None])
def test_ac3_vorlage_fuer_profil_unbekannt_allgemein(wert):
    from app.profile import vorlage_fuer_profil
    assert vorlage_fuer_profil(wert) == "allgemein"


# --- AC-4 -------------------------------------------------------------------

def test_ac4_zuordnung_genau_einmal_geteilt():
    """Ampel und Briefing nutzen dieselbe Zuordnung (ein Objekt, keine Kopie)."""
    from app import ampel, profile
    assert profile.PROFIL_ZU_VORLAGE == {"summer_trekking": "alpen-trekking"}
    assert getattr(ampel, "_PROFIL_ZU_VORLAGE", profile.PROFIL_ZU_VORLAGE) \
        is profile.PROFIL_ZU_VORLAGE


def test_ac4_ampel_und_briefing_gleiche_vorlage_wie_bisher():
    from app.ampel import template_for_profil
    from app.profile import ActivityProfile, vorlage_fuer_profil
    for p in ActivityProfile:
        assert vorlage_fuer_profil(p.value) == AMPEL_BISHER[p.value], p
        assert template_for_profil(p.value) == AMPEL_BISHER[p.value], p


# --- AC-5 -------------------------------------------------------------------

_EIGENE = [{"metric_id": "temperature", "enabled": True},
           {"metric_id": "sunshine", "enabled": True}]


def _wc(namen: list[str]) -> dict:
    return {"trip_id": "t3776", "enabled_metrics": list(namen),
            "updated_at": "2026-11-01T00:00:00+00:00"}


def test_ac5_eigene_metrikauswahl_bleibt():
    """Eigene Auswahl wird nicht durch die Grundauswahl ersetzt: das Profil
    hat keinen Einfluss (gleiches Ergebnis wie mit Profil allgemein)."""
    dc = {"trip_id": "t3776", "metrics": _EIGENE}
    sommer = _aktiv(load_trip_from_dict(_trip(aggregation={"profile": "summer_trekking"},
                                              display_config=dc)))
    allgemein = _aktiv(load_trip_from_dict(_trip(aggregation={"profile": "allgemein"},
                                                 display_config=dc)))
    assert sommer == allgemein
    assert sommer[:2] == ["temperature", "sunshine"]
    assert "wind_chill" not in sommer and "snowfall_limit" not in sommer


def test_ac5_weather_config_bleibt_vorrangig():
    trip = load_trip_from_dict(_trip(aggregation={"profile": "summer_trekking"},
                                     weather_config=_wc(["temp_max_c", "wind_max_kmh"])))
    aktiv = _aktiv(trip)
    assert "temperature" in aktiv and "wind" in aktiv
    assert "wind_chill" not in aktiv and "snowfall_limit" not in aktiv
