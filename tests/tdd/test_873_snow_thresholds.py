"""Issue #873: Schneehoehe/Schneefallgrenze als SMS-Display-Filter -- entfallen.

Echte Tests gegen _wintersport() (KEINE Mocks).

#3819 (Epic #3260 S6c): die Spec-Schwelle ``MetricSpec.threshold`` ist
entfernt. Kein Aufrufer setzte sie mehr (die gespeicherte ``sms_threshold``
wirkt seit #2792 S1c-4b nicht, E1). Die frueheren Filterfaelle AC-1..4
(SD erst ab Schwelle, SL invers nur bis Schwelle) pruefen daher jetzt, dass
die Werte unabhaengig von der frueheren Schwelle erscheinen; AC-5 (kein
Schwellwert -> Token unveraendert) bleibt wortgleich.

Kuerzel seit #1435 E3b: SD (Schneehoehe) / SL (Schneefallgrenze).
"""
from __future__ import annotations

import pytest

from src.output.tokens.builder import _wintersport
from src.output.tokens.dto import DailyForecast, MetricSpec
from tests.helpers.ampel_allgemein import AMPEL_ALLGEMEIN


def _day(snow_depth_cm=None, snowfall_limit_m=None) -> DailyForecast:
    """Minimal DailyForecast — nur die fuer Schnee relevanten Felder."""
    return DailyForecast(
        snow_depth_cm=snow_depth_cm,
        snowfall_limit_m=snowfall_limit_m,
    )


def _symbols(tokens) -> set[str]:
    return {t.symbol for t in tokens}


# --- AC-1..4 (#3819): kein Schwellen-Filter mehr ----------------------------

@pytest.mark.parametrize("snow_depth_cm", [5.0, 20.0, 25.0])
def test_ac1_ac2_snow_depth_token_wertunabhaengig(snow_depth_cm):
    """Frueher: SD erst ab Schwelle 20. Jetzt: SD bei jedem Wert."""
    day = _day(snow_depth_cm=snow_depth_cm)
    tokens = _wintersport(day, {"SD": MetricSpec(symbol="SD")}, "morning",
                          ampel=AMPEL_ALLGEMEIN)
    assert "SD" in _symbols(tokens), (snow_depth_cm, tokens)


@pytest.mark.parametrize("snowfall_limit_m", [1500.0, 2000.0, 3000.0])
def test_ac3_ac4_snowfall_limit_token_wertunabhaengig(snowfall_limit_m):
    """Frueher: SL invers nur bis Schwelle 2000. Jetzt: SL bei jedem Wert."""
    day = _day(snowfall_limit_m=snowfall_limit_m)
    tokens = _wintersport(day, {"SL": MetricSpec(symbol="SL")}, "morning",
                          ampel=AMPEL_ALLGEMEIN)
    assert "SL" in _symbols(tokens), (snowfall_limit_m, tokens)


# --- AC-5: Kein Schwellwert -> Token erscheint unveraendert (Regress) -----

def test_ac5_snow_depth_present_without_threshold():
    day = _day(snow_depth_cm=5.0)
    # threshold default None -> kein Filter, alter Wert (5 < 20) darf erscheinen.
    by_sym = {"SD": MetricSpec(symbol="SD")}

    tokens = _wintersport(day, by_sym, "morning", ampel=AMPEL_ALLGEMEIN)

    assert "SD" in _symbols(tokens), (
        "AC-5: Ohne Schwellwert MUSS SD unveraendert erscheinen (Regress)"
    )


def test_ac5_snowfall_limit_present_without_threshold():
    day = _day(snowfall_limit_m=3000.0)
    # threshold default None -> kein Filter, hohe SL (3000) darf erscheinen.
    by_sym = {"SL": MetricSpec(symbol="SL")}

    tokens = _wintersport(day, by_sym, "morning", ampel=AMPEL_ALLGEMEIN)

    assert "SL" in _symbols(tokens), (
        "AC-5: Ohne Schwellwert MUSS SL unveraendert erscheinen (Regress)"
    )


def test_ac5_no_spec_at_all_present():
    # Gar keine MetricSpec -> _visible() liefert True, Token unveraendert.
    day = _day(snow_depth_cm=5.0, snowfall_limit_m=3000.0)
    by_sym: dict[str, MetricSpec] = {}

    tokens = _wintersport(day, by_sym, "morning", ampel=AMPEL_ALLGEMEIN)

    syms = _symbols(tokens)
    assert "SD" in syms and "SL" in syms, (
        "AC-5: Ohne jede MetricSpec muessen SD und SL unveraendert erscheinen"
    )
