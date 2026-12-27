"""Skalenwoerter der vereinfachten Darstellung in beiden Sprachen (Issue #2674, AC-4).

SPEC: docs/specs/modules/i18n_p11_api_meldungen_ratsche_2674.md AC-4.

Die deutschen Erwartungen sind die Woerter der Ist-Fassung vor der Umstellung
(``git show origin/main:src/services/weather_metrics.py``, Stand 2175114cd).
Echte Funktionen, kein Mock.
"""
from __future__ import annotations

import pytest

from output.metric_format import wort


def _skala(name):
    """#4077: die Altfunktionen aus weather_metrics sind entfallen; die Skalen
    laufen ueber ``metric_format.wort`` (Signatur ``(wert, lang="de")``)."""
    def fn(wert, lang="de"):
        return wort(name, wert, lang)
    fn.__name__ = name
    return fn


wind_wort = _skala("wind_strength")
niederschlag_stunde_wort = _skala("precip_intensity")
niederschlag_tag_wort = _skala("precip_daily_sum")
regen_wort = _skala("rain_probability")
sonne_wort = _skala("sunshine")

# (Funktion, Wert, de (Ist-Fassung), en (Glossar/Spec))
FAELLE = [
    (wind_wort, 0.0, "schwach", "weak"),
    (wind_wort, 9.9, "schwach", "weak"),
    (wind_wort, 10.0, "mäßig", "moderate"),
    (wind_wort, 24.9, "mäßig", "moderate"),
    (wind_wort, 25.0, "stark", "strong"),
    (wind_wort, 39.9, "stark", "strong"),
    (wind_wort, 40.0, "sehr stark", "very strong"),
    (niederschlag_stunde_wort, 0.0, "trocken", "dry"),
    (niederschlag_stunde_wort, 0.1, "leicht", "light"),
    (niederschlag_stunde_wort, 2.0, "leicht", "light"),
    (niederschlag_stunde_wort, 2.1, "mäßig", "moderate"),
    (niederschlag_stunde_wort, 10.0, "mäßig", "moderate"),
    (niederschlag_stunde_wort, 10.1, "stark", "heavy"),
    (niederschlag_tag_wort, 0.0, "trocken", "dry"),
    (niederschlag_tag_wort, 5.0, "leicht", "light"),
    (niederschlag_tag_wort, 5.1, "mäßig", "moderate"),
    (niederschlag_tag_wort, 20.0, "mäßig", "moderate"),
    (niederschlag_tag_wort, 20.1, "stark", "heavy"),
    (regen_wort, 24.9, "unwahrscheinlich", "unlikely"),
    (regen_wort, 25.0, "möglich", "possible"),
    (regen_wort, 49.9, "möglich", "possible"),
    (regen_wort, 50.0, "wahrscheinlich", "likely"),
    (regen_wort, 74.9, "wahrscheinlich", "likely"),
    (regen_wort, 75.0, "sehr wahrscheinlich", "very likely"),
    (sonne_wort, 1.9, "trübe", "overcast"),
    (sonne_wort, 2.0, "wechselhaft", "changeable"),
    (sonne_wort, 4.9, "wechselhaft", "changeable"),
    (sonne_wort, 5.0, "freundlich", "fair"),
    (sonne_wort, 7.9, "freundlich", "fair"),
    (sonne_wort, 8.0, "sonnig", "sunny"),
]


@pytest.mark.parametrize("fn,wert,de,en", FAELLE)
def test_skalenwort_ohne_lang_bleibt_deutsch(fn, wert, de, en):
    assert fn(wert) == de
    assert fn(wert, lang="de") == de


@pytest.mark.parametrize("fn,wert,de,en", FAELLE)
def test_skalenwort_englisch(fn, wert, de, en):
    assert fn(wert, lang="en") == en


@pytest.mark.parametrize("fn", [wind_wort, regen_wort,
                                sonne_wort])
def test_none_ist_strich_in_beiden_sprachen(fn):
    assert fn(None) == "–"
    assert fn(None, lang="en") == "–"


@pytest.mark.parametrize("fn", [niederschlag_stunde_wort, niederschlag_tag_wort])
def test_niederschlag_none_ist_trocken(fn):
    assert fn(None) == "trocken"
    assert fn(None, lang="en") == "dry"
