"""
Unit tests for WeatherChangeDetectionService.

Tests change detection with known values (NO MOCKS).
v2.0: Added catalog integration tests.
"""
from datetime import datetime, timezone

import pytest

from app.metric_catalog import get_change_detection_map
from app.models import (
    ChangeSeverity,
    ForecastMeta,
    GPXPoint,
    NormalizedTimeseries,
    Provider,
    SegmentWeatherData,
    SegmentWeatherSummary,
    ThunderLevel,
    TripSegment,
)
from services.weather_change_detection import WeatherChangeDetectionService


class TestWeatherChangeDetectionService:
    """Test change detection with known synthetic data."""

    @pytest.fixture
    def service(self):
        """Default service with catalog-driven thresholds."""
        return WeatherChangeDetectionService()

    @pytest.fixture
    def base_segment(self):
        """Base trip segment for testing."""
        now = datetime.now(timezone.utc)
        return TripSegment(
            segment_id=1,
            start_point=GPXPoint(lat=47.0, lon=11.0, elevation_m=1000),
            end_point=GPXPoint(lat=47.1, lon=11.1, elevation_m=1500),
            start_time=now,
            end_time=now,
            duration_hours=2.0,
            distance_km=5.0,
            ascent_m=500,
            descent_m=0,
        )

    @pytest.fixture
    def old_summary(self):
        """Old (cached) weather summary."""
        return SegmentWeatherSummary(
            temp_min_c=10.0,
            temp_max_c=18.0,
            temp_avg_c=14.0,
            wind_max_kmh=15.0,
            gust_max_kmh=20.0,
            precip_sum_mm=5.0,
            cloud_avg_pct=30,
            humidity_avg_pct=50,
            thunder_level_max=ThunderLevel.NONE,
            visibility_min_m=5000,
            dewpoint_avg_c=8.0,
            pressure_avg_hpa=1015.0,
            wind_chill_min_c=7.0,
        )

    @pytest.fixture
    def old_data(self, base_segment, old_summary):
        """Old SegmentWeatherData."""
        return SegmentWeatherData(
            segment=base_segment,
            timeseries=NormalizedTimeseries(
                meta=ForecastMeta(
                    provider=Provider.GEOSPHERE,
                    model="test",
                    run=datetime.now(timezone.utc),
                    grid_res_km=1.0,
                    interp="test",
                ),
                data=[],
            ),
            aggregated=old_summary,
            fetched_at=datetime.now(timezone.utc),
            provider="geosphere",
        )

    def test_no_changes_identical_summaries(self, service, old_data):
        """
        GIVEN: Old and new data with identical summaries
        WHEN: detect_changes()
        THEN: Returns empty list (no changes)
        """
        new_data = old_data  # Identical
        changes = service.detect_changes(old_data, new_data)
        assert changes == []

    def test_single_minor_change_temp(self, service, old_data, base_segment):
        """
        GIVEN: Temp changed from 18°C to 24°C (delta = +6°C, threshold = 5°C)
        WHEN: detect_changes()
        THEN: Returns 1 WeatherChange with MINOR severity (1.2x threshold)
        """
        new_summary = SegmentWeatherSummary(
            temp_min_c=10.0,
            temp_max_c=24.0,  # +6°C change
            temp_avg_c=14.0,
            wind_max_kmh=15.0,
            gust_max_kmh=20.0,
            precip_sum_mm=5.0,
            cloud_avg_pct=30,
            humidity_avg_pct=50,
            visibility_min_m=5000,
        )
        new_data = SegmentWeatherData(
            segment=base_segment,
            timeseries=old_data.timeseries,
            aggregated=new_summary,
            fetched_at=datetime.now(timezone.utc),
            provider="geosphere",
        )

        changes = service.detect_changes(old_data, new_data)

        assert len(changes) == 1
        change = changes[0]
        assert change.metric == "temp_max_c"
        assert change.old_value == 18.0
        assert change.new_value == 24.0
        assert change.delta == 6.0
        assert change.threshold == 5.0
        assert change.severity == ChangeSeverity.MINOR
        assert change.direction == "increase"

    def test_single_moderate_change_wind(self, service, old_data, base_segment):
        """
        GIVEN: Wind changed from 15 to 45 km/h (delta = +30, threshold = 20)
        WHEN: detect_changes()
        THEN: Returns 1 WeatherChange with MODERATE severity (1.5x threshold)
        """
        new_summary = SegmentWeatherSummary(
            temp_min_c=10.0,
            temp_max_c=18.0,
            temp_avg_c=14.0,
            wind_max_kmh=45.0,  # +30 km/h change
            gust_max_kmh=20.0,
            precip_sum_mm=5.0,
            cloud_avg_pct=30,
            humidity_avg_pct=50,
            visibility_min_m=5000,
        )
        new_data = SegmentWeatherData(
            segment=base_segment,
            timeseries=old_data.timeseries,
            aggregated=new_summary,
            fetched_at=datetime.now(timezone.utc),
            provider="geosphere",
        )

        changes = service.detect_changes(old_data, new_data)

        assert len(changes) == 1
        change = changes[0]
        assert change.metric == "wind_max_kmh"
        assert change.old_value == 15.0
        assert change.new_value == 45.0
        assert change.delta == 30.0
        assert change.threshold == 20.0
        assert change.severity == ChangeSeverity.MODERATE
        assert change.direction == "increase"

    def test_single_major_change_precip(self, service, old_data, base_segment):
        """
        GIVEN: Precip changed from 5 to 30 mm (delta = +25, threshold = 10)
        WHEN: detect_changes()
        THEN: Returns 1 WeatherChange with MAJOR severity (2.5x threshold)
        """
        new_summary = SegmentWeatherSummary(
            temp_min_c=10.0,
            temp_max_c=18.0,
            temp_avg_c=14.0,
            wind_max_kmh=15.0,
            gust_max_kmh=20.0,
            precip_sum_mm=30.0,  # +25 mm change
            cloud_avg_pct=30,
            humidity_avg_pct=50,
            visibility_min_m=5000,
        )
        new_data = SegmentWeatherData(
            segment=base_segment,
            timeseries=old_data.timeseries,
            aggregated=new_summary,
            fetched_at=datetime.now(timezone.utc),
            provider="geosphere",
        )

        changes = service.detect_changes(old_data, new_data)

        assert len(changes) == 1
        change = changes[0]
        assert change.metric == "precip_sum_mm"
        assert change.old_value == 5.0
        assert change.new_value == 30.0
        assert change.delta == 25.0
        assert change.threshold == 10.0
        assert change.severity == ChangeSeverity.MAJOR
        assert change.direction == "increase"

    def test_multiple_changes(self, service, old_data, base_segment):
        """
        GIVEN: Multiple metrics changed (temp +7°C, wind +25 km/h, precip +15 mm)
        WHEN: detect_changes()
        THEN: Returns 3 WeatherChange objects
        """
        new_summary = SegmentWeatherSummary(
            temp_min_c=10.0,
            temp_max_c=25.0,  # +7°C
            temp_avg_c=14.0,
            wind_max_kmh=40.0,  # +25 km/h
            gust_max_kmh=20.0,
            precip_sum_mm=20.0,  # +15 mm
            cloud_avg_pct=30,
            humidity_avg_pct=50,
            visibility_min_m=5000,
        )
        new_data = SegmentWeatherData(
            segment=base_segment,
            timeseries=old_data.timeseries,
            aggregated=new_summary,
            fetched_at=datetime.now(timezone.utc),
            provider="geosphere",
        )

        changes = service.detect_changes(old_data, new_data)

        assert len(changes) == 3
        metrics = {c.metric for c in changes}
        assert metrics == {"temp_max_c", "wind_max_kmh", "precip_sum_mm"}

    def test_negative_delta_decrease(self, service, old_data, base_segment):
        """
        GIVEN: Temp decreased from 18°C to 10°C (delta = -8°C)
        WHEN: detect_changes()
        THEN: Returns WeatherChange with direction="decrease"
        """
        new_summary = SegmentWeatherSummary(
            temp_min_c=10.0,
            temp_max_c=10.0,  # -8°C change
            temp_avg_c=10.0,
            wind_max_kmh=15.0,
            gust_max_kmh=20.0,
            precip_sum_mm=5.0,
            cloud_avg_pct=30,
            humidity_avg_pct=50,
            visibility_min_m=5000,
        )
        new_data = SegmentWeatherData(
            segment=base_segment,
            timeseries=old_data.timeseries,
            aggregated=new_summary,
            fetched_at=datetime.now(timezone.utc),
            provider="geosphere",
        )

        changes = service.detect_changes(old_data, new_data)

        assert len(changes) == 1
        change = changes[0]
        assert change.metric == "temp_max_c"
        assert change.delta == -8.0
        assert change.direction == "decrease"
        assert change.severity == ChangeSeverity.MODERATE  # 1.6x threshold

    def test_below_threshold_ignored(self, service, old_data, base_segment):
        """
        GIVEN: Temp changed by only +3°C (below threshold of 5°C)
        WHEN: detect_changes()
        THEN: Returns empty list (change ignored)
        """
        new_summary = SegmentWeatherSummary(
            temp_min_c=10.0,
            temp_max_c=21.0,  # +3°C (below threshold)
            temp_avg_c=14.0,
            wind_max_kmh=15.0,
            gust_max_kmh=20.0,
            precip_sum_mm=5.0,
            cloud_avg_pct=30,
            humidity_avg_pct=50,
            visibility_min_m=5000,
        )
        new_data = SegmentWeatherData(
            segment=base_segment,
            timeseries=old_data.timeseries,
            aggregated=new_summary,
            fetched_at=datetime.now(timezone.utc),
            provider="geosphere",
        )

        changes = service.detect_changes(old_data, new_data)

        assert changes == []

    def test_none_values_skipped(self, service, old_data, base_segment):
        """
        GIVEN: New summary has None for dewpoint_avg_c
        WHEN: detect_changes()
        THEN: Skips dewpoint comparison (no error)
        """
        new_summary = SegmentWeatherSummary(
            temp_min_c=10.0,
            temp_max_c=18.0,
            temp_avg_c=14.0,
            wind_max_kmh=15.0,
            gust_max_kmh=20.0,
            precip_sum_mm=5.0,
            cloud_avg_pct=30,
            humidity_avg_pct=50,
            visibility_min_m=5000,
            dewpoint_avg_c=None,  # None value
        )
        new_data = SegmentWeatherData(
            segment=base_segment,
            timeseries=old_data.timeseries,
            aggregated=new_summary,
            fetched_at=datetime.now(timezone.utc),
            provider="geosphere",
        )

        changes = service.detect_changes(old_data, new_data)

        # Should not raise error, just skip dewpoint
        assert isinstance(changes, list)

    def test_severity_edge_case_exact_threshold(self, service, old_data, base_segment):
        """
        GIVEN: Delta = exactly 1.5x threshold
        WHEN: detect_changes()
        THEN: Classified as MODERATE
        """
        new_summary = SegmentWeatherSummary(
            temp_min_c=10.0,
            temp_max_c=25.5,  # +7.5°C (exactly 1.5x threshold of 5°C)
            temp_avg_c=14.0,
            wind_max_kmh=15.0,
            gust_max_kmh=20.0,
            precip_sum_mm=5.0,
            cloud_avg_pct=30,
            humidity_avg_pct=50,
            visibility_min_m=5000,
        )
        new_data = SegmentWeatherData(
            segment=base_segment,
            timeseries=old_data.timeseries,
            aggregated=new_summary,
            fetched_at=datetime.now(timezone.utc),
            provider="geosphere",
        )

        changes = service.detect_changes(old_data, new_data)

        assert len(changes) == 1
        assert changes[0].severity == ChangeSeverity.MODERATE

    def test_severity_classification_boundaries(self, service):
        """
        GIVEN: Various delta/threshold ratios
        WHEN: _classify_severity()
        THEN: Correct severity for each boundary
        """
        # MINOR: 1.1x threshold
        assert service._classify_severity(5.5, 5.0) == ChangeSeverity.MINOR

        # MODERATE: 1.5x threshold
        assert service._classify_severity(7.5, 5.0) == ChangeSeverity.MODERATE

        # MAJOR: 2.1x threshold
        assert service._classify_severity(10.5, 5.0) == ChangeSeverity.MAJOR


class TestMetricCatalogIntegration:
    """v2.0: Test catalog-driven thresholds."""

    def test_get_change_detection_map_returns_13_entries(self):
        """
        GIVEN: MetricCatalog mit threshold=None für die 6 Vorboten-Metriken
        WHEN: get_change_detection_map()
        THEN: Returns exactly 13 entries.

        Issue #889 / ADR-0010: humidity, dewpoint, rain_probability, cloud_total,
        pressure und wind_chill tragen default_change_threshold=None und fallen
        damit aus der Change-Detection-Map (vormals 19 Einträge). Issue #1391:
        snowfall_limit trägt jetzt `summary_fields` -- die Schwelle (200.0)
        entsteht erstmals wirklich (vormals 13 Einträge trotz gesetzter
        Schwelle, weil summary_fields fehlte). Issue #1585: cape ist zentral
        nicht mehr waehlbar und faellt damit ebenfalls heraus (14 -> 13) --
        eine Groesse, die niemand mehr waehlen kann, darf auch keinen
        Aenderungs-Alarm mehr tragen.
        """
        detection_map = get_change_detection_map()
        assert len(detection_map) == 13

    def test_get_change_detection_map_values_match_v2(self):
        """
        GIVEN: MetricCatalog with summary_fields + default_change_threshold
        WHEN: get_change_detection_map()
        THEN: Produces thresholds ohne die 6 Vorboten-Metriken (Issue #889).
        """
        expected = {
            "temp_min_c": 5.0,
            "temp_max_c": 5.0,
            "temp_avg_c": 5.0,
            "wind_max_kmh": 20.0,
            "gust_max_kmh": 20.0,
            "precip_sum_mm": 10.0,
            "visibility_min_m": 1000,
            "snow_depth_cm": 10.0,
            "freezing_level_m": 200,
            "uv_index_max": 3.0,
            "snow_new_sum_cm": 5.0,
            "thunder_level_max": 1.0,
            "snowfall_limit_m": 200.0,
        }
        detection_map = get_change_detection_map()
        assert detection_map == expected

    def test_default_constructor_uses_catalog(self):
        """
        GIVEN: No arguments to constructor
        WHEN: WeatherChangeDetectionService()
        THEN: _thresholds matches get_change_detection_map()
        """
        service = WeatherChangeDetectionService()
        assert service._thresholds == get_change_detection_map()


class TestSnowfallLimitChangeDetection:
    """#1391 (rot vor Fix): ``snowfall_limit`` traegt im zentralen Katalog
    kein ``summary_fields``, obwohl ``SegmentWeatherSummary.snowfall_limit_m``
    existiert und befuellt wird (``_compute_snowfall_limit()``, MIN-Regel).
    ``from_display_config()`` baut Schwellen ueber
    ``metric_def.summary_fields.values()`` -- fuer die Schneefallgrenze
    entsteht deshalb NIE eine Schwelle, der Abweichungs-Alarm kann strukturell
    nicht feuern.
    """

    @staticmethod
    def _segment():
        now = datetime.now(timezone.utc)
        return TripSegment(
            segment_id=1,
            start_point=GPXPoint(lat=47.0, lon=11.0, elevation_m=1000),
            end_point=GPXPoint(lat=47.1, lon=11.1, elevation_m=1500),
            start_time=now,
            end_time=now,
            duration_hours=2.0,
            distance_km=5.0,
            ascent_m=500,
            descent_m=0,
        )

    @classmethod
    def _data(cls, summary: SegmentWeatherSummary) -> SegmentWeatherData:
        return SegmentWeatherData(
            segment=cls._segment(),
            timeseries=NormalizedTimeseries(
                meta=ForecastMeta(
                    provider=Provider.GEOSPHERE,
                    model="test",
                    run=datetime.now(timezone.utc),
                    grid_res_km=1.0,
                    interp="test",
                ),
                data=[],
            ),
            aggregated=summary,
            fetched_at=datetime.now(timezone.utc),
            provider="geosphere",
        )

    def test_threshold_built_for_snowfall_limit_field(self):
        """AC-1 (Teil 1): der Katalog traegt fuer die Schneefallgrenze die
        Schwelle 200 m auf dem Feld ``snowfall_limit_m``."""
        assert get_change_detection_map()["snowfall_limit_m"] == 200.0

    def test_significant_drop_is_detected_via_detect_changes(self):
        """AC-1 (Teil 2): ein Absinken der Schneefallgrenze um mehr als 200 m
        muss ueber den ECHTEN Vergleichsweg (detect_changes) als Abweichung
        erkannt werden."""
        service = WeatherChangeDetectionService()
        old = SegmentWeatherSummary(snowfall_limit_m=2500)
        new = SegmentWeatherSummary(snowfall_limit_m=2250)  # -250 m, > 200 m Schwelle

        changes = service.detect_changes(self._data(old), self._data(new))

        sl_changes = [c for c in changes if c.metric == "snowfall_limit_m"]
        assert sl_changes, (
            "Absinken der Schneefallgrenze um 250 m (> 200 m Schwelle) muss "
            f"einen Change-Eintrag erzeugen, detect_changes() liefert aber: "
            f"{changes} -- der Alarm fuer die Schneefallgrenze kann "
            "strukturell nicht feuern (#1391)."
        )
        assert sl_changes[0].direction == "decrease"
        assert sl_changes[0].delta == -250.0

    def test_small_drop_below_threshold_stays_silent(self):
        """Regressions-Absicherung (darf bereits heute gruen sein): ein
        Absinken um weniger als 200 m darf keinen Change-Eintrag erzeugen --
        heute trivial wahr (es entsteht nie ein Change), nach dem Fix, weil
        die Schwelle greift, aber nicht ueberschritten wird."""
        service = WeatherChangeDetectionService()
        old = SegmentWeatherSummary(snowfall_limit_m=2500)
        new = SegmentWeatherSummary(snowfall_limit_m=2400)  # -100 m, < 200 m Schwelle

        changes = service.detect_changes(self._data(old), self._data(new))

        sl_changes = [c for c in changes if c.metric == "snowfall_limit_m"]
        assert sl_changes == [], (
            f"Absinken um 100 m (< 200 m Schwelle) darf keinen Change-Eintrag "
            f"erzeugen, erzeugt wurde aber: {sl_changes}"
        )
