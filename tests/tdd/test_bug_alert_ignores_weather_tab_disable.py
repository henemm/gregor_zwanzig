"""Bug (Produktions-Vorfall Trip 74de939c, 2026-07-01, Issue #961): ein Alarm
kam für eine Metrik, die der Nutzer im Reiter Wetter abgewählt hatte, weil
`metric_alert_levels` noch einen Eintrag dafür trug.

Vertrag: eine abgewählte Metrik alarmiert nie, auch nicht mit gespeicherter
Stufe. Seit #2793/#3944 entscheidet dafür die Ampel („Alarm ab"); die frühere
Prüfung der Schwellen des alten Regelwerks ist mit #3946 entfallen. Geprüft
wird am echten Weg `DeviationAlertEngine.evaluate`, kein Mock.
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.ampel import resolve_ampel
from app.models import MetricConfig, SegmentWeatherSummary, ThunderLevel, UnifiedWeatherDisplayConfig
from services.deviation_alert_engine import DeviationAlertEngine
from services.point_weather import AlertEvaluationConfig, PointWeatherData

# (Katalog-IDs, Schlüssel der Alarm-Stufe, Feld, Wert grün, Wert Alarmfarbe)
FAELLE = [
    (["gust"], "wind_gust", "gust_max_kmh", 20.0, 70.0),
    (["snowfall_limit", "freezing_level"], "snow_line", "freezing_level_m", 3000.0, 900.0),
    (["precipitation"], "precipitation_sum", "precip_sum_mm", 0.0, 80.0),
    (["thunder"], "thunder_level", "thunder_level_max", ThunderLevel.NONE, ThunderLevel.HIGH),
    (["temperature"], "temperature_min", "temp_min_c", 10.0, -20.0),
    (["temperature"], "temperature_max", "temp_max_c", 10.0, 40.0),
    (["wind"], "wind_change", "wind_max_kmh", 5.0, 100.0),
    (["fresh_snow"], "fresh_snow", "snow_new_sum_cm", 0.0, 40.0),
    (["visibility"], "visibility", "visibility_min_m", 10000.0, 100.0),
]


def _gemeldet(metrics: list[MetricConfig], levels: dict, alt: dict, neu: dict) -> set[str]:
    def punkt(werte: dict) -> PointWeatherData:
        return PointWeatherData(
            id="1", name="P", lat=46.0, lon=11.0, timeseries=None,
            aggregated=SegmentWeatherSummary(**werte),
            fetched_at=datetime.now(timezone.utc), provider="tdd-961", bezug_m=1000.0)

    dc = UnifiedWeatherDisplayConfig(trip_id="tdd-961", metrics=metrics, metric_alert_levels=levels)
    config = AlertEvaluationConfig(
        metric_alert_levels=levels, display_config=dc, ampel=resolve_ampel({}))
    return {c.metric for c in DeviationAlertEngine().evaluate([punkt(alt)], [punkt(neu)], config, {}).changes}


@pytest.mark.parametrize("aktiv", [True, False], ids=["an", "aus"])
@pytest.mark.parametrize("mit_stufe", [True, False], ids=["stufe", "ohne-stufe"])
@pytest.mark.parametrize("ids,stufe,feld,gruen,alarm", FAELLE, ids=[f[1] for f in FAELLE])
def test_abgewaehlte_metrik_alarmiert_nie(ids, stufe, feld, gruen, alarm, mit_stufe, aktiv):
    """GIVEN Metrik im Reiter Wetter an bzw. aus, mit oder ohne gespeicherte
    Stufe / WHEN der Wert auf Alarmfarbe springt / THEN Alarm genau, wenn an."""
    metrics = [MetricConfig(metric_id=i, enabled=aktiv) for i in ids]
    levels = {stufe: "standard"} if mit_stufe else {}
    assert (feld in _gemeldet(metrics, levels, {feld: gruen}, {feld: alarm})) is aktiv


def test_reproduces_lottis_abschiedfahrradtour_incident():
    """Reale Konfiguration von Trip 74de939c: Böen an, Nullgrad-/Schneefallgrenze
    aus, `snow_line` aber noch gespeichert. Es alarmieren nur die Böen."""
    metrics = [
        MetricConfig(metric_id="gust", enabled=True),
        MetricConfig(metric_id="snowfall_limit", enabled=False),
        MetricConfig(metric_id="freezing_level", enabled=False),
    ]
    assert _gemeldet(
        metrics, {"wind_gust": "standard", "snow_line": "standard"},
        {"gust_max_kmh": 20.0, "freezing_level_m": 3000.0},
        {"gust_max_kmh": 70.0, "freezing_level_m": 900.0},
    ) == {"gust_max_kmh"}
