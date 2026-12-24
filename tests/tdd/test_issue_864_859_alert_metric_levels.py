"""TDD RED — Issue #864/#859: Per-Metrik-Alert-Levels + Auto-Save AlertsTab.

Diese Tests beweisen die Python-Backend-Acceptance-Criteria der Spec
`docs/specs/modules/feat_864_859_alert_presets.md` aus Nutzersicht — KEINE Mocks.

Heute schlagen sie fehl (RED), weil:
- `src/services/alert_preset.py::expand_per_metric_levels` existiert noch nicht
  (ImportError oder AttributeError).
- `src/services/trip_alert.py` liest `metric_alert_levels` noch nicht aus
  `display_config` (Prioritätskette nicht implementiert).

Geprüfte ACs (Python-Backend):
- AC-11: `trip_alert.py` liest `metric_alert_levels` (pro-Metrik) vor `alert_preset`
  (global, legacy).
- AC-11b: `expand_per_metric_levels()` generiert für jede Nicht-'off'-Metrik eine
  AlertRule mit dem korrekten Schwellwert.
- AC-11c: `visibility` bekommt `AlertRuleKind.THRESHOLD_CROSSING`, alle anderen DELTA.
- AC-9b (Backend): Trips mit altem `alert_preset` (kein `metric_alert_levels`) laufen
  weiterhin durch den alten Expansion-Pfad (Backward-Compat).

SPEC: docs/specs/modules/feat_864_859_alert_presets.md
"""
from __future__ import annotations

from app.models import (
    AlertMetric,
    AlertRuleKind,
)


# ───────────────────────── AC-11b: expand_per_metric_levels ─────────────────

class TestExpandPerMetricLevels:
    """AC-11b: expand_per_metric_levels() generiert AlertRule-Liste."""

    def test_function_exists_in_alert_preset_module(self):
        """expand_per_metric_levels muss in services.alert_preset importierbar sein."""
        from services.alert_preset import expand_per_metric_levels  # noqa: F401

    def test_off_level_generates_no_rule(self):
        """Metrik mit level='off' → keine AlertRule in der Liste."""
        from services.alert_preset import expand_per_metric_levels
        levels = {"wind_gust": "off"}
        rules = expand_per_metric_levels(levels)
        assert len(rules) == 0, "level='off' darf keine Regel erzeugen"

    def test_standard_wind_gust_has_correct_delta_threshold(self):
        """wind_gust standard → AlertRule mit threshold=20 (Delta-Schwelle aus METRIC_PRESETS)."""
        from services.alert_preset import expand_per_metric_levels
        levels = {"wind_gust": "standard"}
        rules = expand_per_metric_levels(levels)
        assert len(rules) == 1
        rule = rules[0]
        assert str(rule.metric) in ("wind_gust", AlertMetric.WIND_GUST), (
            f"Metrik stimmt nicht: {rule.metric!r}"
        )
        assert rule.threshold == 20, (
            f"Standard-Delta-Schwelle für Böen muss 20 sein, ist {rule.threshold}"
        )

    def test_entspannt_level_uses_relaxed_threshold(self):
        """wind_gust entspannt → threshold=35 (Entspannt-Wert aus METRIC_PRESETS)."""
        from services.alert_preset import expand_per_metric_levels
        rules = expand_per_metric_levels({"wind_gust": "entspannt"})
        assert rules[0].threshold == 35

    def test_sensibel_level_uses_tight_threshold(self):
        """wind_gust sensibel → threshold=12 (Sensibel-Wert aus METRIC_PRESETS)."""
        from services.alert_preset import expand_per_metric_levels
        rules = expand_per_metric_levels({"wind_gust": "sensibel"})
        assert rules[0].threshold == 12

    def test_multiple_metrics_mixed_levels(self):
        """Mehrere Metriken: off wird übersprungen, andere erzeugen je eine Regel."""
        from services.alert_preset import expand_per_metric_levels
        levels = {
            "wind_gust": "standard",
            "precipitation_sum": "off",
            "visibility": "entspannt",
        }
        rules = expand_per_metric_levels(levels)
        assert len(rules) == 2, f"Erwartet 2 Regeln (precipitation_sum=off übersprungen), got {len(rules)}"
        metrics = {str(r.metric) for r in rules}
        assert "wind_gust" in metrics
        assert "visibility" in metrics
        assert "precipitation_sum" not in metrics


# ───────────────────────── AC-11c: visibility = THRESHOLD_CROSSING ───────────

class TestVisibilityThresholdCrossing:
    """AC-11c: visibility nutzt THRESHOLD_CROSSING, nicht DELTA."""

    def test_visibility_rule_has_threshold_crossing_kind(self):
        """visibility → AlertRuleKind.THRESHOLD_CROSSING (absoluter Schwellwert, nicht Delta)."""
        from services.alert_preset import expand_per_metric_levels
        rules = expand_per_metric_levels({"visibility": "standard"})
        assert len(rules) == 1
        rule = rules[0]
        assert rule.kind == AlertRuleKind.THRESHOLD_CROSSING, (
            f"visibility muss THRESHOLD_CROSSING sein, ist {rule.kind!r}"
        )

    def test_visibility_standard_threshold_is_1000(self):
        """visibility standard → threshold=1000 (m, unter dieser Grenze wird gewarnt)."""
        from services.alert_preset import expand_per_metric_levels
        rules = expand_per_metric_levels({"visibility": "standard"})
        assert rules[0].threshold == 1000, (
            f"visibility Standard-Schwelle muss 1000 m sein, ist {rules[0].threshold}"
        )

    def test_visibility_entspannt_threshold_is_500(self):
        """visibility entspannt → threshold=500 m."""
        from services.alert_preset import expand_per_metric_levels
        rules = expand_per_metric_levels({"visibility": "entspannt"})
        assert rules[0].threshold == 500

    def test_wind_gust_rule_has_delta_kind(self):
        """wind_gust → AlertRuleKind.DELTA (nicht THRESHOLD_CROSSING)."""
        from services.alert_preset import expand_per_metric_levels
        rules = expand_per_metric_levels({"wind_gust": "standard"})
        assert rules[0].kind == AlertRuleKind.DELTA, (
            f"wind_gust muss DELTA sein, ist {rules[0].kind!r}"
        )


# ───────────────────────── AC-11: trip_alert Prioritätskette ─────────────────

class TestTripAlertPriority:
    """AC-11, abgelöst mit #3960: weder metric_alert_levels noch alert_preset
    bestimmen die Schwelle, sondern „Alarm ab“."""

    def test_alarm_ab_statt_metric_alert_levels_und_alert_preset(self):
        """
        alert_preset='entspannt' und jede alte Stufe für 'thunder_onset': der um
        1 h vorgezogene Gewitterbeginn meldet (bei 'entspannt' wären es 2 h),
        solange „Alarm ab“ nicht „Nie“ ist. Geprüft am echten Weg der Engine.
        """
        from datetime import datetime, timezone

        from app.ampel import resolve_ampel
        from app.models import MetricConfig, SegmentWeatherSummary, UnifiedWeatherDisplayConfig
        from services.deviation_alert_engine import DeviationAlertEngine
        from services.point_weather import AlertEvaluationConfig, PointWeatherData

        def punkt(stunde):
            return PointWeatherData(
                id="1", name="P", lat=46.0, lon=11.0, timeseries=None,
                aggregated=SegmentWeatherSummary(thunder_onset_utc=datetime(2026, 6, 23, stunde)),
                fetched_at=datetime.now(timezone.utc), provider="tdd-864")

        for stufe in ("off", "entspannt", "standard"):
            for ab, gemeldet in (("never", []), ("orange", ["thunder_onset_utc"])):
                dc = UnifiedWeatherDisplayConfig(
                    trip_id="tdd-864-priority", alert_preset="entspannt",
                    metrics=[MetricConfig(metric_id="thunder", enabled=True)],
                    metric_alert_levels={"thunder_onset": stufe})
                ampel = resolve_ampel({"display_config": {"ampel": {
                    "template": "allgemein", "metrics": {"thunder": {"alarm_ab": ab}}}}})
                config = AlertEvaluationConfig(display_config=dc, ampel=ampel)
                changes = DeviationAlertEngine().evaluate([punkt(15)], [punkt(14)], config, {}).changes
                assert [c.metric for c in changes] == gemeldet, (stufe, ab)

    def test_metric_alert_levels_off_for_all_produces_no_rules(self):
        """metric_alert_levels mit allen Metriken='off' → leere Regel-Liste."""
        from services.alert_preset import expand_per_metric_levels
        levels = {
            "wind_gust": "off",
            "precipitation_sum": "off",
            "visibility": "off",
        }
        rules = expand_per_metric_levels(levels)
        assert rules == [], f"Alle 'off' → leere Regelliste, got {rules}"
