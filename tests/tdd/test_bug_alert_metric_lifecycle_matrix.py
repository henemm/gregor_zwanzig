"""Vertrags-Matrix Reiter Wetter × gespeicherte Alarm-Stufe (Issue #961).

    Ein Alarm feuert genau dann, wenn die Metrik im Reiter Wetter AKTIV ist und
    ihre Stufe nicht 'off' ist (nie angefasst = 'standard').

Seit #3946 gilt das nur noch für die beiden Beginn-Alarme; alle anderen Größen
folgen der Ampel (Abwahl: `test_bug_alert_ignores_weather_tab_disable.py`).
Geprüft am echten Weg `DeviationAlertEngine.evaluate`.

Der Feld-Schutz (F001/F004) wirkt noch in der einen verbliebenen Ergänzung
fehlender Stufen, die der Test-Alarm der Orts-Vergleiche einschaltet
(`supplement_missing_levels`).
"""
from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.ampel import resolve_ampel
from app.models import MetricConfig, SegmentWeatherSummary, UnifiedWeatherDisplayConfig
from services.alert_preset import expand_per_metric_levels
from services.deviation_alert_engine import DeviationAlertEngine
from services.point_weather import AlertEvaluationConfig, PointWeatherData
from services.weather_change_detection import WeatherChangeDetectionService


def _dc(**aktiv: bool) -> UnifiedWeatherDisplayConfig:
    return UnifiedWeatherDisplayConfig(
        trip_id="tdd-bug-matrix",
        metrics=[MetricConfig(metric_id=m, enabled=an) for m, an in aktiv.items()])


@pytest.mark.parametrize("stufe", [None, "standard", "off"])
@pytest.mark.parametrize("aktiv", [True, False], ids=["an", "aus"])
@pytest.mark.parametrize("metrik,katalog_id,feld", [
    ("thunder_onset", "thunder", "thunder_onset_utc"),
    ("precipitation_heavy_onset", "precipitation", "precip_heavy_onset_utc"),
])
def test_beginn_alarm_genau_bei_aktiver_metrik_und_stufe_nicht_off(
    metrik, katalog_id, feld, aktiv, stufe,
):
    def punkt(stunde: int) -> PointWeatherData:
        return PointWeatherData(
            id="1", name="P", lat=46.0, lon=11.0, timeseries=None,
            aggregated=SegmentWeatherSummary(**{feld: datetime(2026, 7, 1, stunde)}),
            fetched_at=datetime.now(timezone.utc), provider="tdd-961")

    config = AlertEvaluationConfig(
        metric_alert_levels={} if stufe is None else {metrik: stufe},
        display_config=_dc(**{katalog_id: aktiv}), ampel=resolve_ampel({}))
    changes = DeviationAlertEngine().evaluate([punkt(15)], [punkt(14)], config, {}).changes
    assert [c.metric for c in changes] == ([feld] if aktiv and stufe != "off" else [])


def _schwellen(levels: dict, **aktiv: bool) -> dict[str, float]:
    """Scharfe Felder nach der Ergänzung fehlender Stufen (Test-Alarm Vergleich)."""
    regeln = expand_per_metric_levels(
        levels, display_config=_dc(**aktiv), supplement_missing_levels=True)
    return WeatherChangeDetectionService.from_alert_rules(regeln)._thresholds


def test_f001_inaktive_levelmetrik_blockiert_ergaenzung_nicht():
    """`gust` ist abgewählt, sein Eintrag wirkungslos: er belegt `gust_max_kmh`
    nicht, `wind_change` (aktiv, ohne Eintrag) wird mit beiden Feldern ergänzt."""
    schwellen = _schwellen({"wind_gust": "standard"}, wind=True, gust=False)
    assert schwellen == {"wind_max_kmh": 25.0, "gust_max_kmh": 25.0}


def test_f001_aktive_offmetrik_blockiert_ergaenzung_ac6():
    """`temperature_min='off'` bei aktiver Temperatur hält temp_min_c stumm; die
    ergänzte `temperature_change` darf es nicht wieder scharf stellen."""
    schwellen = _schwellen({"temperature_min": "off"}, temperature=True)
    assert "temp_min_c" not in schwellen and "temp_max_c" in schwellen


def test_f004_teilkollision_ergaenzt_nur_das_freie_feld():
    """`wind_gust='off'` belegt `gust_max_kmh`; von `wind_change` bleibt nur
    `wind_max_kmh` (feld-, nicht regelgenau)."""
    assert _schwellen({"wind_gust": "off"}, wind=True, gust=True) == {"wind_max_kmh": 25.0}


def test_f004_vollkollision_unterdrueckt_die_regel():
    """Beide Temperatur-Felder sind durch 'off' belegt: keine Regel."""
    assert _schwellen(
        {"temperature_min": "off", "temperature_max": "off"}, temperature=True) == {}


def test_ergaenzung_schreibt_die_gespeicherten_stufen_nicht():
    """Reine Auswertung: das Stufen-Dict (Nutzerdatei) bleibt unverändert."""
    levels = {"snow_line": "sensibel"}
    regeln = expand_per_metric_levels(
        levels, display_config=_dc(freezing_level=True), supplement_missing_levels=True)
    assert levels == {"snow_line": "sensibel"}
    assert [(str(r.metric), r.threshold) for r in regeln] == [("freezing_level", 200.0)]
