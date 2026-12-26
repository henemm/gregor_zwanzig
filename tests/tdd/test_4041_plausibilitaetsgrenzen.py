"""Issue #4041 (S6d3c, Teil von #4017/#3825): Plausibilitaetsgrenzen im Katalog.

SPEC: docs/specs/fast/schwelle-plausibilitaet-4041.md

Die Bereiche der 16 geprueften Summenfelder standen als Zahlen in
``services/weather_metrics.py``. Sie wandern nach
``metric_catalog.PLAUSIBEL_BEREICH``, ihre eine Pruefung nach
``metric_format.bereich_verletzt``.

- AC-1/AC-2: Bestand. ``FELDER`` ist von Hand vom Stand vor dem Umbau
  abgeschrieben (nicht aus dem Katalog abgeleitet) und war dort gruen.
- AC-3 und die Funktionsfaelle: vor dem Umbau rot, die neuen Symbole werden IN
  den Testfunktionen importiert, damit der Bestandsteil unabhaengig laeuft.
- AC-4 prueft tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py.

Keine Mocks: echter Dienst, echter ``DebugBuffer``, echte DTOs.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.debug import DebugBuffer
from app.models import (
    ForecastDataPoint,
    ForecastMeta,
    NormalizedTimeseries,
    Provider,
    SegmentWeatherSummary,
)
from services.weather_metrics import WeatherMetricsService

#: Summenfeld -> (Kennung, unten, oben, Einheit im Warntext, kleinster Schritt)
FELDER = {
    "temp_min_c": ("temperature", -50, 50, "°C", 0.1),
    "temp_max_c": ("temperature", -50, 50, "°C", 0.1),
    "wind_max_kmh": ("wind", 0, 300, " km/h", 0.1),
    "gust_max_kmh": ("gust", 0, 300, " km/h", 0.1),
    "precip_sum_mm": ("precipitation", 0, 500, " mm", 0.1),
    "cloud_avg_pct": ("cloud_total", 0, 100, "%", 1),
    "humidity_avg_pct": ("humidity", 0, 100, "%", 1),
    "visibility_min_m": ("visibility", 0, 100000, " m", 1),
    "dewpoint_avg_c": ("dewpoint", -50, 40, "°C", 0.1),
    "pressure_avg_hpa": ("pressure", 800, 1100, " hPa", 0.1),
    "wind_chill_min_c": ("wind_chill", -60, 30, "°C", 0.1),
    "snow_depth_cm": ("snow_depth", 0, 1000, " cm", 0.1),
    "freezing_level_m": ("freezing_level", 0, 6000, " m", 1),
    "pop_max_pct": ("rain_probability", 0, 100, "%", 1),
    "cape_max_jkg": ("cape", 0, 5000, " J/kg", 0.1),
    "uv_index_max": ("uv_index", 0, 15, "", 0.1),
}

#: Kennung -> Bereich, wie in der Spec festgelegt.
BEREICHE = {kennung: (unten, oben) for kennung, unten, oben, _, _ in FELDER.values()}


def _warnungen(**werte) -> list[str]:
    """Alle Zeilen, die beide Pruefungen fuer diese Summe schreiben."""
    puffer = DebugBuffer()
    dienst = WeatherMetricsService(debug=puffer)
    summe = SegmentWeatherSummary(**werte)
    dienst._validate_plausibility(summe)
    dienst._validate_extended_plausibility(summe)
    return puffer.lines


def _text(feld: str, wert) -> str:
    _, unten, oben, einheit, _ = FELDER[feld]
    return f"WARNING: {feld}={wert}{einheit} out of plausible range ({unten}..{oben})"


# ------------------------------------------------------------------ AC-1

@pytest.mark.parametrize("feld", FELDER)
def test_knapp_ausserhalb_warnt_mit_bestandswortlaut(feld):
    _, unten, oben, _, schritt = FELDER[feld]
    for wert in (unten - schritt, oben + schritt):
        assert _warnungen(**{feld: wert}) == [_text(feld, wert)]


@pytest.mark.parametrize("feld", FELDER)
def test_nan_gilt_als_verletzt(feld):
    wert = float("nan")
    assert _warnungen(**{feld: wert}) == [_text(feld, wert)]


def test_wortlaut_und_reihenfolge_aus_der_stundenreihe():
    """Derselbe Weg wie im Betrieb: Stundenreihe -> Basis- und Zusatzwerte."""
    start = dict(
        t2m_c=-60.5, wind10m_kmh=301.0, gust_kmh=302.0, precip_1h_mm=501.0,
        cloud_total_pct=101, humidity_pct=102, visibility_m=100001,
        dewpoint_c=41.0, pressure_msl_hpa=799.0, wind_chill_c=-61.0,
        snow_depth_cm=1001.0, freezing_level_m=6001, pop_pct=103,
        cape_jkg=5001.0, uv_index=16.0,
    )
    reihe = NormalizedTimeseries(
        meta=ForecastMeta(
            provider=Provider.GEOSPHERE, model="test",
            run=datetime(2026, 7, 1, tzinfo=timezone.utc),
            grid_res_km=1.0, interp="test",
        ),
        data=[
            ForecastDataPoint(ts=datetime(2026, 7, 1, 10, tzinfo=timezone.utc), **start),
            ForecastDataPoint(ts=datetime(2026, 7, 1, 11, tzinfo=timezone.utc), t2m_c=60.5),
        ],
    )
    puffer = DebugBuffer()
    dienst = WeatherMetricsService(debug=puffer)
    basis = dienst.compute_basis_metrics(reihe, tz=timezone.utc)
    dienst.compute_extended_metrics(reihe, basis)

    assert [z for z in puffer.lines if z.startswith("WARNING")] == [
        "WARNING: temp_min_c=-60.5°C out of plausible range (-50..50)",
        "WARNING: temp_max_c=60.5°C out of plausible range (-50..50)",
        "WARNING: wind_max_kmh=301.0 km/h out of plausible range (0..300)",
        "WARNING: gust_max_kmh=302.0 km/h out of plausible range (0..300)",
        "WARNING: precip_sum_mm=501.0 mm out of plausible range (0..500)",
        "WARNING: cloud_avg_pct=101% out of plausible range (0..100)",
        "WARNING: humidity_avg_pct=102% out of plausible range (0..100)",
        "WARNING: visibility_min_m=100001 m out of plausible range (0..100000)",
        "WARNING: dewpoint_avg_c=41.0°C out of plausible range (-50..40)",
        "WARNING: pressure_avg_hpa=799.0 hPa out of plausible range (800..1100)",
        "WARNING: wind_chill_min_c=-61.0°C out of plausible range (-60..30)",
        "WARNING: snow_depth_cm=1001.0 cm out of plausible range (0..1000)",
        "WARNING: freezing_level_m=6001 m out of plausible range (0..6000)",
        "WARNING: pop_max_pct=103% out of plausible range (0..100)",
        "WARNING: cape_max_jkg=5001.0 J/kg out of plausible range (0..5000)",
        "WARNING: uv_index_max=16.0 out of plausible range (0..15)",
    ]


# ------------------------------------------------------------------ AC-2

@pytest.mark.parametrize("feld", FELDER)
def test_auf_der_grenze_warnt_nicht(feld):
    _, unten, oben, _, _ = FELDER[feld]
    for wert in (unten, oben):
        assert _warnungen(**{feld: wert}) == []


def test_fehlende_werte_warnen_nicht():
    assert _warnungen() == []


# ------------------------------------------------------------------ AC-3

def test_katalog_enthaelt_genau_die_15_bereiche():
    from app.metric_catalog import PLAUSIBEL_BEREICH, get_metric

    assert PLAUSIBEL_BEREICH == BEREICHE
    assert len(PLAUSIBEL_BEREICH) == 15
    for kennung, grenzen in PLAUSIBEL_BEREICH.items():
        assert get_metric(kennung).id == kennung
        # Ganze Zahlen: "0.0..300.0" waere ein anderer Warntext.
        assert all(type(grenze) is int for grenze in grenzen)


@pytest.mark.parametrize("feld", FELDER)
def test_geaenderte_kataloggrenze_wirkt_im_dienst(feld, monkeypatch):
    from app.metric_catalog import PLAUSIBEL_BEREICH

    kennung, unten, oben, einheit, _ = FELDER[feld]
    assert _warnungen(**{feld: oben}) == []

    monkeypatch.setitem(PLAUSIBEL_BEREICH, kennung, (unten + 1, oben - 1))
    bereich = f"{unten + 1}..{oben - 1}"
    for wert in (unten, oben):
        assert _warnungen(**{feld: wert}) == [
            f"WARNING: {feld}={wert}{einheit} out of plausible range ({bereich})"]

    monkeypatch.setitem(PLAUSIBEL_BEREICH, kennung, (unten - 1, oben + 1))
    for wert in (unten - 1, oben + 1):
        assert _warnungen(**{feld: wert}) == []


# ------------------------------------------------------- bereich_verletzt

@pytest.mark.parametrize("kennung", BEREICHE)
def test_bereich_verletzt_je_kennung(kennung):
    from output.metric_format import bereich_verletzt

    unten, oben = BEREICHE[kennung]
    text = f"{unten}..{oben}"
    assert bereich_verletzt(kennung, None) is None
    assert bereich_verletzt(kennung, unten) is None
    assert bereich_verletzt(kennung, oben) is None
    assert bereich_verletzt(kennung, unten - 0.1) == text
    assert bereich_verletzt(kennung, oben + 0.1) == text
    assert bereich_verletzt(kennung, float("nan")) == text


@pytest.mark.parametrize("wert", [None, 1.0])
def test_bereich_verletzt_unbekannte_kennung(wert):
    from output.metric_format import bereich_verletzt

    with pytest.raises(KeyError):
        bereich_verletzt("gibt_es_nicht", wert)
