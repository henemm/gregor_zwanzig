"""
F8: Risk Engine (Daten-Layer) v2.0

Centralized risk assessment: SegmentWeatherData → RiskAssessment.
Reads thresholds from MetricCatalog. Pure data layer — no rendering,
no recommendations.

SPEC: docs/specs/modules/risk_engine.md v2.0
"""

import logging
from typing import Optional

from app.metric_catalog import get_metric
from app.models import (
    ExposedSection,
    Risk,
    RiskAssessment,
    RiskLevel,
    RiskType,
    SegmentWeatherData,
    SegmentWeatherSummary,
    ThunderLevel,
)

logger = logging.getLogger(__name__)

_LEVEL_ORDER = {RiskLevel.LOW: 0, RiskLevel.MODERATE: 1, RiskLevel.HIGH: 2}


class RiskEngine:
    """
    Centralized risk assessment service.

    Evaluates SegmentWeatherSummary against MetricCatalog thresholds
    and returns structured RiskAssessment objects.
    """

    def assess_segment(
        self,
        segment: SegmentWeatherData,
        exposed_sections: list[ExposedSection] | None = None,
    ) -> RiskAssessment:
        """
        Assess risks for a single segment.

        Returns RiskAssessment with 0..N Risk objects,
        deduplicated per RiskType (highest level wins),
        sorted by level (HIGH first).
        """
        agg = segment.aggregated
        risks: list[Risk] = []

        # Rule 1: Thunder (enum-based)
        self._check_thunder(agg, risks)

        # Rule 2 (CAPE) wurde ersatzlos gestrichen -- Issue #1592 Scheibe C2.
        # NICHT wieder einbauen: CAPE ist ueber die Fusion
        # (`thunder_level_from_signals`, geeichte Modell-/Gebietsschwelle,
        # auf `ThunderLevel.LOW` gedeckelt) bereits in `thunder_level_max`
        # enthalten und wird von Regel 1 (`_check_thunder`) ausgewertet.
        # Eine zweite Zaehlung gegen die Katalogleiter unterlief die
        # Deckelung aus ADR-0048 / feat_1474 AC-6 ("CAPE misst Energie, kein
        # Ereignis"), weil `_deduplicate()` je RiskType die hoechste Stufe
        # behaelt und die ungedeckelte Zaehlung dort gewann.

        # Rule 3: Wind
        self._check_catalog_metric(
            agg, "wind", agg.wind_max_kmh, RiskType.WIND, risks,
            extra_fields={"gust_kmh": agg.gust_max_kmh},
        )

        # Rule 4: Gust
        self._check_catalog_metric(
            agg, "gust", agg.gust_max_kmh, RiskType.WIND, risks,
            extra_fields={"gust_kmh": agg.gust_max_kmh},
        )

        # Rule 5: Precipitation
        self._check_catalog_metric(
            agg, "precipitation", agg.precip_sum_mm, RiskType.RAIN, risks,
            extra_fields={"amount_mm": agg.precip_sum_mm},
        )

        # Rule 6: Rain probability
        self._check_catalog_metric(
            agg, "rain_probability", agg.pop_max_pct, RiskType.RAIN, risks,
        )

        # Rule 7: Wind chill (inverted)
        self._check_catalog_metric(
            agg, "wind_chill", agg.wind_chill_min_c, RiskType.WIND_CHILL, risks,
            extra_fields={"feels_like_c": agg.wind_chill_min_c},
        )

        # Rule 8: Visibility (inverted)
        self._check_catalog_metric(
            agg, "visibility", agg.visibility_min_m, RiskType.POOR_VISIBILITY, risks,
            extra_fields={"visibility_m": agg.visibility_min_m},
        )

        # Rule 9: Wind Exposition (if segment overlaps exposed section)
        if exposed_sections:
            self._check_wind_exposition(agg, segment, exposed_sections, risks)

        # Rule 10: Low forecast confidence (Issue #121)
        # Must run AFTER all other checks - depends on which HIGH risks already fired.
        self._check_confidence(agg, risks)

        return RiskAssessment(risks=self._deduplicate(risks))

    def assess_segments(
        self, segments: list[SegmentWeatherData]
    ) -> list[RiskAssessment]:
        """Assess risks for multiple segments."""
        return [self.assess_segment(seg) for seg in segments]

    def get_max_risk_level(self, assessment: RiskAssessment) -> RiskLevel:
        """Get the highest risk level in an assessment."""
        if not assessment.risks:
            return RiskLevel.LOW
        return max(assessment.risks, key=lambda r: _LEVEL_ORDER[r.level]).level

    # --- Internal ---

    def _check_thunder(
        self, agg: SegmentWeatherSummary, risks: list[Risk]
    ) -> None:
        """Rule 1: Thunder level enum → THUNDERSTORM risk."""
        if not agg.thunder_level_max:
            return
        if agg.thunder_level_max == ThunderLevel.HIGH:
            risks.append(Risk(type=RiskType.THUNDERSTORM, level=RiskLevel.HIGH))
        elif agg.thunder_level_max == ThunderLevel.MED:
            risks.append(Risk(type=RiskType.THUNDERSTORM, level=RiskLevel.MODERATE))
        elif agg.thunder_level_max == ThunderLevel.LOW:
            # Issue #1474 (Spec Abschnitt 4): dritter Zweig -- ohne ihn faellt
            # "leicht" bei den direkten Konsumenten (trip_report.py,
            # sms_trip.py) auf den generischen englischen Fallback zurueck.
            risks.append(Risk(type=RiskType.THUNDERSTORM, level=RiskLevel.LOW))

    def _check_catalog_metric(
        self,
        agg: SegmentWeatherSummary,
        metric_id: str,
        value: Optional[float | int],
        risk_type: RiskType,
        risks: list[Risk],
        extra_fields: Optional[dict] = None,
    ) -> None:
        """Check a metric against its catalog risk_thresholds."""
        if value is None:
            return

        try:
            rt = get_metric(metric_id).risk_thresholds
        except (KeyError, AttributeError):
            return

        if not rt:
            return

        level = None

        # Inverted thresholds (high_lt = "high if less than")
        if "high_lt" in rt and value < rt["high_lt"]:
            level = RiskLevel.HIGH
        # Normal thresholds (high first, then medium)
        elif "high" in rt and value > rt["high"]:
            level = RiskLevel.HIGH
        elif "medium" in rt and value >= rt["medium"]:
            level = RiskLevel.MODERATE

        if level:
            kwargs = {"type": risk_type, "level": level}
            if extra_fields:
                kwargs.update(extra_fields)
            risks.append(Risk(**kwargs))

    def _check_confidence(
        self, agg: SegmentWeatherSummary, risks: list[Risk]
    ) -> None:
        """Rule 10: LOW_CONFIDENCE risk (Issue #121).

        Fires only if confidence is low (``vorhersage_unsicher``) AND at least
        one HIGH-level THUNDERSTORM/WIND/RAIN risk is already present. Prevents
        alarm noise on stable bad-weather forecasts.
        """
        from output.metric_format import vorhersage_unsicher

        if not vorhersage_unsicher(agg.confidence_pct_min):
            return
        high_risk_present = any(
            r.type in (RiskType.THUNDERSTORM, RiskType.WIND, RiskType.RAIN)
            and r.level == RiskLevel.HIGH
            for r in risks
        )
        if high_risk_present:
            risks.append(
                Risk(type=RiskType.LOW_CONFIDENCE, level=RiskLevel.MODERATE)
            )

    def _check_wind_exposition(
        self,
        agg: SegmentWeatherSummary,
        segment: SegmentWeatherData,
        exposed_sections: list[ExposedSection],
        risks: list[Risk],
    ) -> None:
        """Rule 9: Escalate wind risk if segment crosses exposed section.

        Exposed sections have lower wind thresholds than normal.
        """
        seg = segment.segment
        seg_start_km = seg.start_point.distance_from_start_km
        seg_end_km = seg.end_point.distance_from_start_km

        # Check if segment overlaps any exposed section
        overlaps = any(
            seg_start_km < es.end_km and seg_end_km > es.start_km
            for es in exposed_sections
        )
        if not overlaps:
            return

        # Check wind against exposition thresholds
        level = None
        for metric_id, value in [("wind", agg.wind_max_kmh), ("gust", agg.gust_max_kmh)]:
            if value is None:
                continue
            try:
                et = get_metric(metric_id).exposition_risk_thresholds
            except (KeyError, AttributeError):
                continue
            if not et:
                continue
            if "high" in et and value >= et["high"]:
                level = RiskLevel.HIGH
                break
            if "medium" in et and value >= et["medium"]:
                if level is None or _LEVEL_ORDER.get(RiskLevel.MODERATE, 0) > _LEVEL_ORDER.get(level, -1):
                    level = RiskLevel.MODERATE

        if level:
            risks.append(Risk(type=RiskType.WIND_EXPOSITION, level=level, gust_kmh=agg.gust_max_kmh))

    def _deduplicate(self, risks: list[Risk]) -> list[Risk]:
        """Per RiskType, keep only the highest level. Sort HIGH first."""
        best: dict[RiskType, Risk] = {}
        for risk in risks:
            existing = best.get(risk.type)
            if existing is None or _LEVEL_ORDER[risk.level] > _LEVEL_ORDER[existing.level]:
                best[risk.type] = risk
        return sorted(
            best.values(),
            key=lambda r: _LEVEL_ORDER[r.level],
            reverse=True,
        )
