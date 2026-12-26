"""
Unit tests for WeatherMetricsService (Feature 2.2a).

Tests compute_basis_metrics() with synthetic data.
NO MOCKS - uses real DTO structures with known values.
"""
from datetime import datetime, timezone

import pytest

from app.models import (
    ForecastDataPoint,
    ForecastMeta,
    NormalizedTimeseries,
    Provider,
    SegmentWeatherSummary,
    ThunderLevel,
)
from services.weather_metrics import WeatherMetricsService


class TestWeatherMetricsServiceKnownValues:
    """Test metrics computation with known synthetic values."""

    @pytest.fixture
    def service(self):
        """WeatherMetricsService instance."""
        return WeatherMetricsService()

    @pytest.fixture
    def known_timeseries(self):
        """
        Synthetic timeseries with known values for exact validation.
        
        3 data points:
        - t2m_c: 10.0, 15.0, 20.0 → min=10, max=20, avg=15
        - wind10m_kmh: 10.0, 25.0, 15.0 → max=25
        - gust_kmh: 15.0, 35.0, 20.0 → max=35
        - precip_1h_mm: 1.0, 2.0, 0.5 → sum=3.5
        - cloud_total_pct: 45, 50, 55 → avg=50
        - humidity_pct: 60, 70, 80 → avg=70
        - thunder_level: NONE, MED, NONE → max=MED
        - visibility_m: 5000, 3000, 4000 → min=3000
        """
        meta = ForecastMeta(
            provider=Provider.GEOSPHERE,
            model="test",
            run=datetime.now(timezone.utc),
            grid_res_km=1.0,
            interp="test",
        )

        data = [
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 10, 0, tzinfo=timezone.utc),
                t2m_c=10.0,
                wind10m_kmh=10.0,
                gust_kmh=15.0,
                precip_1h_mm=1.0,
                cloud_total_pct=45,
                humidity_pct=60,
                thunder_level=ThunderLevel.NONE,
                visibility_m=5000,
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 11, 0, tzinfo=timezone.utc),
                t2m_c=15.0,
                wind10m_kmh=25.0,
                gust_kmh=35.0,
                precip_1h_mm=2.0,
                cloud_total_pct=50,
                humidity_pct=70,
                thunder_level=ThunderLevel.MED,
                visibility_m=3000,
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 12, 0, tzinfo=timezone.utc),
                t2m_c=20.0,
                wind10m_kmh=15.0,
                gust_kmh=20.0,
                precip_1h_mm=0.5,
                cloud_total_pct=55,
                humidity_pct=80,
                thunder_level=ThunderLevel.NONE,
                visibility_m=4000,
            ),
        ]

        return NormalizedTimeseries(meta=meta, data=data)

    def test_compute_basis_metrics_known_values(self, service, known_timeseries):
        """
        GIVEN: Timeseries with known values
        WHEN: compute_basis_metrics(timeseries, tz=None)
        THEN: All 8 metrics match expected calculations
        """
        result = service.compute_basis_metrics(known_timeseries, tz=None)

        # Temperature
        assert result.temp_min_c == 10.0
        assert result.temp_max_c == 20.0
        assert result.temp_avg_c == 15.0

        # Wind
        assert result.wind_max_kmh == 25.0

        # Gust
        assert result.gust_max_kmh == 35.0

        # Precipitation (SUM, not AVG!)
        assert result.precip_sum_mm == 3.5

        # Cloud Cover (AVG, rounded to int)
        assert result.cloud_avg_pct == 50

        # Humidity (AVG, rounded to int)
        assert result.humidity_avg_pct == 70

        # Thunder (MAX: NONE < MED < HIGH)
        assert result.thunder_level_max == ThunderLevel.MED

        # Visibility (MIN)
        assert result.visibility_min_m == 3000

    def test_aggregation_config_populated(self, service, known_timeseries):
        """
        GIVEN: Timeseries
        WHEN: compute_basis_metrics(timeseries, tz=None)
        THEN: aggregation_config has 17 entries with correct functions

        Issue #1475 S5a: 12 -> 13 Eintraege — `hail_flag` ("hail_priority")
        ist als Tages-/Etappen-Aggregat hinzugekommen (Spec AC-4).
        Issue #1680 S1: 13 -> 14 Eintraege — `thunder_level_max_signals`
        ("union_of_max_carriers") haelt fest, WELCHE Zutaten das
        Gewitter-Tagesmaximum tragen (Spec AC-10).
        Issue #1468: 14 -> 16 Eintraege — die beiden Beginn-Zeitpunkte
        ("onset") sind eigene Tages-Aggregate.
        Issue #2098: 16 -> 17 Eintraege — ohne `sunny_hours` ("sum") fiel der
        Segmentwert bei jeder Mehrsegment-Etappe still auf `None` und die
        Sonnenstunden-Spalte des 3-Tages-Ausblicks zeigte "–" (Befund A).
        """
        result = service.compute_basis_metrics(known_timeseries, tz=None)

        assert len(result.aggregation_config) == 17
        assert result.aggregation_config["sunny_hours"] == "sum"
        assert result.aggregation_config["temp_min_c"] == "min"
        assert result.aggregation_config["temp_max_c"] == "max"
        assert result.aggregation_config["temp_avg_c"] == "avg"
        assert result.aggregation_config["wind_max_kmh"] == "max"
        assert result.aggregation_config["gust_max_kmh"] == "max"
        assert result.aggregation_config["precip_sum_mm"] == "sum"
        assert result.aggregation_config["cloud_avg_pct"] == "avg"
        assert result.aggregation_config["humidity_avg_pct"] == "avg"
        assert result.aggregation_config["thunder_level_max"] == "max"
        assert result.aggregation_config["visibility_min_m"] == "min"
        assert result.aggregation_config["dominant_wmo_code"] == "max_wmo_severity"
        assert result.aggregation_config["dni_avg_wm2"] == "avg"
        assert result.aggregation_config["hail_flag"] == "hail_priority"
        # Issue #1680 S1: ohne diesen Eintrag faellt die Herkunft der
        # Gewitterstufe bei der Etappen-Aggregation (aggregate_stage())
        # stillschweigend heraus — ein reiner Zaehltest waere hier blind
        # fuer "falscher Schluessel drin, thunder_level_max_signals fehlt".
        assert (result.aggregation_config["thunder_level_max_signals"]
                == "union_of_max_carriers")
        # Issue #1468: dieselbe Ueberlegung wie eine Zeile hoeher — ein reiner
        # Zaehltest waere blind dafuer, dass ein Beginn-Feld fehlt und
        # stattdessen ein falscher Schluessel drinsteht.
        assert result.aggregation_config["thunder_onset_utc"] == "onset"
        assert result.aggregation_config["precip_heavy_onset_utc"] == "onset"


class TestWeatherMetricsServiceTemperature:
    """Test temperature-specific calculations."""

    @pytest.fixture
    def service(self):
        return WeatherMetricsService()

    def test_temperature_min_max_avg(self, service):
        """
        GIVEN: Timeseries with varying temperatures
        WHEN: compute_basis_metrics(timeseries, tz=None)
        THEN: MIN/MAX/AVG calculated correctly
        """
        meta = ForecastMeta(
            provider=Provider.GEOSPHERE,
            model="test",
            run=datetime.now(timezone.utc),
            grid_res_km=1.0,
            interp="test",
        )

        data = [
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 10, 0, tzinfo=timezone.utc), t2m_c=-5.0
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 11, 0, tzinfo=timezone.utc), t2m_c=0.0
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 12, 0, tzinfo=timezone.utc), t2m_c=5.0
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 13, 0, tzinfo=timezone.utc), t2m_c=10.0
            ),
        ]

        timeseries = NormalizedTimeseries(meta=meta, data=data)
        result = service.compute_basis_metrics(timeseries, tz=None)

        assert result.temp_min_c == -5.0
        assert result.temp_max_c == 10.0
        assert result.temp_avg_c == 2.5  # (-5 + 0 + 5 + 10) / 4


class TestWeatherMetricsServicePrecipitation:
    """Test precipitation SUM (not AVG)."""

    @pytest.fixture
    def service(self):
        return WeatherMetricsService()

    def test_precipitation_sum_not_avg(self, service):
        """
        GIVEN: Timeseries with hourly precipitation
        WHEN: compute_basis_metrics(timeseries, tz=None)
        THEN: precip_sum_mm is SUM of all values, not AVG
        """
        meta = ForecastMeta(
            provider=Provider.GEOSPHERE,
            model="test",
            run=datetime.now(timezone.utc),
            grid_res_km=1.0,
            interp="test",
        )

        data = [
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 10, 0, tzinfo=timezone.utc), precip_1h_mm=2.5
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 11, 0, tzinfo=timezone.utc), precip_1h_mm=3.0
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 12, 0, tzinfo=timezone.utc), precip_1h_mm=1.5
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 13, 0, tzinfo=timezone.utc), precip_1h_mm=0.0
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 14, 0, tzinfo=timezone.utc), precip_1h_mm=4.0
            ),
        ]

        timeseries = NormalizedTimeseries(meta=meta, data=data)
        result = service.compute_basis_metrics(timeseries, tz=None)

        # SUM, not AVG!
        assert result.precip_sum_mm == 11.0  # 2.5 + 3.0 + 1.5 + 0.0 + 4.0


class TestWeatherMetricsServiceThunderLevel:
    """Test thunder level MAX ordering."""

    @pytest.fixture
    def service(self):
        return WeatherMetricsService()

    def test_thunder_level_ordering_high(self, service):
        """
        GIVEN: Timeseries with mixed thunder levels including HIGH
        WHEN: compute_basis_metrics(timeseries, tz=None)
        THEN: thunder_level_max = HIGH
        """
        meta = ForecastMeta(
            provider=Provider.GEOSPHERE,
            model="test",
            run=datetime.now(timezone.utc),
            grid_res_km=1.0,
            interp="test",
        )

        data = [
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 10, 0, tzinfo=timezone.utc),
                thunder_level=ThunderLevel.NONE,
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 11, 0, tzinfo=timezone.utc),
                thunder_level=ThunderLevel.MED,
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 12, 0, tzinfo=timezone.utc),
                thunder_level=ThunderLevel.NONE,
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 13, 0, tzinfo=timezone.utc),
                thunder_level=ThunderLevel.HIGH,
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 14, 0, tzinfo=timezone.utc),
                thunder_level=ThunderLevel.MED,
            ),
        ]

        timeseries = NormalizedTimeseries(meta=meta, data=data)
        result = service.compute_basis_metrics(timeseries, tz=None)

        assert result.thunder_level_max == ThunderLevel.HIGH

    def test_thunder_level_ordering_med(self, service):
        """
        GIVEN: Timeseries with NONE and MED (no HIGH)
        WHEN: compute_basis_metrics(timeseries, tz=None)
        THEN: thunder_level_max = MED
        """
        meta = ForecastMeta(
            provider=Provider.GEOSPHERE,
            model="test",
            run=datetime.now(timezone.utc),
            grid_res_km=1.0,
            interp="test",
        )

        data = [
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 10, 0, tzinfo=timezone.utc),
                thunder_level=ThunderLevel.NONE,
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 11, 0, tzinfo=timezone.utc),
                thunder_level=ThunderLevel.MED,
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 12, 0, tzinfo=timezone.utc),
                thunder_level=ThunderLevel.NONE,
            ),
        ]

        timeseries = NormalizedTimeseries(meta=meta, data=data)
        result = service.compute_basis_metrics(timeseries, tz=None)

        assert result.thunder_level_max == ThunderLevel.MED


class TestWeatherMetricsServiceSparseData:
    """Test handling of sparse data with None values."""

    @pytest.fixture
    def service(self):
        return WeatherMetricsService()

    def test_sparse_data_with_none_values(self, service):
        """
        GIVEN: Timeseries with 50% None values for temperature
        WHEN: compute_basis_metrics(timeseries, tz=None)
        THEN: Metrics computed from available values only
        """
        meta = ForecastMeta(
            provider=Provider.GEOSPHERE,
            model="test",
            run=datetime.now(timezone.utc),
            grid_res_km=1.0,
            interp="test",
        )

        data = [
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 10, 0, tzinfo=timezone.utc), t2m_c=10.0
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 11, 0, tzinfo=timezone.utc), t2m_c=None
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 12, 0, tzinfo=timezone.utc), t2m_c=20.0
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 13, 0, tzinfo=timezone.utc), t2m_c=None
            ),
        ]

        timeseries = NormalizedTimeseries(meta=meta, data=data)
        result = service.compute_basis_metrics(timeseries, tz=None)

        # Computed from 10.0 and 20.0 only (ignore None)
        assert result.temp_min_c == 10.0
        assert result.temp_max_c == 20.0
        assert result.temp_avg_c == 15.0

    def test_all_none_values_for_metric(self, service):
        """
        GIVEN: Timeseries where all t2m_c are None
        WHEN: compute_basis_metrics(timeseries, tz=None)
        THEN: temp_min/max/avg all None, no error
        """
        meta = ForecastMeta(
            provider=Provider.GEOSPHERE,
            model="test",
            run=datetime.now(timezone.utc),
            grid_res_km=1.0,
            interp="test",
        )

        data = [
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 10, 0, tzinfo=timezone.utc),
                t2m_c=None,
                wind10m_kmh=10.0,
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 11, 0, tzinfo=timezone.utc),
                t2m_c=None,
                wind10m_kmh=15.0,
            ),
        ]

        timeseries = NormalizedTimeseries(meta=meta, data=data)
        result = service.compute_basis_metrics(timeseries, tz=None)

        # Temperature all None
        assert result.temp_min_c is None
        assert result.temp_max_c is None
        assert result.temp_avg_c is None

        # But wind still computed
        assert result.wind_max_kmh == 15.0


class TestWeatherMetricsServiceEdgeCases:
    """Test edge cases and error handling."""

    @pytest.fixture
    def service(self):
        return WeatherMetricsService()

    def test_empty_timeseries_raises_error(self, service):
        """
        GIVEN: Timeseries with empty data list
        WHEN: compute_basis_metrics(timeseries, tz=None)
        THEN: ValueError raised
        """
        meta = ForecastMeta(
            provider=Provider.GEOSPHERE,
            model="test",
            run=datetime.now(timezone.utc),
            grid_res_km=1.0,
            interp="test",
        )

        timeseries = NormalizedTimeseries(meta=meta, data=[])

        with pytest.raises(ValueError) as exc_info:
            service.compute_basis_metrics(timeseries, tz=None)

        assert "empty" in str(exc_info.value).lower()

    def test_percentage_rounding(self, service):
        """
        GIVEN: Timeseries with cloud_total_pct values that average to non-integer
        WHEN: compute_basis_metrics(timeseries, tz=None)
        THEN: cloud_avg_pct is rounded to int
        """
        meta = ForecastMeta(
            provider=Provider.GEOSPHERE,
            model="test",
            run=datetime.now(timezone.utc),
            grid_res_km=1.0,
            interp="test",
        )

        data = [
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 10, 0, tzinfo=timezone.utc), cloud_total_pct=45
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 11, 0, tzinfo=timezone.utc), cloud_total_pct=50
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 12, 0, tzinfo=timezone.utc), cloud_total_pct=56
            ),
        ]

        timeseries = NormalizedTimeseries(meta=meta, data=data)
        result = service.compute_basis_metrics(timeseries, tz=None)

        # (45 + 50 + 56) / 3 = 50.333... → rounds to 50
        assert isinstance(result.cloud_avg_pct, int)
        assert result.cloud_avg_pct == 50


# ============================================================================
# Feature 2.2b: Extended Metrics Tests
# ============================================================================


class TestWeatherMetricsServiceExtendedKnownValues:
    """Test extended metrics computation with known synthetic values."""

    @pytest.fixture
    def service(self):
        """WeatherMetricsService instance."""
        return WeatherMetricsService()

    @pytest.fixture
    def basis_summary(self):
        """Basis summary from Feature 2.2a."""
        return SegmentWeatherSummary(
            temp_min_c=10.0,
            temp_max_c=20.0,
            temp_avg_c=15.0,
            wind_max_kmh=25.0,
            gust_max_kmh=35.0,
            precip_sum_mm=3.5,
            cloud_avg_pct=50,
            humidity_avg_pct=70,
            thunder_level_max=ThunderLevel.MED,
            visibility_min_m=3000,
            aggregation_config={
                "temp_min_c": "min",
                "temp_max_c": "max",
                "temp_avg_c": "avg",
                "wind_max_kmh": "max",
                "gust_max_kmh": "max",
                "precip_sum_mm": "sum",
                "cloud_avg_pct": "avg",
                "humidity_avg_pct": "avg",
                "thunder_level_max": "max",
                "visibility_min_m": "min",
            },
        )

    @pytest.fixture
    def extended_timeseries(self):
        """
        Synthetic timeseries with extended fields.
        
        3 data points:
        - dewpoint_c: 5.0, 8.0, 11.0 → avg=8.0
        - pressure_msl_hpa: 1013.0, 1015.0, 1017.0 → avg=1015.0
        - wind_chill_c: -5.0, -3.0, -1.0 → min=-5.0
        - snow_depth_cm: 50, 60, 55 → max=60
        - freezing_level_m: 2000, 2100, 2050 → avg=2050
        """
        meta = ForecastMeta(
            provider=Provider.GEOSPHERE,
            model="test",
            run=datetime.now(timezone.utc),
            grid_res_km=1.0,
            interp="test",
        )

        data = [
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 10, 0, tzinfo=timezone.utc),
                t2m_c=10.0,
                dewpoint_c=5.0,
                pressure_msl_hpa=1013.0,
                wind_chill_c=-5.0,
                snow_depth_cm=50.0,
                freezing_level_m=2000,
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 11, 0, tzinfo=timezone.utc),
                t2m_c=15.0,
                dewpoint_c=8.0,
                pressure_msl_hpa=1015.0,
                wind_chill_c=-3.0,
                snow_depth_cm=60.0,
                freezing_level_m=2100,
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 12, 0, tzinfo=timezone.utc),
                t2m_c=20.0,
                dewpoint_c=11.0,
                pressure_msl_hpa=1017.0,
                wind_chill_c=-1.0,
                snow_depth_cm=55.0,
                freezing_level_m=2050,
            ),
        ]

        return NormalizedTimeseries(meta=meta, data=data)

    def test_compute_extended_metrics_known_values(
        self, service, extended_timeseries, basis_summary
    ):
        """
        GIVEN: Timeseries with known extended values
        WHEN: compute_extended_metrics(timeseries, basis_summary)
        THEN: All 5 extended metrics match expected calculations
        """
        result = service.compute_extended_metrics(extended_timeseries, basis_summary)

        # Extended metrics
        assert result.dewpoint_avg_c == 8.0
        assert result.pressure_avg_hpa == 1015.0
        assert result.wind_chill_min_c == -5.0
        assert result.snow_depth_cm == 60.0
        assert result.freezing_level_m == 2000  # #3902: MIN statt Mittel 2050

    def test_extended_preserves_basis_metrics(
        self, service, extended_timeseries, basis_summary
    ):
        """
        GIVEN: Basis summary with 8 metrics populated
        WHEN: compute_extended_metrics(timeseries, basis_summary)
        THEN: All 8 basis metrics preserved unchanged
        """
        result = service.compute_extended_metrics(extended_timeseries, basis_summary)

        # Basis metrics unchanged
        assert result.temp_min_c == 10.0
        assert result.temp_max_c == 20.0
        assert result.temp_avg_c == 15.0
        assert result.wind_max_kmh == 25.0
        assert result.gust_max_kmh == 35.0
        assert result.precip_sum_mm == 3.5
        assert result.cloud_avg_pct == 50
        assert result.humidity_avg_pct == 70
        assert result.thunder_level_max == ThunderLevel.MED
        assert result.visibility_min_m == 3000

    def test_extended_aggregation_config_merged(
        self, service, extended_timeseries, basis_summary
    ):
        """
        GIVEN: Basis summary with 10 config entries
        WHEN: compute_extended_metrics(timeseries, basis_summary)
        THEN: aggregation_config has 28 entries (10 basis + 8 extended
              [dewpoint_avg_c, pressure_avg_hpa, wind_chill_min_c,
              wind_chill_max_c, snow_depth_cm, freezing_level_m, pop_max_pct,
              cape_max_jkg — wind_chill_max_c kam mit Issue #1135 dazu] + 4 new
              [uv_index_max, snow_new_sum_cm, wind_direction_avg_deg,
              precip_type_dominant] + 1 confidence_pct_min from Issue #121 + 4
              from Issue #1391/#1392 [snowfall_limit_m, cloud_low_avg_pct,
              cloud_mid_avg_pct, cloud_high_avg_pct] + 1 cape_model_id from
              Issue #1592 F003 [Adversary-Befund: ohne diesen Eintrag faellt
              die Modell-Herkunft bei der Etappen-Aggregation heraus])
        """
        result = service.compute_extended_metrics(extended_timeseries, basis_summary)

        assert len(result.aggregation_config) == 28

        # Basis config preserved
        assert result.aggregation_config["temp_min_c"] == "min"
        assert result.aggregation_config["precip_sum_mm"] == "sum"

        # Extended config added
        assert result.aggregation_config["dewpoint_avg_c"] == "avg"
        assert result.aggregation_config["pressure_avg_hpa"] == "avg"
        assert result.aggregation_config["wind_chill_min_c"] == "min"
        assert result.aggregation_config["snow_depth_cm"] == "max"
        assert result.aggregation_config["freezing_level_m"] == "min"  # #3902
        assert result.aggregation_config["pop_max_pct"] == "max"
        assert result.aggregation_config["cape_max_jkg"] == "max"
        # Issue #1592 F003: ohne diesen Eintrag faellt die Modell-Herkunft
        # bei der Etappen-Aggregation (aggregate_stage()) stillschweigend
        # heraus -- ein reiner Zaehltest waere hier blind fuer "falscher
        # Schluessel drin, cape_model_id fehlt trotzdem".
        assert result.aggregation_config["cape_model_id"] == "agreement"


class TestWeatherMetricsServiceExtendedOptional:
    """Test extended metrics with optional/missing data."""

    @pytest.fixture
    def service(self):
        return WeatherMetricsService()

    @pytest.fixture
    def basis_summary(self):
        return SegmentWeatherSummary(
            temp_min_c=10.0,
            temp_max_c=20.0,
            temp_avg_c=15.0,
            aggregation_config={"temp_min_c": "min"},
        )

    def test_extended_no_winter_fields(self, service, basis_summary):
        """
        GIVEN: Timeseries WITHOUT snow_depth or freezing_level
        WHEN: compute_extended_metrics(timeseries, basis_summary)
        THEN: Snow/freezing fields = None, other extended metrics computed
        """
        meta = ForecastMeta(
            provider=Provider.OPENMETEO,
            model="test",
            run=datetime.now(timezone.utc),
            grid_res_km=1.0,
            interp="test",
        )

        data = [
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 10, 0, tzinfo=timezone.utc),
                t2m_c=15.0,
                dewpoint_c=8.0,
                pressure_msl_hpa=1015.0,
                wind_chill_c=-2.0,
                # No snow_depth_cm
                # No freezing_level_m
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 11, 0, tzinfo=timezone.utc),
                t2m_c=18.0,
                dewpoint_c=10.0,
                pressure_msl_hpa=1016.0,
                wind_chill_c=-1.0,
            ),
        ]

        timeseries = NormalizedTimeseries(meta=meta, data=data)
        result = service.compute_extended_metrics(timeseries, basis_summary)

        # Core extended metrics computed
        assert result.dewpoint_avg_c == 9.0  # (8+10)/2
        assert result.pressure_avg_hpa == 1015.5  # (1015+1016)/2
        assert result.wind_chill_min_c == -2.0

        # Winter fields None
        assert result.snow_depth_cm is None
        assert result.freezing_level_m is None

    def test_extended_all_none(self, service, basis_summary):
        """
        GIVEN: Timeseries with NO extended fields available
        WHEN: compute_extended_metrics(timeseries, basis_summary)
        THEN: All extended metrics = None, basis metrics preserved
        """
        meta = ForecastMeta(
            provider=Provider.GEOSPHERE,
            model="test",
            run=datetime.now(timezone.utc),
            grid_res_km=1.0,
            interp="test",
        )

        data = [
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 10, 0, tzinfo=timezone.utc),
                t2m_c=15.0,
                # No extended fields
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 11, 0, tzinfo=timezone.utc),
                t2m_c=18.0,
            ),
        ]

        timeseries = NormalizedTimeseries(meta=meta, data=data)
        result = service.compute_extended_metrics(timeseries, basis_summary)

        # All extended metrics None
        assert result.dewpoint_avg_c is None
        assert result.pressure_avg_hpa is None
        assert result.wind_chill_min_c is None
        assert result.snow_depth_cm is None
        assert result.freezing_level_m is None

        # Basis metrics preserved
        assert result.temp_min_c == 10.0
        assert result.temp_max_c == 20.0

    def test_extended_sparse_data(self, service, basis_summary):
        """
        GIVEN: Timeseries with 50% None values for extended fields
        WHEN: compute_extended_metrics(timeseries, basis_summary)
        THEN: Metrics computed from available values only
        """
        meta = ForecastMeta(
            provider=Provider.GEOSPHERE,
            model="test",
            run=datetime.now(timezone.utc),
            grid_res_km=1.0,
            interp="test",
        )

        data = [
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 10, 0, tzinfo=timezone.utc),
                dewpoint_c=5.0,
                pressure_msl_hpa=None,
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 11, 0, tzinfo=timezone.utc),
                dewpoint_c=None,
                pressure_msl_hpa=1015.0,
            ),
            ForecastDataPoint(
                ts=datetime(2026, 2, 1, 12, 0, tzinfo=timezone.utc),
                dewpoint_c=11.0,
                pressure_msl_hpa=1017.0,
            ),
        ]

        timeseries = NormalizedTimeseries(meta=meta, data=data)
        result = service.compute_extended_metrics(timeseries, basis_summary)

        # Computed from available values only
        assert result.dewpoint_avg_c == 8.0  # (5+11)/2
        assert result.pressure_avg_hpa == 1016.0  # (1015+1017)/2
