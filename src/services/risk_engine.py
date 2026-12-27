"""
F8: Risk Engine (Daten-Layer) v2.0

Centralized risk assessment: SegmentWeatherData → RiskAssessment.
Reads thresholds from MetricCatalog. Pure data layer — no rendering,
no recommendations.

SPEC: docs/specs/modules/risk_engine.md v2.0
"""

import logging

from app.models import (
    ExposedSection,
    Risk,
    RiskAssessment,
    RiskLevel,
    RiskType,
    SegmentWeatherData,
    SegmentWeatherSummary,
)
from output.metric_format import (
    exposition_risiko_stufe,
    gewitter_risiko_stufe,
    risiko_stufe,
    vorhersage_unsicher,
)

logger = logging.getLogger(__name__)

_LEVEL_ORDER = {RiskLevel.LOW: 0, RiskLevel.MODERATE: 1, RiskLevel.HIGH: 2}


def _katalog_regeln(agg: SegmentWeatherSummary) -> tuple:
    """Rules 3-8 in fixed order: (metric_id, value, RiskType, extra fields).
    Wind, Gust, Precipitation, Rain probability, Wind chill (inverted),
    Visibility (inverted)."""
    return (
        ("wind", agg.wind_max_kmh, RiskType.WIND, {"gust_kmh": agg.gust_max_kmh}),
        ("gust", agg.gust_max_kmh, RiskType.WIND, {"gust_kmh": agg.gust_max_kmh}),
        ("precipitation", agg.precip_sum_mm, RiskType.RAIN,
         {"amount_mm": agg.precip_sum_mm}),
        ("rain_probability", agg.pop_max_pct, RiskType.RAIN, {}),
        ("wind_chill", agg.wind_chill_min_c, RiskType.WIND_CHILL,
         {"feels_like_c": agg.wind_chill_min_c}),
        ("visibility", agg.visibility_min_m, RiskType.POOR_VISIBILITY,
         {"visibility_m": agg.visibility_min_m}),
    )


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
        stufe = gewitter_risiko_stufe(agg.thunder_level_max)
        if stufe:
            risks.append(Risk(type=RiskType.THUNDERSTORM, level=stufe))

        # Rule 2 (CAPE) wurde ersatzlos gestrichen -- Issue #1592 Scheibe C2.
        # NICHT wieder einbauen: CAPE ist ueber die Fusion
        # (`thunder_level_from_signals`, auf `ThunderLevel.LOW` gedeckelt)
        # bereits in `thunder_level_max` enthalten und wird von Regel 1
        # ausgewertet; eine zweite Zaehlung unterlief ADR-0048, weil
        # `_deduplicate()` je RiskType die hoechste Stufe behaelt.

        # Rules 3-8: Stufe aus dem Katalog (metric_format.risiko_stufe, #4082).
        for metric_id, wert, risk_type, zusatz in _katalog_regeln(agg):
            stufe = risiko_stufe(metric_id, wert)
            if stufe:
                risks.append(Risk(type=risk_type, level=stufe, **zusatz))

        # Rule 9: Wind Exposition (if segment overlaps exposed section)
        if exposed_sections and self._overlaps_exposed(segment, exposed_sections):
            stufe = exposition_risiko_stufe(agg.wind_max_kmh, agg.gust_max_kmh)
            if stufe:
                risks.append(Risk(type=RiskType.WIND_EXPOSITION, level=stufe,
                                  gust_kmh=agg.gust_max_kmh))

        # Rule 10: Low forecast confidence (Issue #121) -- AFTER all other
        # rules: only with a HIGH thunder/wind/rain risk already present.
        if vorhersage_unsicher(agg.confidence_pct_min) and any(
            r.type in (RiskType.THUNDERSTORM, RiskType.WIND, RiskType.RAIN)
            and r.level == RiskLevel.HIGH for r in risks
        ):
            risks.append(Risk(type=RiskType.LOW_CONFIDENCE, level=RiskLevel.MODERATE))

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

    @staticmethod
    def _overlaps_exposed(
        segment: SegmentWeatherData, exposed_sections: list[ExposedSection],
    ) -> bool:
        """Rule 9 geometry: does the segment overlap any exposed section?"""
        seg_start_km = segment.segment.start_point.distance_from_start_km
        seg_end_km = segment.segment.end_point.distance_from_start_km
        return any(
            seg_start_km < es.end_km and seg_end_km > es.start_km
            for es in exposed_sections
        )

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
