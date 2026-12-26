"""Issue #4040 (S6d3b, Teil von #4017/#3825): Null-Regeln in Trip-Adapter,
Orte-SMS und Token-Metriken in den Katalog.

SPEC: docs/specs/fast/schwelle-trip-orte-token-4040.md

Drei Renderer entschieden bisher selbst, ab wann ein Wert "zaehlt" (``> 0``,
``<= 0``, Rang-Vergleich "ab Gelb"). Die Regeln wandern als Daten in den
Katalog (``ANZEIGE_NUR_UEBER_NULL``, ``STUNDENWERT_NUR_UEBER_NULL`` +
``snowfall_limit``) und ihre eine Verarbeitung nach ``metric_format``
(``anzeige_zaehlt``, ``spitze_zaehlt``, ``stufe_ab_gelb``).

- AC-1/AC-2: Katalogmengen und Regelfunktionen (RED: fehlen noch; die neuen
  Symbole werden IN den Testfunktionen importiert, damit die Golden-Tests
  unabhaengig davon laufen).
- AC-3/AC-4: Vorher-Nachher (Golden). Die erwarteten Texte wurden EINMAL auf
  dem unveraenderten Stand (TDD-RED, vor dem Umbau) mit den echten Renderern
  erzeugt und wortwoertlich eingetragen; nie automatisch neu schreiben. Nach
  dem Umbau muss jeder Text Zeichen fuer Zeichen gleich sein.
- AC-5: Ratsche (die drei Dateien ohne Fund, ohne Ausnahme-Eintrag,
  Hoechststand 246) und Gegenprobe: eine Kennung aus der Katalogmenge
  entfernt -> ein aufgezeichneter Text weicht ab (die Regel wirkt also ueber
  den Katalog, nicht ueber eine lokale Kopie im Renderer).

Keine Mocks: echte DTOs, echte Renderer. Die Gegenprobe tauscht per
``monkeypatch`` nur die Katalogmenge (echte Daten) und liest den echten Text.
"""
from __future__ import annotations

import copy
from datetime import datetime, time, timezone

import pytest

from app.ampel import ampel_schaerfe, ampel_stufe
from app.metric_catalog import get_metric
from app.models import (
    ForecastDataPoint,
    ForecastMeta,
    NormalizedTimeseries,
    Provider,
    ThunderLevel,
)
from app.trip import TimeWindow, Waypoint
from app.user import LocationResult, SavedLocation
from output.adapters.trip_result import _summary_to_rows, _waypoint_to_detail
from output.renderers.comparison import _RENDERER_TO_CATALOG_METRIC_ID
from output.renderers.email.compare_html import _daily_summary, _metric_value
from output.renderers.orte_sms import _TAGESWERT_RID, orte_forecast, orte_token_formen
from output.tokens.dto import HourlyValue
from output.tokens.metrics import render_threshold_peak_value
from services.aggregation import AggregatedSummary, AggregatedValue, WaypointForecast
from tests.helpers.ampel_allgemein import AMPEL_ALLGEMEIN
from tests.helpers.katalog_verarbeitung_scan import (
    REPO_ROOT, lade_ausnahmen, scanne_python,
)

N = None

#: Bisherige 13 Kennungen aus #4039 (Trip-SMS-Stundenwerte).
_STUNDENWERT_4039 = frozenset({
    "precipitation", "wind", "gust", "rain_probability", "thunder",
    "humidity", "dewpoint", "cape", "uv_index",
    "cloud_total", "cloud_low", "cloud_mid", "cloud_high",
})
#: AC-1: 13 + Schneefallgrenze (Orte-SMS: Schneefallgrenze <= 0 = kein Wert).
_STUNDENWERT_4040 = _STUNDENWERT_4039 | {"snowfall_limit"}
#: AC-1: Zeile erscheint nur bei Wert ueber null (Trip-Adapter).
_ANZEIGE = frozenset({"precipitation", "fresh_snow"})

_DREI_DATEIEN = (
    "src/output/adapters/trip_result.py",
    "src/output/renderers/orte_sms.py",
    "src/output/tokens/metrics.py",
)
_HOECHSTSTAND_SOLL = 246  # 253 (main nach #4041) - 7; Obergrenze, spaetere Senkungen (#4042: 238) sind erlaubt


def _ist_katalog_kennung(metric_id: str) -> bool:
    try:
        get_metric(metric_id)
    except KeyError:
        return False
    return True


# --------------------------------------------------------------------------
# AC-1: Katalogmengen
# --------------------------------------------------------------------------

def test_ac1_anzeige_nur_ueber_null_genau_niederschlag_und_neuschnee():
    """
    GIVEN der Katalog ``app.metric_catalog``
    WHEN  ``ANZEIGE_NUR_UEBER_NULL`` gelesen wird
    THEN  ist sie eine frozenset mit genau precipitation und fresh_snow, beide
          echte Katalog-Kennungen.
    """
    from app.metric_catalog import ANZEIGE_NUR_UEBER_NULL

    assert isinstance(ANZEIGE_NUR_UEBER_NULL, frozenset)
    assert ANZEIGE_NUR_UEBER_NULL == _ANZEIGE
    fremd = sorted(m for m in ANZEIGE_NUR_UEBER_NULL if not _ist_katalog_kennung(m))
    assert not fremd, f"keine Katalog-Kennung: {fremd}"


def test_ac1_stundenwert_nur_ueber_null_mit_schneefallgrenze():
    """
    GIVEN der Katalog ``app.metric_catalog``
    WHEN  ``STUNDENWERT_NUR_UEBER_NULL`` gelesen wird
    THEN  enthaelt sie die bisherigen 13 Kennungen plus snowfall_limit (14),
          jede eine echte Katalog-Kennung.
    """
    from app.metric_catalog import STUNDENWERT_NUR_UEBER_NULL

    assert STUNDENWERT_NUR_UEBER_NULL == _STUNDENWERT_4040
    assert len(STUNDENWERT_NUR_UEBER_NULL) == 14
    fremd = sorted(m for m in STUNDENWERT_NUR_UEBER_NULL if not _ist_katalog_kennung(m))
    assert not fremd, f"keine Katalog-Kennung: {fremd}"


# --------------------------------------------------------------------------
# AC-2: Regelfunktionen in metric_format
# --------------------------------------------------------------------------

_NULL_FAELLE = [(0, False), (-1, False), (None, False), (0.1, True)]


@pytest.mark.parametrize("metric_id", sorted(_ANZEIGE))
@pytest.mark.parametrize("wert, erwartet", _NULL_FAELLE)
def test_ac2_anzeige_zaehlt_nur_ueber_null(metric_id, wert, erwartet):
    """
    GIVEN ``metric_format.anzeige_zaehlt`` und precipitation bzw. fresh_snow
    WHEN  sie mit 0, -1, None bzw. 0.1 aufgerufen wird
    THEN  liefert sie False, False, False bzw. True.
    """
    from output.metric_format import anzeige_zaehlt

    assert anzeige_zaehlt(metric_id, wert) is erwartet


@pytest.mark.parametrize("wert, erwartet", [(0, True), (-1, True), (None, False)])
def test_ac2_anzeige_zaehlt_ausserhalb_der_menge_jeder_wert(wert, erwartet):
    """
    GIVEN ``metric_format.anzeige_zaehlt`` und eine Kennung ausserhalb der Menge
          (Schneehoehe)
    WHEN  sie mit 0, -1 bzw. None aufgerufen wird
    THEN  liefert sie True, True bzw. False (nur ``None`` zaehlt nie).
    """
    from output.metric_format import anzeige_zaehlt

    assert _ist_katalog_kennung("snow_depth")
    assert anzeige_zaehlt("snow_depth", wert) is erwartet


@pytest.mark.parametrize("wert, erwartet", _NULL_FAELLE)
def test_ac2_spitze_zaehlt_nur_ueber_null(wert, erwartet):
    """
    GIVEN ``metric_format.spitze_zaehlt``
    WHEN  sie mit 0, -1, None bzw. 0.1 aufgerufen wird
    THEN  liefert sie False, False, False bzw. True.
    """
    from output.metric_format import spitze_zaehlt

    assert spitze_zaehlt(wert) is erwartet


@pytest.mark.parametrize("stufe, erwartet", [
    ("yellow", True), ("orange", True), ("red", True), ("green", False), (None, False),
])
def test_ac2_stufe_ab_gelb(stufe, erwartet):
    """
    GIVEN ``metric_format.stufe_ab_gelb``
    WHEN  sie mit yellow, orange, red, green bzw. None aufgerufen wird
    THEN  ist sie True fuer yellow/orange/red und False fuer green/None.
    """
    from output.metric_format import stufe_ab_gelb

    assert stufe_ab_gelb(stufe) is erwartet


def test_ac2_snowfall_limit_stundenwert_nur_ueber_null():
    """
    GIVEN ``metric_format.stundenwert_zaehlt`` und snowfall_limit
    WHEN  sie mit 0, -100, None bzw. 1800 aufgerufen wird
    THEN  liefert sie False, False, False bzw. True.
    """
    from output.metric_format import stundenwert_zaehlt

    assert [stundenwert_zaehlt("snowfall_limit", w) for w in (0, -100, None, 1800)] == [
        False, False, False, True]


# --------------------------------------------------------------------------
# AC-3: Trip-Adapter (Golden)
# --------------------------------------------------------------------------

_TS = datetime(2026, 1, 15, 9, 0, tzinfo=timezone.utc)

#: (Niederschlag mm, Neuschnee cm) je Fall: 0, None, positiv, negativ, gemischt.
_TRIP_FAELLE = {
    "null_null": (0.0, 0.0),
    "leer_leer": (None, None),
    "regen_leer": (0.4, None),
    "leer_schnee": (None, 3.0),
    "null_schnee": (0.0, 5.0),
    "regen_null": (2.6, 0.0),
    "regen_schnee": (1.2, 4.0),
    "negativ": (-0.5, -1.0),
    "winzig": (0.04, 0.4),
}


def _wegpunkt(precip, snow) -> WaypointForecast:
    wp = Waypoint(id="G1", name="Start", lat=47.0, lon=11.0, elevation_m=1700,
                  time_window=TimeWindow(start=time(8, 0), end=time(10, 0)))
    meta = ForecastMeta(provider=Provider.GEOSPHERE, model="AROME", run=_TS,
                        grid_res_km=2.5, interp="bilinear")
    dp = ForecastDataPoint(ts=_TS, t2m_c=-5.0, wind10m_kmh=15.0, gust_kmh=25.0,
                           wind_chill_c=-12.0, precip_1h_mm=precip, snow_new_acc_cm=snow)
    return WaypointForecast(waypoint=wp, timeseries=NormalizedTimeseries(meta=meta, data=[dp]))


def _tageswerte(precip, snow) -> AggregatedSummary:
    return AggregatedSummary(
        temp_min=AggregatedValue(-15.0, source_waypoint="Gipfel"),
        temp_max=AggregatedValue(-5.0, source_waypoint="Start"),
        wind=AggregatedValue(45.0, source_waypoint="Gipfel"),
        precipitation=AggregatedValue(precip),
        snow_new=AggregatedValue(snow),
        snow_depth=AggregatedValue(180.0, source_waypoint="Gipfel"),
    )


#: EINMAL auf dem unveraenderten Stand (vor #4040) aufgezeichnet.
_ERWARTET_WEGPUNKT: dict = {
    'leer_leer':
        ('-5.0°C (gefühlt -12.0°C)', 'Wind 15 km/h (Böen 25)', 'trocken'),
    'leer_schnee':
        ('-5.0°C (gefühlt -12.0°C)', 'Wind 15 km/h (Böen 25)', 'Niederschlag: 3cm Schnee'),
    'negativ':
        ('-5.0°C (gefühlt -12.0°C)', 'Wind 15 km/h (Böen 25)', 'trocken'),
    'null_null':
        ('-5.0°C (gefühlt -12.0°C)', 'Wind 15 km/h (Böen 25)', 'trocken'),
    'null_schnee':
        ('-5.0°C (gefühlt -12.0°C)', 'Wind 15 km/h (Böen 25)', 'Niederschlag: 5cm Schnee'),
    'regen_leer':
        ('-5.0°C (gefühlt -12.0°C)', 'Wind 15 km/h (Böen 25)', 'Niederschlag: 0.4mm'),
    'regen_null':
        ('-5.0°C (gefühlt -12.0°C)', 'Wind 15 km/h (Böen 25)', 'Niederschlag: 2.6mm'),
    'regen_schnee':
        ('-5.0°C (gefühlt -12.0°C)', 'Wind 15 km/h (Böen 25)', 'Niederschlag: 1.2mm, 4cm Schnee'),
    'winzig':
        ('-5.0°C (gefühlt -12.0°C)', 'Wind 15 km/h (Böen 25)', 'Niederschlag: 0.0mm, 0cm Schnee'),
}
_ERWARTET_TAGESWERTE: dict = {
    'leer_leer':
        [('Temperatur', '-15.0 bis -5.0°C (Gipfel)'), ('Wind', '45 km/h (Gipfel)'), ('Schneehöhe', '180 cm (Gipfel)')],
    'leer_schnee':
        [('Temperatur', '-15.0 bis -5.0°C (Gipfel)'), ('Wind', '45 km/h (Gipfel)'), ('Neuschnee', '3 cm'), ('Schneehöhe', '180 cm (Gipfel)')],
    'negativ':
        [('Temperatur', '-15.0 bis -5.0°C (Gipfel)'), ('Wind', '45 km/h (Gipfel)'), ('Schneehöhe', '180 cm (Gipfel)')],
    'null_null':
        [('Temperatur', '-15.0 bis -5.0°C (Gipfel)'), ('Wind', '45 km/h (Gipfel)'), ('Schneehöhe', '180 cm (Gipfel)')],
    'null_schnee':
        [('Temperatur', '-15.0 bis -5.0°C (Gipfel)'), ('Wind', '45 km/h (Gipfel)'), ('Neuschnee', '5 cm'), ('Schneehöhe', '180 cm (Gipfel)')],
    'regen_leer':
        [('Temperatur', '-15.0 bis -5.0°C (Gipfel)'), ('Wind', '45 km/h (Gipfel)'), ('Niederschlag', '0.4 mm'), ('Schneehöhe', '180 cm (Gipfel)')],
    'regen_null':
        [('Temperatur', '-15.0 bis -5.0°C (Gipfel)'), ('Wind', '45 km/h (Gipfel)'), ('Niederschlag', '2.6 mm'), ('Schneehöhe', '180 cm (Gipfel)')],
    'regen_schnee':
        [('Temperatur', '-15.0 bis -5.0°C (Gipfel)'), ('Wind', '45 km/h (Gipfel)'), ('Niederschlag', '1.2 mm'), ('Neuschnee', '4 cm'), ('Schneehöhe', '180 cm (Gipfel)')],
    'winzig':
        [('Temperatur', '-15.0 bis -5.0°C (Gipfel)'), ('Wind', '45 km/h (Gipfel)'), ('Niederschlag', '0.0 mm'), ('Neuschnee', '0 cm'), ('Schneehöhe', '180 cm (Gipfel)')],
}


@pytest.mark.parametrize("fall", sorted(_TRIP_FAELLE))
def test_ac3_wegpunkt_detail_zeichengleich(fall):
    """
    GIVEN ein Wegpunkt mit Niederschlag/Neuschnee 0, None, positiv bzw. negativ
    WHEN  der Trip-Adapter die Detailzeilen baut
    THEN  sind die Zeilen ("Niederschlag: ...", "trocken") Zeichen fuer Zeichen
          gleich dem vor dem Umbau aufgezeichneten Text.
    """
    detail = _waypoint_to_detail(_wegpunkt(*_TRIP_FAELLE[fall]))
    assert detail.lines == _ERWARTET_WEGPUNKT[fall]


@pytest.mark.parametrize("fall", sorted(_TRIP_FAELLE))
def test_ac3_tagesuebersicht_zeichengleich(fall):
    """
    GIVEN Tageswerte mit Niederschlag/Neuschnee 0, None, positiv bzw. negativ
    WHEN  der Trip-Adapter die Uebersichtszeilen baut
    THEN  sind die Zeilen ("Niederschlag", "Neuschnee") Zeichen fuer Zeichen
          gleich dem vor dem Umbau aufgezeichneten Text.
    """
    assert _summary_to_rows(_tageswerte(*_TRIP_FAELLE[fall])) == _ERWARTET_TAGESWERTE[fall]


# --------------------------------------------------------------------------
# AC-4a: Orte-SMS (Golden)
# --------------------------------------------------------------------------

#: Stunden 4..19 UTC (Ortszeit Europe/Vienna = UTC+2 im August). Je Probe:
#: leer (None), negativ, 0 und positiv; Schneefallgrenze 0, negativ und > 0;
#: Gewitter keins/leicht/mittel/hoch.
_ORTE_STUNDEN = {
    "precip_1h_mm": [N, -0.5, 0.0, 0.0, 0.4, 1.2, N, 0.0, 2.6, 0.8, -1.0, 0.0, 0.3, N, 0.0, 0.0],
    "pop_pct": [N, -10, 0, 0, 20, 45, N, 70, 0, -5, 30, 0, N, 10, 0, 0],
    "wind10m_kmh": [N, -3.0, 0.0, 12.0, 18.0, N, 0.0, 34.0, 22.0, -1.0, 0.0, 15.0, N, 9.0, 0.0, 4.0],
    "gust_kmh": [N, -2.0, 0.0, 0.0, 25.0, 31.0, N, 48.0, 0.0, -4.0, 30.0, 20.0, N, 0.0, 12.0, 0.0],
    "humidity_pct": [N, -5, 0, 0, 60, 72, N, 88, 0, -1, 65, 0, N, 50, 0, 40],
    "dewpoint_c": [N, -4.0, 0.0, 0.0, 3.5, 6.0, N, 9.5, 0.0, -2.0, 7.0, 0.0, N, 2.0, 0.0, -1.0],
    "cape_jkg": [N, -20.0, 0.0, 0.0, 150.0, 400.0, N, 900.0, 0.0, -50.0, 300.0, 0.0, N, 80.0, 0.0, 0.0],
    "uv_index": [N, -1.0, 0.0, 0.0, 1.5, 4.0, N, 7.2, 0.0, -0.5, 5.0, 0.0, N, 2.0, 0.0, 0.0],
    "cloud_total_pct": [N, 0, -5, 0, 30, 55, N, 95, 0, -1, 70, 0, N, 20, 0, 10],
    "cloud_low_pct": [N, -5, 0, 0, 10, 35, N, 80, 0, -1, 40, 0, N, 15, 0, 5],
    "cloud_mid_pct": [N, -5, 0, 0, 25, 45, N, 60, 0, -1, 50, 0, N, 5, 0, 0],
    "cloud_high_pct": [N, -5, 0, 0, 40, 65, N, 85, 0, -1, 20, 0, N, 30, 0, 15],
    "visibility_m": [N, -100, 0, 5000, 12000, N, 800, 20000, 0, -50, 9000, 15000, N, 3000, 0, 7000],
    "freezing_level_m": [N, 0, -200, 1500, 2200, N, 2800, 3100, 0, -300, 2600, 2400, N, 1900, 0, 1700],
    "wind_chill_c": [N, -5.0, 0.0, 2.0, 6.0, N, 9.0, 12.0, 0.0, -3.0, 8.0, 4.0, N, 1.0, 0.0, -2.0],
    "snowfall_limit_m": [N, 0, -100, 0, 1800, 1600, N, 0, 2100, -50, 1900, 0, N, 2300, 0, 0],
    "thunder_level": [N, ThunderLevel.NONE, N, ThunderLevel.NONE, ThunderLevel.LOW, ThunderLevel.MED, N,
                      ThunderLevel.HIGH, ThunderLevel.NONE, N, ThunderLevel.LOW, ThunderLevel.NONE, N,
                      ThunderLevel.NONE, ThunderLevel.NONE, ThunderLevel.NONE],
}


def _ohne_positiv(werte: list) -> list:
    """Zweiter Ort: dieselben Stunden, jeder positive Wert wird 0 (Gewitter:
    keins) -- dort darf keine Probe einen Stundenwert tragen."""
    out = []
    for w in werte:
        if isinstance(w, ThunderLevel):
            out.append(ThunderLevel.NONE)
        elif w is not None and w > 0:
            out.append(type(w)(0))
        else:
            out.append(w)
    return out


_ORTE = {
    "gemischt": _ORTE_STUNDEN,
    "ohne_positiv": {feld: _ohne_positiv(w) for feld, w in _ORTE_STUNDEN.items()},
}


def _ort(name: str) -> LocationResult:
    stunden = _ORTE[name]
    punkte = [
        ForecastDataPoint(
            ts=datetime(2026, 8, 10, h, 0, tzinfo=timezone.utc),
            t2m_c=10.0 + i * 0.5, wind_direction_deg=200,
            **{feld: werte[i] for feld, werte in stunden.items()},
        )
        for i, h in enumerate(range(4, 20))
    ]
    return LocationResult(
        location=SavedLocation(id=name, name=name, lat=47.0, lon=11.0, elevation_m=1500,
                               timezone="Europe/Vienna"),
        hourly_data=punkte,
    )


def _ampel_alles_gelb() -> dict:
    """Vorlage "allgemein", aber jeder Stundenwert der Stunden-Metriken ist gelb
    (obere Grenze Gelb -1000) -- so wird die Null-Regel im Token-Text sichtbar."""
    ampel = copy.deepcopy(AMPEL_ALLGEMEIN)
    for mid in sorted(_STUNDENWERT_4039 - {"thunder"}):
        ampel["metrics"][mid] = {
            "enabled": True,
            "lower": {"red": None, "orange": None, "yellow": None},
            "upper": {"yellow": -1000, "orange": None, "red": None},
            "alarm_ab": "never",
        }
    return ampel


_ORTE_AMPELN = {"allg": AMPEL_ALLGEMEIN, "gelb": _ampel_alles_gelb()}
#: Alle Groessen der Orte-SMS gewaehlt (Renderer-Kennungen der Orte-Mail).
_ALLE_RIDS = list(_RENDERER_TO_CATALOG_METRIC_ID)

#: Stundenreihen der Tagesprognose, die die Null-Regel der Orte-SMS fuellt.
_ORTE_REIHEN = (
    "rain_hourly", "pop_hourly", "wind_hourly", "gust_hourly", "humidity_hourly",
    "dewpoint_hourly", "cape_hourly", "uv_hourly", "cloud_total_hourly",
    "cloud_low_hourly", "cloud_mid_hourly", "cloud_high_hourly",
    "snowfall_limit_hourly", "thunder_hourly",
    "visibility_hourly", "freezing_level_hourly", "wind_chill_hourly",
)


def _orte_reihen(name: str) -> dict:
    loc = _ort(name)
    summary = _daily_summary(loc)
    werte = {sym: _metric_value(loc, rid, summary) for sym, rid in _TAGESWERT_RID.items()}
    heute = orte_forecast(loc, werte, summary).days[0]
    return {reihe: tuple((hv.hour, hv.value) for hv in getattr(heute, reihe))
            for reihe in _ORTE_REIHEN}


def _orte_sms(name: str, ampel: str) -> list[str]:
    return orte_token_formen(_ort(name), _ALLE_RIDS, None, nummer=1,
                             ampel=_ORTE_AMPELN[ampel])


#: EINMAL auf dem unveraenderten Stand (vor #4040) aufgezeichnet.
_ERWARTET_ORTE_REIHEN: dict = {
    ('gemischt', 'rain_hourly'):
        ((10, 0.4), (11, 1.2), (14, 2.6), (15, 0.8), (18, 0.3)),
    ('gemischt', 'pop_hourly'):
        ((10, 20.0), (11, 45.0), (13, 70.0), (16, 30.0), (19, 10.0)),
    ('gemischt', 'wind_hourly'):
        ((9, 12.0), (10, 18.0), (13, 34.0), (14, 22.0), (17, 15.0), (19, 9.0), (21, 4.0)),
    ('gemischt', 'gust_hourly'):
        ((10, 25.0), (11, 31.0), (13, 48.0), (16, 30.0), (17, 20.0), (20, 12.0)),
    ('gemischt', 'humidity_hourly'):
        ((10, 60.0), (11, 72.0), (13, 88.0), (16, 65.0), (19, 50.0), (21, 40.0)),
    ('gemischt', 'dewpoint_hourly'):
        ((10, 3.5), (11, 6.0), (13, 9.5), (16, 7.0), (19, 2.0)),
    ('gemischt', 'cape_hourly'):
        ((10, 150.0), (11, 400.0), (13, 900.0), (16, 300.0), (19, 80.0)),
    ('gemischt', 'uv_hourly'):
        ((10, 1.5), (11, 4.0), (13, 7.2), (16, 5.0), (19, 2.0)),
    ('gemischt', 'cloud_total_hourly'):
        ((10, 30.0), (11, 55.0), (13, 95.0), (16, 70.0), (19, 20.0), (21, 10.0)),
    ('gemischt', 'cloud_low_hourly'):
        ((10, 10.0), (11, 35.0), (13, 80.0), (16, 40.0), (19, 15.0), (21, 5.0)),
    ('gemischt', 'cloud_mid_hourly'):
        ((10, 25.0), (11, 45.0), (13, 60.0), (16, 50.0), (19, 5.0)),
    ('gemischt', 'cloud_high_hourly'):
        ((10, 40.0), (11, 65.0), (13, 85.0), (16, 20.0), (19, 30.0), (21, 15.0)),
    ('gemischt', 'snowfall_limit_hourly'):
        ((10, 1800.0), (11, 1600.0), (14, 2100.0), (16, 1900.0), (19, 2300.0)),
    ('gemischt', 'thunder_hourly'):
        ((10, 1.0), (11, 2.0), (13, 3.0), (16, 1.0)),
    ('gemischt', 'visibility_hourly'):
        ((7, -100.0), (8, 0.0), (9, 5000.0), (10, 12000.0), (12, 800.0), (13, 20000.0), (14, 0.0), (15, -50.0), (16, 9000.0), (17, 15000.0), (19, 3000.0), (20, 0.0), (21, 7000.0)),
    ('gemischt', 'freezing_level_hourly'):
        ((7, 0.0), (8, -200.0), (9, 1500.0), (10, 2200.0), (12, 2800.0), (13, 3100.0), (14, 0.0), (15, -300.0), (16, 2600.0), (17, 2400.0), (19, 1900.0), (20, 0.0), (21, 1700.0)),
    ('gemischt', 'wind_chill_hourly'):
        ((7, -5.0), (8, 0.0), (9, 2.0), (10, 6.0), (12, 9.0), (13, 12.0), (14, 0.0), (15, -3.0), (16, 8.0), (17, 4.0), (19, 1.0), (20, 0.0), (21, -2.0)),
    ('ohne_positiv', 'rain_hourly'):
        (),
    ('ohne_positiv', 'pop_hourly'):
        (),
    ('ohne_positiv', 'wind_hourly'):
        (),
    ('ohne_positiv', 'gust_hourly'):
        (),
    ('ohne_positiv', 'humidity_hourly'):
        (),
    ('ohne_positiv', 'dewpoint_hourly'):
        (),
    ('ohne_positiv', 'cape_hourly'):
        (),
    ('ohne_positiv', 'uv_hourly'):
        (),
    ('ohne_positiv', 'cloud_total_hourly'):
        (),
    ('ohne_positiv', 'cloud_low_hourly'):
        (),
    ('ohne_positiv', 'cloud_mid_hourly'):
        (),
    ('ohne_positiv', 'cloud_high_hourly'):
        (),
    ('ohne_positiv', 'snowfall_limit_hourly'):
        (),
    ('ohne_positiv', 'thunder_hourly'):
        (),
    ('ohne_positiv', 'visibility_hourly'):
        ((7, -100.0), (8, 0.0), (9, 0.0), (10, 0.0), (12, 0.0), (13, 0.0), (14, 0.0), (15, -50.0), (16, 0.0), (17, 0.0), (19, 0.0), (20, 0.0), (21, 0.0)),
    ('ohne_positiv', 'freezing_level_hourly'):
        ((7, 0.0), (8, -200.0), (9, 0.0), (10, 0.0), (12, 0.0), (13, 0.0), (14, 0.0), (15, -300.0), (16, 0.0), (17, 0.0), (19, 0.0), (20, 0.0), (21, 0.0)),
    ('ohne_positiv', 'wind_chill_hourly'):
        ((7, -5.0), (8, 0.0), (9, 0.0), (10, 0.0), (12, 0.0), (13, 0.0), (14, 0.0), (15, -3.0), (16, 0.0), (17, 0.0), (19, 0.0), (20, 0.0), (21, -2.0)),
}
_ERWARTET_ORTE_SMS: dict = {
    ('gemischt', 'allg'):
        ('O1 SU? W34@13 CT95@13 D?/? R1.2@11(2.6@14) TH:L@10(H@13) VS-0.1@7 UV4@11(7@13) PR45%@11(70%@13) G31@11(48@13) CP900@13 FZ-300@15 WD:S FD?/? CL80@13 CM60@13 CH85@13 HU- DP- HP? PT:- SL1600', 23),
    ('gemischt', 'gelb'):
        ('O1 SU? W12@9(34@13) CT30@10(95@13) D?/? R0.4@10(2.6@14) TH:L@10(H@13) VS-0.1@7 UV2@10(7@13) PR20%@10(70%@13) G25@10(48@13) CP900@13 FZ-300@15 WD:S FD?/? CL10@10(80@13) CM60@13 CH85@13 HU- DP4@10(10@13) HP? PT:- SL1600', 23),
    ('ohne_positiv', 'allg'):
        ('O1 SU? W- CT- D?/? R- TH:- VS-0.1@7 UV- PR- G- CP- FZ-300@15 WD:S FD?/? CL- CM- CH- HU- DP- HP? PT:-', 22),
    ('ohne_positiv', 'gelb'):
        ('O1 SU? W- CT- D?/? R- TH:- VS-0.1@7 UV- PR- G- CP- FZ-300@15 WD:S FD?/? CL- CM- CH- HU- DP- HP? PT:-', 22),
}


@pytest.mark.parametrize("ort", sorted(_ORTE))
@pytest.mark.parametrize("reihe", _ORTE_REIHEN)
def test_ac4_orte_stundenreihen_zeichengleich(ort, reihe):
    """
    GIVEN ein Ort mit Stundenwerten 0, negativ, None und positiv je Probe,
          Schneefallgrenze 0/negativ/>0 und Gewitterstufen
    WHEN  die Orte-SMS daraus die Tagesprognose baut
    THEN  ist jede Stundenreihe gleich der vor dem Umbau aufgezeichneten.
    """
    assert _orte_reihen(ort)[reihe] == _ERWARTET_ORTE_REIHEN[(ort, reihe)]


@pytest.mark.parametrize("ort, ampel", sorted({(o, a) for o in _ORTE for a in _ORTE_AMPELN}))
def test_ac4_orte_sms_zeichengleich(ort, ampel):
    """
    GIVEN ein Ort wie oben, alle Groessen gewaehlt, Ampel "allgemein" bzw.
          "alles gelb"
    WHEN  die Orte-SMS ihre Formen des Ortsteils erzeugt
    THEN  ist die volle Form (alle Token) Zeichen fuer Zeichen gleich der vor
          dem Umbau aufgezeichneten, mit gleicher Anzahl Kuerzungsformen, und
          jede Kuerzungsform ist ein Anfang der vollen Form (die Null-Regel
          wirkt nur auf Token-Werte, die Kuerzung nimmt Token vom Ende).
    """
    formen = _orte_sms(ort, ampel)
    voll, anzahl = _ERWARTET_ORTE_SMS[(ort, ampel)]
    assert formen[0] == voll
    assert len(formen) == anzahl
    assert all(voll.startswith(f) for f in formen)


# --------------------------------------------------------------------------
# AC-4b: Token-Texte render_threshold_peak_value (Golden)
# --------------------------------------------------------------------------

def _hv(*paare) -> tuple[HourlyValue, ...]:
    return tuple(HourlyValue(h, float(v)) for h, v in paare)


_STUFEN_RANG_TEST = {"green": 0, "yellow": 1, "orange": 2, "red": 3}


def _stufe_wind(v):
    """Feste Stufentabelle (obere Grenzen): <=0 keine Stufe, <10 gruen,
    <20 gelb, <30 orange, sonst rot."""
    if v <= 0:
        return None
    return "green" if v < 10 else "yellow" if v < 20 else "orange" if v < 30 else "red"


def _stufe_wassersport(v):
    """Feste Stufentabelle (untere Grenzen, Windstille schlecht): <3 rot,
    <6 orange, <8 gelb, sonst gruen -- ein Wert 0 ist rot."""
    return "red" if v < 3 else "orange" if v < 6 else "yellow" if v < 8 else "green"


def _schaerfe_oben(v):
    return (_STUFEN_RANG_TEST.get(_stufe_wind(v), 0), v)


def _schaerfe_unten(v):
    return (_STUFEN_RANG_TEST.get(_stufe_wassersport(v), 0), -v)


_STUFEN_FN = {
    "tabelle_oben": (_stufe_wind, _schaerfe_oben),
    "tabelle_unten": (_stufe_wassersport, _schaerfe_unten),
    "allg_wind": (lambda v: ampel_stufe(AMPEL_ALLGEMEIN, "wind", v),
                  lambda v: ampel_schaerfe(AMPEL_ALLGEMEIN, "wind", v)),
    "allg_regen": (lambda v: ampel_stufe(AMPEL_ALLGEMEIN, "precipitation", v),
                   lambda v: ampel_schaerfe(AMPEL_ALLGEMEIN, "precipitation", v)),
}

#: Fall -> (Symbol, Stunden, Schwelle, is_level, level_labels, Stufen-Fn).
_TOKEN_FAELLE = {
    "leer": ("R", (), None, False, None, None),
    "regen_alle_null_oder_negativ": ("R", _hv((8, 0.0), (9, -0.5)), None, False, None, None),
    "regen_gemischt": ("R", _hv((8, 0.0), (9, 0.4), (10, 1.2), (11, 0.0)), None, False, None, None),
    "regen_winzig": ("R", _hv((7, 0.1)), None, False, None, None),
    "regen_schwelle": ("R", _hv((6, 0.0), (7, 0.2), (8, 0.6), (9, 2.4)), 0.5, False, None, None),
    "wind_nur_negativ": ("W", _hv((5, -3.0)), None, False, None, None),
    "wind_null_schwelle_null": ("W", _hv((8, 0.0), (9, 0.0)), 0.0, False, None, None),
    "wind_schwelle": ("W", _hv((8, 0.0), (9, 15.0), (10, 25.0), (11, 40.0)), 20.0, False, None, None),
    "wind_schwelle_nicht_erreicht": ("W", _hv((8, 0.0), (9, 15.0), (10, 25.0)), 50.0, False, None, None),
    "wind_spitze_gleich_erster": ("W", _hv((8, 12.0), (9, 30.0), (10, 30.0)), 30.0, False, None, None),
    "pr_schwelle": ("PR", _hv((6, 0.0), (7, 45.0), (8, 70.0)), 30.0, False, None, None),
    "gewitter_stufen": ("TH", _hv((10, 0.0), (11, 1.0), (12, 3.0)), 1.0, True, None, None),
    "gewitter_alle_null": ("TH", _hv((10, 0.0), (11, 0.0)), 1.0, True, None, None),
    "gewitter_labels": ("TH", _hv((10, 0.0), (11, 1.0), (12, 2.0)), 1.0, True,
                        {1: "MED", 2: "HIGH"}, None),
    "ampel_oben_gemischt": ("W", _hv((6, 0.0), (7, 5.0), (8, 15.0), (9, 25.0), (10, 35.0),
                                     (11, 12.0)), None, False, None, "tabelle_oben"),
    "ampel_oben_nur_gruen": ("W", _hv((6, 0.0), (7, 5.0), (8, 9.0)), None, False, None,
                             "tabelle_oben"),
    "ampel_oben_nur_gelb": ("W", _hv((6, 12.0), (7, 14.0)), None, False, None, "tabelle_oben"),
    "ampel_oben_erst_orange": ("W", _hv((6, 5.0), (7, 22.0), (8, 15.0)), None, False, None,
                               "tabelle_oben"),
    "ampel_unten_null_rot": ("W", _hv((9, 7.0), (10, 4.0), (11, 0.0), (12, 10.0)), None, False,
                             None, "tabelle_unten"),
    "ampel_unten_nur_gruen": ("W", _hv((9, 9.0), (10, 12.0)), None, False, None, "tabelle_unten"),
    "ampel_allg_wind": ("W", _hv((8, 10.0), (9, 45.0), (10, 70.0), (11, 30.0), (12, 0.0)), None,
                        False, None, "allg_wind"),
    "ampel_allg_regen": ("R", _hv((8, 0.0), (9, 0.3), (10, 4.0), (11, 12.0), (12, 0.0)), None,
                         False, None, "allg_regen"),
}

#: EINMAL auf dem unveraenderten Stand (vor #4040) aufgezeichnet.
_ERWARTET_TOKEN: dict = {
    'ampel_allg_regen':
        '4.0@10(12.0@11)',
    'ampel_allg_wind':
        '45@9(70@10)',
    'ampel_oben_erst_orange':
        '22@7',
    'ampel_oben_gemischt':
        '15@8(35@10)',
    'ampel_oben_nur_gelb':
        '12@6(14@7)',
    'ampel_oben_nur_gruen':
        '-',
    'ampel_unten_null_rot':
        '7@9(0@11)',
    'ampel_unten_nur_gruen':
        '-',
    'gewitter_alle_null':
        '-',
    'gewitter_labels':
        'MED@11(HIGH@12)',
    'gewitter_stufen':
        'L@11(H@12)',
    'leer':
        '-',
    'pr_schwelle':
        '45%@7(70%@8)',
    'regen_alle_null_oder_negativ':
        '-',
    'regen_gemischt':
        '1.2@10',
    'regen_schwelle':
        '0.6@8(2.4@9)',
    'regen_winzig':
        '0.1@7',
    'wind_null_schwelle_null':
        '-',
    'wind_nur_negativ':
        '-',
    'wind_schwelle':
        '25@10(40@11)',
    'wind_schwelle_nicht_erreicht':
        '-',
    'wind_spitze_gleich_erster':
        '30@9',
}


def _token(fall: str) -> str:
    symbol, samples, schwelle, is_level, labels, fn = _TOKEN_FAELLE[fall]
    stufe, schaerfe = _STUFEN_FN[fn] if fn else (None, None)
    return render_threshold_peak_value(symbol, samples, schwelle, is_level=is_level,
                                       level_labels=labels, ampel_stufe=stufe,
                                       ampel_schaerfe=schaerfe)


@pytest.mark.parametrize("fall", sorted(_TOKEN_FAELLE))
def test_ac4_token_text_zeichengleich(fall):
    """
    GIVEN Stundenproben mit Spitzenwert <= 0 bzw. > 0, mit und ohne Schwelle,
          als Stufe (Gewitter) und mit Ampelstufen gruen/gelb/orange/rot/keine
    WHEN  ``render_threshold_peak_value`` den Token-Wert erzeugt
    THEN  ist der Text Zeichen fuer Zeichen gleich dem vor dem Umbau
          aufgezeichneten.
    """
    assert _token(fall) == _ERWARTET_TOKEN[fall]


# --------------------------------------------------------------------------
# AC-5: Ratsche und Gegenprobe
# --------------------------------------------------------------------------

def test_ac5_drei_dateien_ohne_fund_im_katalog_scan():
    """
    GIVEN der Katalog-Scan (Ratsche "ein Katalog, eine Verarbeitung")
    WHEN  er trip_result.py, orte_sms.py und tokens/metrics.py liest
    THEN  meldet er dort keinen Fund (keine Art).
    """
    funde = scanne_python([REPO_ROOT / d for d in _DREI_DATEIEN], REPO_ROOT)
    assert not funde, "\n".join(str(f) for f in funde)


def test_ac5_ausnahmeliste_ohne_die_drei_dateien_hoechststand_hoechstens_246():
    """
    GIVEN die Ausnahmeliste und die Konstante der Ratsche
    WHEN  sie gelesen werden
    THEN  hat die Liste keinen Eintrag der drei Dateien und beide Hoechststaende
          sind hoechstens 246 (253 - 7; spaetere Senkungen erlaubt, Ratsche).
    """
    from tests.unit.test_ein_katalog_eine_verarbeitung_ratsche import HOECHSTSTAND

    ausnahmen = lade_ausnahmen()
    rest = sorted(d for d in _DREI_DATEIEN if d in ausnahmen["eintraege"])
    assert not rest, f"noch in der Ausnahmeliste: {rest}"
    assert ausnahmen["hoechststand"] <= _HOECHSTSTAND_SOLL
    assert HOECHSTSTAND <= _HOECHSTSTAND_SOLL
    assert ausnahmen["hoechststand"] == HOECHSTSTAND


def _menge_tauschen(monkeypatch, name: str, menge: frozenset) -> None:
    """Katalogmenge austauschen -- im Katalog (Pflicht, raising) und, falls
    ``metric_format`` sie beim Import bindet, auch dort."""
    import app.metric_catalog as katalog
    import output.metric_format as verarbeitung

    monkeypatch.setattr(katalog, name, menge)
    monkeypatch.setattr(verarbeitung, name, menge, raising=False)


@pytest.mark.parametrize("kennung", sorted(_ANZEIGE))
def test_ac5_gegenprobe_anzeige_menge_wirkt_im_trip_adapter(monkeypatch, kennung):
    """
    GIVEN ``ANZEIGE_NUR_UEBER_NULL`` ohne precipitation bzw. fresh_snow
    WHEN  der Trip-Adapter Wegpunkt-Detail und Tagesuebersicht mit Wert 0 baut
    THEN  weicht ein aufgezeichneter Text ab (die Regel wirkt ueber den Katalog).
    """
    _menge_tauschen(monkeypatch, "ANZEIGE_NUR_UEBER_NULL", _ANZEIGE - {kennung})
    detail = _waypoint_to_detail(_wegpunkt(*_TRIP_FAELLE["null_null"])).lines
    zeilen = _summary_to_rows(_tageswerte(*_TRIP_FAELLE["null_null"]))
    assert (detail != _ERWARTET_WEGPUNKT["null_null"]
            and zeilen != _ERWARTET_TAGESWERTE["null_null"])


@pytest.mark.parametrize("kennung, reihe", [
    ("precipitation", "rain_hourly"), ("snowfall_limit", "snowfall_limit_hourly"),
    ("thunder", "thunder_hourly"), ("cloud_high", "cloud_high_hourly"),
])
def test_ac5_gegenprobe_stundenwert_menge_wirkt_in_orte_sms(monkeypatch, kennung, reihe):
    """
    GIVEN ``STUNDENWERT_NUR_UEBER_NULL`` ohne eine Kennung
    WHEN  die Orte-SMS die Tagesprognose des gemischten Ortes baut
    THEN  weicht die aufgezeichnete Stundenreihe dieser Kennung ab.
    """
    _menge_tauschen(monkeypatch, "STUNDENWERT_NUR_UEBER_NULL", _STUNDENWERT_4040 - {kennung})
    assert _orte_reihen("gemischt")[reihe] != _ERWARTET_ORTE_REIHEN[("gemischt", reihe)]
