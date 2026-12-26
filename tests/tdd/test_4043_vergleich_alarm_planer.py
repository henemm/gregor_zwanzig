"""Issue #4043 (S6d3e, Teil von #4017/#3825): Grenzen in Tagesvergleich,
Trip-Alarm und Report-Planer im Katalog.

SPEC: docs/specs/fast/schwelle-vergleich-alarm-planer-4043.md

Die Grenzen der Vortags-Zeile (Altweg), der Briefing-Regen-Ankuendigung im
Radar-Alarm und des Trend-Hinweises im Report-Planer standen als Zahlen in den
Diensten. Sie wandern in den Katalog, ihre Anwendung nach ``metric_format``.

- AC-1/AC-3 (Bestand): die Tabellen sind vom Stand VOR dem Umbau abgeschrieben
  (am alten Code ermittelt) und liefen dort gruen gegen den Dienst.
- AC-2: die Ankuendigungs-Regel des Alarms (``>= 0.5`` mm, fehlend = nein) als
  ``metric_format.briefing_regen_angekuendigt`` (vor dem Umbau rot).
- AC-4: Katalog-Grenze geaendert, Ergebnis folgt (echte Funktionen, nur die
  Katalog-DATEN per monkeypatch ersetzt).
- AC-5 prueft tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py.

Keine Mocks.
"""
from __future__ import annotations

import pytest

from services.day_comparison import (
    ComparisonDirection,
    DayComparison,
    DayComparisonEntry,
    MetricDelta,
    _missing_delta,
    summarize_day_comparison,
)
from services.trip_report_scheduler import _trend_note

AEHNLICH = "Vergleich zum Vortag: heute ähnliches Wetter wie gestern"
WAERMER = "Vergleich zum Vortag: heute wärmer als gestern"
KAELTER = "Vergleich zum Vortag: heute kälter als gestern"
NASSER = "Vergleich zum Vortag: heute nasser als gestern"
TROCKENER = "Vergleich zum Vortag: heute trockener als gestern"


def _delta(v):
    if v is None:
        return _missing_delta()
    return MetricDelta(delta=v, direction=ComparisonDirection.EQUAL)


def _entry(temp, precip, sid=1):
    return DayComparisonEntry(
        segment_id=sid,
        temp_min=_missing_delta(), temp_max=_delta(temp),
        wind_max=_missing_delta(), gust_max=_missing_delta(),
        precip_sum=_delta(precip), thunder=_missing_delta(),
    )


def _vortag(*entries, lang="de"):
    return summarize_day_comparison(DayComparison(list(entries)), lang=lang)


# --- AC-1: Vortags-Zeile ohne Metrik-Auswahl ------------------------------

TEMP = [
    (1.49, AEHNLICH), (1.5, AEHNLICH), (1.51, WAERMER),
    (-1.49, AEHNLICH), (-1.5, AEHNLICH), (-1.51, KAELTER),
    (0, AEHNLICH), (None, AEHNLICH),
]

REGEN = [
    (0.99, AEHNLICH), (1.0, AEHNLICH), (1.01, NASSER),
    (-0.99, AEHNLICH), (-1.0, AEHNLICH), (-1.01, TROCKENER),
    (0, AEHNLICH), (None, AEHNLICH),
]


@pytest.mark.parametrize("delta,text", TEMP)
def test_ac1_temperatur_grenze(delta, text):
    assert _vortag(_entry(delta, None)) == text


@pytest.mark.parametrize("delta,text", REGEN)
def test_ac1_regen_grenze(delta, text):
    assert _vortag(_entry(None, delta)) == text


def test_ac1_mittel_und_summe_ueber_segmente():
    # Temperatur: Mittel (1.0 + 2.2) / 2 = 1.6 > 1.5; Regen: Summe 0.6 + 0.6 = 1.2 > 1.0
    assert _vortag(_entry(1.0, 0.6, 1), _entry(2.2, 0.6, 2)) == (
        "Vergleich zum Vortag: heute wärmer und nasser als gestern")
    # Mittel (1.0 + 1.9) / 2 = 1.45 bleibt unter der Grenze, Summe 0.5 auch
    assert _vortag(_entry(1.0, 0.25, 1), _entry(1.9, 0.25, 2)) == AEHNLICH


def test_ac1_englisch():
    assert _vortag(_entry(2, None), lang="en") == (
        "Compared with yesterday: today warmer than yesterday")


# --- AC-2: Briefing-Regen angekuendigt (Radar-Alarm) ----------------------

ANGEKUENDIGT = [
    (None, False), (0, False), (0.49, False), (0.5, True), (0.51, True), (3, True),
]


@pytest.mark.parametrize("mm,erwartet", ANGEKUENDIGT)
def test_ac2_briefing_regen_angekuendigt(mm, erwartet):
    from output.metric_format import briefing_regen_angekuendigt

    assert briefing_regen_angekuendigt(mm) is erwartet


# --- AC-3: Trend-Hinweis des Report-Planers ------------------------------

TREND_REGEN = [(4.9, None), (5, None), (5.1, "Regen 5 mm"), (6, "Regen 6 mm")]
TREND_WIND = [(39, None), (40, None), (41, "Böen bis 41 km/h")]


@pytest.mark.parametrize("mm,hinweis", TREND_REGEN)
def test_ac3_trend_regen(mm, hinweis):
    assert _trend_note("NONE", mm, 0) == hinweis


@pytest.mark.parametrize("kmh,hinweis", TREND_WIND)
def test_ac3_trend_wind(kmh, hinweis):
    assert _trend_note("NONE", 0, kmh) == hinweis


def test_ac3_trend_beide():
    assert _trend_note("NONE", 6, 41) == "Regen 6 mm · Böen bis 41 km/h"


# --- Verarbeitung in metric_format (vor dem Umbau rot) --------------------

@pytest.mark.parametrize("mid,delta,erwartet", [
    ("temperature", 1.5, None), ("temperature", 1.51, True),
    ("temperature", -1.5, None), ("temperature", -1.51, False),
    ("precipitation", 1.0, None), ("precipitation", 1.01, True),
    ("precipitation", -1.0, None), ("precipitation", -1.01, False),
])
def test_vortag_richtung_funktion(mid, delta, erwartet):
    from output.metric_format import vortag_richtung

    assert vortag_richtung(mid, delta) is erwartet


@pytest.mark.parametrize("mid,wert,erwartet", [
    ("precipitation", 5, False), ("precipitation", 5.1, True),
    ("wind", 40, False), ("wind", 41, True),
])
def test_trend_notiz_spuerbar_funktion(mid, wert, erwartet):
    from output.metric_format import trend_notiz_spuerbar

    assert trend_notiz_spuerbar(mid, wert) is erwartet


# --- AC-4: Katalog-Grenze wirkt im Dienst ---------------------------------

def test_ac4_vortag_folgt_katalog(monkeypatch):
    import app.metric_catalog as k

    assert _vortag(_entry(2.0, None)) == WAERMER
    monkeypatch.setitem(k.VORTAG_ALTWEG_SPUERBAR_UEBER, "temperature", 3.0)
    assert _vortag(_entry(2.0, None)) == AEHNLICH
    assert _vortag(_entry(-3.1, None)) == KAELTER

    assert _vortag(_entry(None, 0.8)) == AEHNLICH
    monkeypatch.setitem(k.VORTAG_ALTWEG_SPUERBAR_UEBER, "precipitation", 0.5)
    assert _vortag(_entry(None, 0.8)) == NASSER
    assert _vortag(_entry(None, -0.8)) == TROCKENER


def test_ac4_briefing_regen_folgt_katalog(monkeypatch):
    import app.metric_catalog as k
    from output.metric_format import briefing_regen_angekuendigt

    assert briefing_regen_angekuendigt(0.6) is True
    monkeypatch.setattr(k, "BRIEFING_REGEN_ANGEKUENDIGT_AB_MM", 1.0)
    assert briefing_regen_angekuendigt(0.6) is False
    assert briefing_regen_angekuendigt(1.0) is True
    assert briefing_regen_angekuendigt(None) is False


def test_ac4_trend_folgt_katalog(monkeypatch):
    import app.metric_catalog as k

    assert _trend_note("NONE", 4, 30) is None
    monkeypatch.setitem(k.TREND_NOTIZ_UEBER, "precipitation", 3)
    monkeypatch.setitem(k.TREND_NOTIZ_UEBER, "wind", 20)
    assert _trend_note("NONE", 4, 30) == "Regen 4 mm · Böen bis 30 km/h"
    monkeypatch.setitem(k.TREND_NOTIZ_UEBER, "wind", 30)
    assert _trend_note("NONE", 4, 30) == "Regen 4 mm"
