"""Issue #4039 (S6d3a, Teil von #4017/#3825): Null-Regel der Trip-SMS-Stundenwerte.

SPEC: docs/specs/fast/schwelle-sms-trip-4039.md

Die Trip-SMS (``output/renderers/sms_trip.py``) entschied bisher selbst, welcher
Stundenwert fuer die Stunden-Token (Beginn@h, Spitze@h) zaehlt (``> 0``).
Die Regel wandert in den Katalog (``STUNDENWERT_NUR_UEBER_NULL``) und ihre
eine Verarbeitung nach ``metric_format.stundenwert_zaehlt``.

- AC-1/AC-2: Katalogmenge und Regelfunktion (RED: beide fehlen noch; die
  neuen Symbole werden IN den Testfunktionen importiert, damit die
  Golden-Tests unabhaengig davon laufen).
- AC-3: Vorher-Nachher-Vergleich. Die erwarteten Texte unten wurden EINMAL auf
  dem unveraenderten Stand (vor dem Umbau, TDD-RED) mit dem echten Renderer
  erzeugt und wortwoertlich eingetragen; sie werden nie automatisch neu
  geschrieben. Nach dem Umbau muss die SMS Zeichen fuer Zeichen gleich sein.

Warum zwei Ampeln: die SMS zeigt einen Stundenwert erst ab Ampelstufe Gelb.
Unter der Vorlage "allgemein" ist ein Wert 0 nie gelb, die Null-Regel waere
dort unsichtbar. Die Ampel ``_AMPEL_ALLES_GELB`` (obere Grenze Gelb -1000 fuer
die Stunden-Metriken) macht jeden Stundenwert sichtbar; dort aendert eine
Verfaelschung der Null-Regel (``> 0`` -> ``>= 0`` oder ganz ohne Filter) den Text
fuer Niederschlag, Wind, Boeen, Regenwahrscheinlichkeit, Taupunkt, UV,
Bewoelkung gesamt/tief (Stunden-Schleife) und alle 4 Stellen des Rueckfalls.
``max_length=2000``: nichts wird gekuerzt, jedes Token wird verglichen.

Keine Mocks: echte DTOs aus ``app.models``, echter Renderer, Specs wie im
Versandpfad (``trip_report.py``) mit allen Metriken aktiviert.
"""
from __future__ import annotations

import copy
from datetime import datetime, timezone
from zoneinfo import ZoneInfo

import pytest

from app.metric_catalog import (
    SMS_MULTI_SYMBOLS_BY_METRIC,
    SMS_NULLFORM_METRIC_IDS,
    SMS_SYMBOL_BY_METRIC,
    get_metric,
)
from app.models import (
    ForecastDataPoint,
    ForecastMeta,
    GPXPoint,
    NormalizedTimeseries,
    Provider,
    SegmentWeatherData,
    SegmentWeatherSummary,
    ThunderLevel,
    TripSegment,
)
from output.renderers.sms_trip import SMSTripFormatter, build_extended_metric_specs
from output.tokens.dto import MetricSpec
from tests.helpers.ampel_allgemein import AMPEL_ALLGEMEIN

#: Erwartete Menge laut Spec (AC-1): Stundenwert zaehlt nur ueber null.
_NUR_UEBER_NULL = frozenset({
    "precipitation", "wind", "gust", "rain_probability", "thunder",
    "humidity", "dewpoint", "cape", "uv_index",
    "cloud_total", "cloud_low", "cloud_mid", "cloud_high",
})
#: Klasse (b): negative Werte gueltig, kein Null-Filter (AC-2).
_OHNE_NULL_FILTER = ("visibility", "freezing_level", "wind_chill")

# Echte Katalog-Kennung = im Katalog definiert, auch wenn nicht waehlbar
# (``cape`` ist ``selectable=False``, fehlt also in get_all_metrics()).
def _ist_katalog_kennung(metric_id: str) -> bool:
    try:
        get_metric(metric_id)
    except KeyError:
        return False
    return True


_KATALOG_IDS = frozenset(
    mid for mid in _NUR_UEBER_NULL | set(_OHNE_NULL_FILTER) if _ist_katalog_kennung(mid)
)


# --------------------------------------------------------------------------
# AC-1: Katalogmenge
# --------------------------------------------------------------------------

def test_ac1_katalogmenge_genau_14_echte_kennungen():
    """
    GIVEN der Katalog ``app.metric_catalog``
    WHEN  ``STUNDENWERT_NUR_UEBER_NULL`` gelesen wird
    THEN  ist sie eine frozenset mit genau den 13 Kennungen der Spec plus
          ``snowfall_limit`` (#4040: Schneefallgrenze <= 0 = kein Wert in der
          Orte-SMS; die Trip-SMS fragt sie nicht), und jede ist eine echte
          Katalog-Kennung (geprueft gegen get_metric()).
    """
    from app.metric_catalog import STUNDENWERT_NUR_UEBER_NULL

    erwartet = _NUR_UEBER_NULL | {"snowfall_limit"}
    assert isinstance(STUNDENWERT_NUR_UEBER_NULL, frozenset)
    assert STUNDENWERT_NUR_UEBER_NULL == erwartet
    assert len(STUNDENWERT_NUR_UEBER_NULL) == 14
    fremd = sorted(m for m in STUNDENWERT_NUR_UEBER_NULL if not _ist_katalog_kennung(m))
    assert not fremd, f"keine Katalog-Kennung: {fremd}"


# --------------------------------------------------------------------------
# AC-2: Regelfunktion
# --------------------------------------------------------------------------

@pytest.mark.parametrize("metric_id", sorted(_NUR_UEBER_NULL))
@pytest.mark.parametrize("wert, erwartet", [(0, False), (-1, False), (None, False), (0.1, True)])
def test_ac2_stundenwert_zaehlt_nur_ueber_null(metric_id, wert, erwartet):
    """
    GIVEN ``metric_format.stundenwert_zaehlt`` und eine Kennung der Menge
    WHEN  sie mit 0, -1, None bzw. 0.1 aufgerufen wird
    THEN  liefert sie False, False, False bzw. True.
    """
    from output.metric_format import stundenwert_zaehlt

    assert stundenwert_zaehlt(metric_id, wert) is erwartet


@pytest.mark.parametrize("metric_id", _OHNE_NULL_FILTER)
@pytest.mark.parametrize("wert, erwartet", [(0, True), (-5, True), (None, False)])
def test_ac2_stundenwert_zaehlt_ohne_null_filter(metric_id, wert, erwartet):
    """
    GIVEN ``metric_format.stundenwert_zaehlt`` und eine Kennung ausserhalb der
          Menge (Klasse (b): Sichtweite, Nullgradgrenze, gefuehlte Temperatur)
    WHEN  sie mit 0, -5 bzw. None aufgerufen wird
    THEN  liefert sie True, True bzw. False (negative Werte sind gueltig).
    """
    from output.metric_format import stundenwert_zaehlt

    assert metric_id in _KATALOG_IDS, f"{metric_id} ist keine Katalog-Kennung"
    assert stundenwert_zaehlt(metric_id, wert) is erwartet


# --------------------------------------------------------------------------
# AC-3: Vorher-Nachher (Golden)
# --------------------------------------------------------------------------

_TZ = ZoneInfo("UTC")
N = None

#: Stunden 4..19 (Ortszeit = UTC). Je Stunden-Metrik: leer (None), negativ, 0
#: und positiv; Beginn (erste gezaehlte Stunde) und Spitze in verschiedenen
#: Stunden; die frueheste belegte Stunde ist nie positiv.
_STUNDEN = {
    "precip_1h_mm": [N, -0.5, 0.0, 0.0, 0.4, 1.2, N, 0.0, 2.6, 0.8, -1.0, 0.0, 0.3, N, 0.0, 0.0],
    "wind10m_kmh": [N, -3.0, 0.0, 12.0, 18.0, N, 0.0, 34.0, 22.0, -1.0, 0.0, 15.0, N, 9.0, 0.0, 4.0],
    "gust_kmh": [N, -2.0, 0.0, 0.0, 25.0, 31.0, N, 48.0, 0.0, -4.0, 30.0, 20.0, N, 0.0, 12.0, 0.0],
    "pop_pct": [N, -10, 0, 0, 20, 45, N, 70, 0, -5, 30, 0, N, 10, 0, 0],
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
    "thunder_level": [N, ThunderLevel.NONE, N, ThunderLevel.NONE, ThunderLevel.LOW, ThunderLevel.MED, N,
        ThunderLevel.HIGH, ThunderLevel.NONE, N, ThunderLevel.LOW, ThunderLevel.NONE, N,
        ThunderLevel.NONE, ThunderLevel.NONE, ThunderLevel.NONE],
}


def _meta() -> ForecastMeta:
    return ForecastMeta(
        provider=Provider.OPENMETEO, model="test",
        run=datetime(2026, 8, 10, 0, 0, tzinfo=timezone.utc),
        grid_res_km=1.0, interp="point_grid",
    )


def _punkte() -> list[ForecastDataPoint]:
    return [
        ForecastDataPoint(
            ts=datetime(2026, 8, 10, h, 0, tzinfo=timezone.utc),
            t2m_c=10.0 + i * 0.5,
            **{feld: werte[i] for feld, werte in _STUNDEN.items()},
        )
        for i, h in enumerate(range(4, 20))
    ]


def _etappe(sid: int, start_h: int, end_h: int, punkte: list,
            agg: SegmentWeatherSummary) -> SegmentWeatherData:
    seg = TripSegment(
        segment_id=sid,
        start_point=GPXPoint(lat=47.0, lon=11.0, elevation_m=1500),
        end_point=GPXPoint(lat=47.1, lon=11.1, elevation_m=1800),
        start_time=datetime(2026, 8, 10, start_h, 0, tzinfo=timezone.utc),
        end_time=datetime(2026, 8, 10, end_h, 0, tzinfo=timezone.utc),
        duration_hours=float(end_h - start_h), distance_km=10.0,
        ascent_m=500, descent_m=200,
    )
    return SegmentWeatherData(
        segment=seg, timeseries=NormalizedTimeseries(meta=_meta(), data=punkte),
        aggregated=agg, fetched_at=datetime(2026, 8, 10, 3, 0, tzinfo=timezone.utc),
        provider="openmeteo",
    )


def _mit_stundenreihe() -> list[SegmentWeatherData]:
    return [_etappe(1, 4, 19, _punkte(),
                    SegmentWeatherSummary(temp_min_c=10.0, temp_max_c=18.0))]


def _ohne_stundenreihe() -> list[SegmentWeatherData]:
    """Fail-soft-Rueckfall (keine Zeitreihe): Aggregate negativ, 0, positiv
    und leer, je Etappe am Etappen-Start (6, 9, 12, 15 Uhr)."""
    return [
        _etappe(1, 6, 9, [], SegmentWeatherSummary(
            temp_min_c=8.0, temp_max_c=12.0,
            precip_sum_mm=-1.0, wind_max_kmh=-2.0, gust_max_kmh=-3.0, pop_max_pct=-5)),
        _etappe(2, 9, 12, [], SegmentWeatherSummary(
            temp_min_c=9.0, temp_max_c=14.0,
            precip_sum_mm=0.0, wind_max_kmh=0.0, gust_max_kmh=0.0, pop_max_pct=0)),
        _etappe(3, 12, 15, [], SegmentWeatherSummary(
            temp_min_c=11.0, temp_max_c=16.0,
            precip_sum_mm=3.4, wind_max_kmh=27.0, gust_max_kmh=41.0, pop_max_pct=60)),
        _etappe(4, 15, 18, [], SegmentWeatherSummary(
            temp_min_c=10.0, temp_max_c=15.0,
            precip_sum_mm=None, wind_max_kmh=None, gust_max_kmh=None, pop_max_pct=None)),
    ]


def _ampel_alles_gelb() -> dict:
    """Vorlage "allgemein", aber jeder Stundenwert der Stunden-Metriken ist gelb
    (obere Grenze Gelb -1000) -- so wird die Null-Regel im Text sichtbar."""
    ampel = copy.deepcopy(AMPEL_ALLGEMEIN)
    for mid in sorted(_NUR_UEBER_NULL - {"thunder"}):
        ampel["metrics"][mid] = {
            "enabled": True,
            "lower": {"red": None, "orange": None, "yellow": None},
            "upper": {"yellow": -1000, "orange": None, "red": None},
            "alarm_ab": "never",
        }
    return ampel


_AMPELN = {"allg": AMPEL_ALLGEMEIN, "gelb": _ampel_alles_gelb()}
_SZENARIEN = {"hourly": _mit_stundenreihe, "fallback": _ohne_stundenreihe}


def _alle_metriken_aktiv() -> list[MetricSpec]:
    """Specs wie im Versandpfad (trip_report.py), alle Metriken aktiviert."""
    alle = set(SMS_SYMBOL_BY_METRIC) | set(SMS_MULTI_SYMBOLS_BY_METRIC)
    specs = [MetricSpec(symbol=sym, enabled=True) for mid, sym in SMS_SYMBOL_BY_METRIC.items()
             if mid not in SMS_NULLFORM_METRIC_IDS and mid != "thunder"]
    specs += build_extended_metric_specs(alle)
    specs += [MetricSpec(symbol=s, enabled=True)
              for syms in SMS_MULTI_SYMBOLS_BY_METRIC.values() for s in syms]
    return specs


#: EINMAL auf dem unveraenderten Stand (vor #4039) aufgezeichnet. Nie neu
#: generieren: eine Abweichung ist eine sichtbare Aenderung der Trip-SMS.
_ERWARTET = {
    ("allg", "hourly", "morning"):
        "E1 D10/18 FD-5@5/12 TF-5@5 R1.2@9(2.6@12) PR45%@9(70%@11) W34@11 G31@9(48@11) TH:L@8(H@11) TH+:- HU- DP- WD:- CP900@11 PT:- CT95@11 CL80@11 CM60@11 CH85@11 VS-0.1@5 SU- UV4@9(7@11) HP- FZ-300@13",
    ("allg", "hourly", "evening"):
        "E1 N10 D10/18 FN-5 FD-5@5/12 TF-5@5 R1.2@9(2.6@12) PR45%@9(70%@11) W34@11 G31@9(48@11) TH:L@8(H@11) TH+:- HU- DP- WD:- CP900@11 PT:- CT95@11 CL80@11 CM60@11 CH85@11 VS-0.1@5 SU- UV4@9(7@11) HP- FZ-300@13",
    ("allg", "fallback", "morning"):
        "E1 D8/16 FD-/- TF- R3.4@12 PR60%@12 W- G41@12 TH:- TH+:- HU- DP- WD:- CP- PT:- CT- CL- CM- CH- VS- SU- UV- HP- FZ-",
    ("allg", "fallback", "evening"):
        "E1 N8 D8/16 FN- FD-/- TF- R3.4@12 PR60%@12 W- G41@12 TH:- TH+:- HU- DP- WD:- CP- PT:- CT- CL- CM- CH- VS- SU- UV- HP- FZ-",
    ("gelb", "hourly", "morning"):
        "E1 D10/18 FD-5@5/12 TF-5@5 R0.4@8(2.6@12) PR20%@8(70%@11) W12@7(34@11) G25@8(48@11) TH:L@8(H@11) TH+:- HU- DP4@8(10@11) WD:- CP900@11 PT:- CT30@8(95@11) CL10@8(80@11) CM60@11 CH85@11 VS-0.1@5 SU- UV2@8(7@11) HP- FZ-300@13",
    ("gelb", "hourly", "evening"):
        "E1 N10 D10/18 FN-5 FD-5@5/12 TF-5@5 R0.4@8(2.6@12) PR20%@8(70%@11) W12@7(34@11) G25@8(48@11) TH:L@8(H@11) TH+:- HU- DP4@8(10@11) WD:- CP900@11 PT:- CT30@8(95@11) CL10@8(80@11) CM60@11 CH85@11 VS-0.1@5 SU- UV2@8(7@11) HP- FZ-300@13",
    ("gelb", "fallback", "morning"):
        "E1 D8/16 FD-/- TF- R3.4@12 PR60%@12 W27@12 G41@12 TH:- TH+:- HU- DP- WD:- CP- PT:- CT- CL- CM- CH- VS- SU- UV- HP- FZ-",
    ("gelb", "fallback", "evening"):
        "E1 N8 D8/16 FN- FD-/- TF- R3.4@12 PR60%@12 W27@12 G41@12 TH:- TH+:- HU- DP- WD:- CP- PT:- CT- CL- CM- CH- VS- SU- UV- HP- FZ-",
}


@pytest.mark.parametrize("ampel, szenario, report_type", sorted(_ERWARTET))
def test_ac3_trip_sms_zeichengleich_vorher_nachher(ampel, szenario, report_type):
    """
    GIVEN feste Trip-Eingaben: eine Etappe mit Stundenreihe (je Metrik Stunden
          leer, negativ, 0 und positiv; Beginn und Spitze in verschiedenen
          Stunden) bzw. Etappen ohne Stundenreihe (Rueckfall mit Aggregat
          negativ, 0, positiv, leer), alle Metriken aktiviert
    WHEN  die Trip-SMS (morning und evening) mit dem echten Renderer erzeugt wird
    THEN  ist der Text Zeichen fuer Zeichen gleich dem vor dem Umbau
          aufgezeichneten Text.
    """
    sms = SMSTripFormatter().format_sms(
        _SZENARIEN[szenario](), max_length=2000, stage_name="Etappe 1",
        report_type=report_type, tz=_TZ, disabled_specs=_alle_metriken_aktiv(),
        ampel=_AMPELN[ampel],
    )
    assert sms == _ERWARTET[(ampel, szenario, report_type)]


# --------------------------------------------------------------------------
# AC-4 (Wirkung im Renderer): die gesammelten Stundenreihen selbst
# --------------------------------------------------------------------------
# Adversary-Befund F001: Gewitter, Luftfeuchte, CAPE und Bewoelkung mittel/hoch
# erscheinen im SMS-Text nie als Beginn@h/Spitze@h, eine falsche Kennung an
# diesen Stellen bliebe im Golden unsichtbar. Darum wird hier die Stundenreihe
# geprueft, die der Renderer an die Token-Schicht uebergibt (``DailyForecast``
# aus ``_segments_to_normalized_forecast``): sie enthaelt genau die Stunden mit
# Wert ueber null -- erwartet unabhaengig aus den Eingaben berechnet.

#: Eingabefeld -> Stundenreihe im DailyForecast (alle 13 Stellen der Schleife).
_FELD_ZU_REIHE = {
    "precip_1h_mm": "rain_hourly",
    "wind10m_kmh": "wind_hourly",
    "gust_kmh": "gust_hourly",
    "pop_pct": "pop_hourly",
    "thunder_level": "thunder_hourly",
    "humidity_pct": "humidity_hourly",
    "dewpoint_c": "dewpoint_hourly",
    "cape_jkg": "cape_hourly",
    "uv_index": "uv_hourly",
    "cloud_total_pct": "cloud_total_hourly",
    "cloud_low_pct": "cloud_low_hourly",
    "cloud_mid_pct": "cloud_mid_hourly",
    "cloud_high_pct": "cloud_high_hourly",
}

_GEWITTER_WERT = {ThunderLevel.NONE: 0, ThunderLevel.LOW: 1, ThunderLevel.MED: 2,
                  ThunderLevel.HIGH: 3}


def _erwartete_reihe(feld: str) -> tuple:
    from output.tokens.dto import HourlyValue

    reihe = []
    for i, h in enumerate(range(4, 20)):
        roh = _STUNDEN[feld][i]
        wert = _GEWITTER_WERT.get(roh, 0) if feld == "thunder_level" else roh
        if wert is not None and wert > 0:
            reihe.append(HourlyValue(h, float(wert)))
    return tuple(reihe)


@pytest.mark.parametrize("feld", sorted(_FELD_ZU_REIHE))
def test_ac4_stundenreihe_nur_werte_ueber_null(feld):
    """
    GIVEN eine Etappe mit Stundenreihe, je Metrik Stunden leer, negativ, 0 und
          positiv
    WHEN  der Renderer daraus die Tagesprognose baut
    THEN  traegt die Stundenreihe der Metrik genau die Stunden mit Wert ueber
          null (leer, negativ und 0 fehlen), mit dem Eingabewert.
    """
    from output.renderers.sms_trip import _segments_to_normalized_forecast

    fc = _segments_to_normalized_forecast(_mit_stundenreihe(), tz=_TZ, night_weather=None)
    erhalten = tuple(sorted(getattr(fc.days[0], _FELD_ZU_REIHE[feld])))
    erwartet = _erwartete_reihe(feld)
    assert erwartet, f"Testaufbau: {feld} braucht positive Stunden"
    assert erhalten == erwartet, f"{feld}: erwartet={erwartet}, erhalten={erhalten}"


@pytest.mark.parametrize("reihe, wert", [
    ("rain_hourly", 3.4), ("wind_hourly", 27.0), ("gust_hourly", 41.0), ("pop_hourly", 60.0),
])
def test_ac4_rueckfall_nur_aggregat_ueber_null(reihe, wert):
    """
    GIVEN vier Etappen ohne Stundenreihe mit Aggregat negativ, 0, positiv, leer
    WHEN  der Renderer daraus die Tagesprognose baut (Fail-soft-Rueckfall)
    THEN  traegt die Stundenreihe nur das positive Aggregat am Etappen-Start
          (12 Uhr).
    """
    from output.renderers.sms_trip import _segments_to_normalized_forecast
    from output.tokens.dto import HourlyValue

    fc = _segments_to_normalized_forecast(_ohne_stundenreihe(), tz=_TZ, night_weather=None)
    assert tuple(getattr(fc.days[0], reihe)) == (HourlyValue(12, wert),)
