"""Issue #4046 (S6d3h, Teil von #4017/#3825): Formelgrenzen und Vergleiche
ohne Messwert.

SPEC: docs/specs/fast/schwelle-formelgrenzen-4046.md

- AC-1: Windchill an jeder Grenze (10 °C / 4.8 km/h) — Tabelle vom Stand VOR
  dem Umbau gegen die echte ``_calculate_wind_chill``.
- AC-2: Geosphere-Datenpunkt (Windstille, kleiner Wind, Niederschlags-
  Differenz null/positiv/negativ) — Tabelle vom Stand VOR dem Umbau gegen die
  echte ``_parse_nwp_response``.
- AC-3: Wanderzeit mit Geschwindigkeit 0 / negativ / positiv.
- AC-4: Stundenbereich -1/0/23/24 im Vergleich, ``_env_int`` mit 0/-1/5.
- AC-5: Ratsche (0 SCHWELLE in den vier Dateien) und Katalog-Wirksamkeit;
  die Ratsche selbst prueft tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py.

Keine Mocks.
"""
from __future__ import annotations

import pytest

from app.models import EtappenConfig
from core.segment_builder import compute_hiking_time
from providers.geosphere import GeoSphereProvider, _calculate_wind_chill
from services.parallel_fetch import _env_int

VIER_DATEIEN = (
    "src/providers/geosphere.py",
    "src/services/parallel_fetch.py",
    "src/core/segment_builder.py",
    "api/routers/compare.py",
)


# --- AC-1: Windchill an den Grenzen ------------------------------------------

@pytest.mark.parametrize("temp,wind,erwartet", [
    (9.9, 20, 7.2), (10, 20, 7.4), (10.1, 20, 10.1),
    (10.0, 4.8, 9.8), (10, 4.79, 10),
    (5, 4.7, 5), (5, 4.8, 4.2), (5, 4.9, 4.1),
    (-5, 30, -13.0), (15, 3, 15),
])
def test_ac1_windchill_an_den_grenzen_wie_vorher(temp, wind, erwartet):
    ergebnis = _calculate_wind_chill(temp, wind)
    assert ergebnis == erwartet
    assert type(ergebnis) is type(erwartet)


@pytest.mark.parametrize("temp,wind,gueltig", [
    (10, 4.8, True), (10.1, 4.8, False), (10, 4.79, False), (-20, 50, True),
])
def test_ac1_windchill_gueltig(temp, wind, gueltig):
    from output.metric_format import windchill_gueltig

    assert windchill_gueltig(temp, wind) is gueltig


# --- AC-2: Geosphere-Datenpunkt ----------------------------------------------

def _antwort(t2m, u10m, v10m, rr_acc):
    return {
        "timestamps": [f"2025-12-27T{12 + i:02d}:00+00:00" for i in range(len(t2m))],
        "features": [{"properties": {"parameters": {
            "t2m": {"data": t2m}, "u10m": {"data": u10m},
            "v10m": {"data": v10m}, "rr_acc": {"data": rr_acc},
        }}}],
    }


def test_ac2_geosphere_datenpunkt_wie_vorher():
    # Windstille / kleiner Wind / Niederschlag positiv / negative Differenz /
    # Differenz null — Werte vom Stand vor dem Umbau.
    erwartet = [
        (0.0, None, 0, 0),
        (1.8, -5, 0, 0),
        (3.6, -5, 1.3, 1.3),
        (13.0, -10.1, 0, 0),
        (5.4, 3.9, 0, 0),
    ]
    provider = GeoSphereProvider()
    try:
        ts = provider._parse_nwp_response(_antwort(
            [-5, -5, -5, -5, 5], [0, 0.5, 1.0, 2, 1.5], [0, 0, 0, 3, 0],
            [0, 0, 1.26, 0.8, 0.8],
        ))
    finally:
        provider.close()
    ist = [(d.wind10m_kmh, d.wind_chill_c, d.precip_1h_mm, d.precip_rate_mmph)
           for d in ts.data]
    assert ist == erwartet
    for ist_zeile, soll_zeile in zip(ist, erwartet):
        assert [type(x) for x in ist_zeile] == [type(x) for x in soll_zeile]


@pytest.mark.parametrize("wert,positiv", [(0, False), (-0.1, False), (0.1, True), (5, True)])
def test_ac2_ist_positiv(wert, positiv):
    from output.metric_format import ist_positiv

    assert ist_positiv(wert) is positiv


# --- AC-3: Wanderzeit --------------------------------------------------------

@pytest.mark.parametrize("flach,auf,ab,aufstieg,abstieg,erwartet", [
    (4, 300, 500, 600, 800, 6.1), (4, 300, 500, 0, 0, 2.5), (4, 300, 500, -100, -50, 2.5),
    (0, 300, 500, 600, 800, 3.6), (0, 300, 500, 0, 0, 0.0),
    (-4, 300, 500, 600, 800, 3.6), (-4, 300, 500, -100, -50, 0.0),
    (4, 0, 500, 600, 800, 4.1), (4, 300, 0, 600, 800, 4.5),
    (4, -300, -500, 600, 800, 2.5), (0, 0, 0, 600, 800, 0.0),
])
def test_ac3_wanderzeit_wie_vorher(flach, auf, ab, aufstieg, abstieg, erwartet):
    konfig = EtappenConfig(speed_flat_kmh=flach, speed_ascent_mh=auf, speed_descent_mh=ab)
    assert compute_hiking_time(10.0, aufstieg, abstieg, konfig) == pytest.approx(erwartet)


# --- AC-4: Stundenbereich und Umgebungswerte ---------------------------------

@pytest.mark.parametrize("stunde,gueltig", [(-1, False), (0, True), (23, True), (24, False)])
@pytest.mark.parametrize("feld", ["start", "ende"])
def test_ac4_stundenbereich_im_vergleich(stunde, gueltig, feld):
    from api.fehler import ApiFehler
    from api.routers.compare import _pruefe_eingaben

    start, ende = (stunde, 16) if feld == "start" else (9, stunde)
    if gueltig:
        assert _pruefe_eingaben("u4046", 24, start, ende, None) is None
    else:
        with pytest.raises(ApiFehler) as fehler:
            _pruefe_eingaben("u4046", 24, start, ende, None)
        assert fehler.value.status_code == 422


@pytest.mark.parametrize("roh,erwartet", [("0", 7), ("-1", 7), ("5", 5), ("x", 7), ("", 7)])
def test_ac4_env_int_nur_positive_werte(monkeypatch, roh, erwartet):
    monkeypatch.setenv("GZ_TEST_4046_ENV_INT", roh)
    assert _env_int("GZ_TEST_4046_ENV_INT", 7) == erwartet


# --- AC-5: Ratsche und Katalog-Wirksamkeit -----------------------------------

def test_ac5_keine_schwelle_in_den_vier_dateien():
    from tests.helpers.katalog_verarbeitung_scan import REPO_ROOT, SCHWELLE, scanne_python

    funde = [f for f in scanne_python([REPO_ROOT / d for d in VIER_DATEIEN])
             if f.art == SCHWELLE]
    assert funde == [], "\n".join(str(f) for f in funde)


def test_ac5_windchill_grenzen_im_katalog():
    import app.metric_catalog as k

    assert k.WINDCHILL_GUELTIG_BIS_TEMP_C == 10
    assert k.WINDCHILL_GUELTIG_AB_WIND_KMH == 4.8


def test_ac5_windchill_temperaturgrenze_folgt_katalog(monkeypatch):
    import app.metric_catalog as k

    assert _calculate_wind_chill(8, 20) != 8
    monkeypatch.setattr(k, "WINDCHILL_GUELTIG_BIS_TEMP_C", 5)
    assert _calculate_wind_chill(8, 20) == 8


def test_ac5_windchill_windgrenze_folgt_katalog(monkeypatch):
    import app.metric_catalog as k

    assert _calculate_wind_chill(0, 6) != 0
    monkeypatch.setattr(k, "WINDCHILL_GUELTIG_AB_WIND_KMH", 10)
    assert _calculate_wind_chill(0, 6) == 0
