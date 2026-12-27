"""
TDD tests for weather_emoji_dni spec.
SPEC: docs/specs/modules/weather_emoji_dni.md v1.0
"""
# #4077: Emoji-Kette und WMO-Tabelle aus weather_metrics nach
# metric_format.wetter_emoji / metric_catalog.WMO_EMOJI; die Einzelstufen
# laufen ueber die Kette (Nacht: is_day=0, DNI: is_day=1, Wolken: Rueckfall).
from app.metric_catalog import WMO_EMOJI
from output.metric_format import wetter_emoji
from services.weather_metrics import _WMO_SEVERITY


class TestGetWeatherEmoji:
    """Test the central wetter_emoji() function priority chain."""

    def test_wmo_rain_overrides_sunny_dni(self):
        assert wetter_emoji(is_day=1, dni_wm2=800, wmo_code=61, cloud_pct=0) == "\U0001f327\ufe0f"

    def test_wmo_snow_overrides_everything(self):
        assert wetter_emoji(is_day=1, dni_wm2=500, wmo_code=71, cloud_pct=10) == "\u2744\ufe0f"

    def test_wmo_thunderstorm(self):
        assert wetter_emoji(is_day=1, dni_wm2=200, wmo_code=95, cloud_pct=80) == "\u26c8\ufe0f"

    def test_wmo_fog(self):
        assert wetter_emoji(is_day=1, dni_wm2=50, wmo_code=45, cloud_pct=100) == "\U0001f32b\ufe0f"

    def test_wmo_drizzle_light(self):
        assert wetter_emoji(is_day=1, dni_wm2=300, wmo_code=51, cloud_pct=60) == "\U0001f326\ufe0f"

    def test_wmo_freezing_rain(self):
        assert wetter_emoji(is_day=0, dni_wm2=0, wmo_code=66, cloud_pct=100) == "\U0001f328\ufe0f"

    def test_wmo_rain_at_night(self):
        assert wetter_emoji(is_day=0, dni_wm2=0, wmo_code=63, cloud_pct=100) == "\U0001f327\ufe0f"

    def test_night_clear(self):
        assert wetter_emoji(is_day=0, dni_wm2=0, wmo_code=0, cloud_pct=10) == "\U0001f319"

    def test_night_partly_cloudy(self):
        assert wetter_emoji(is_day=0, dni_wm2=0, wmo_code=2, cloud_pct=50) == "\U0001f319\u2601\ufe0f"

    def test_night_overcast(self):
        assert wetter_emoji(is_day=0, dni_wm2=0, wmo_code=3, cloud_pct=85) == "\u2601\ufe0f"

    def test_day_full_sun_high_dni(self):
        assert wetter_emoji(is_day=1, dni_wm2=800, wmo_code=0, cloud_pct=100) == "\u2600\ufe0f"

    def test_day_mostly_sunny(self):
        assert wetter_emoji(is_day=1, dni_wm2=400, wmo_code=2, cloud_pct=70) == "\U0001f324\ufe0f"

    def test_day_partly_sunny(self):
        assert wetter_emoji(is_day=1, dni_wm2=150, wmo_code=3, cloud_pct=90) == "\u26c5"

    def test_day_barely_sunny(self):
        assert wetter_emoji(is_day=1, dni_wm2=50, wmo_code=3, cloud_pct=95) == "\U0001f325\ufe0f"

    def test_day_no_sun(self):
        assert wetter_emoji(is_day=1, dni_wm2=0, wmo_code=3, cloud_pct=100) == "\u2601\ufe0f"

    def test_cirrus_scenario_mallorca(self):
        """THE BUG: 100% high clouds but 811 DNI. Must show sun."""
        assert wetter_emoji(is_day=1, dni_wm2=811, wmo_code=3, cloud_pct=97) == "\u2600\ufe0f"

    def test_fallback_clear(self):
        assert wetter_emoji(is_day=1, dni_wm2=None, wmo_code=0, cloud_pct=10) == "\u2600\ufe0f"

    def test_fallback_mostly_clear(self):
        assert wetter_emoji(is_day=1, dni_wm2=None, wmo_code=1, cloud_pct=30) == "\U0001f324\ufe0f"

    def test_fallback_partly_cloudy(self):
        assert wetter_emoji(is_day=1, dni_wm2=None, wmo_code=2, cloud_pct=55) == "\u26c5"

    def test_fallback_mostly_cloudy(self):
        assert wetter_emoji(is_day=1, dni_wm2=None, wmo_code=3, cloud_pct=80) == "\U0001f325\ufe0f"

    def test_fallback_overcast(self):
        assert wetter_emoji(is_day=1, dni_wm2=None, wmo_code=3, cloud_pct=95) == "\u2601\ufe0f"

    def test_fallback_unknown_is_day(self):
        assert wetter_emoji(is_day=None, dni_wm2=None, wmo_code=None, cloud_pct=60) == "\u26c5"

    def test_fallback_everything_none(self):
        assert wetter_emoji(is_day=None, dni_wm2=None, wmo_code=None, cloud_pct=None) == "?"

    def test_wmo_clear_not_in_precip(self):
        assert wetter_emoji(is_day=1, dni_wm2=700, wmo_code=0, cloud_pct=5) == "\u2600\ufe0f"

    def test_wmo_overcast_not_in_precip(self):
        assert wetter_emoji(is_day=1, dni_wm2=600, wmo_code=3, cloud_pct=100) == "\u2600\ufe0f"


class TestDniEmoji:
    def test_boundary_600(self):
        assert wetter_emoji(is_day=1, dni_wm2=600) == "\u2600\ufe0f"
        assert wetter_emoji(is_day=1, dni_wm2=599) == "\U0001f324\ufe0f"

    def test_boundary_300(self):
        assert wetter_emoji(is_day=1, dni_wm2=300) == "\U0001f324\ufe0f"
        assert wetter_emoji(is_day=1, dni_wm2=299) == "\u26c5"

    def test_boundary_120(self):
        assert wetter_emoji(is_day=1, dni_wm2=120) == "\u26c5"
        assert wetter_emoji(is_day=1, dni_wm2=119) == "\U0001f325\ufe0f"

    def test_boundary_zero(self):
        assert wetter_emoji(is_day=1, dni_wm2=1) == "\U0001f325\ufe0f"
        assert wetter_emoji(is_day=1, dni_wm2=0) == "\u2601\ufe0f"


class TestNightEmoji:
    def test_clear_night(self):
        assert wetter_emoji(is_day=0, cloud_pct=0) == "\U0001f319"
        assert wetter_emoji(is_day=0, cloud_pct=39) == "\U0001f319"

    def test_cloudy_night(self):
        assert wetter_emoji(is_day=0, cloud_pct=40) == "\U0001f319\u2601\ufe0f"
        assert wetter_emoji(is_day=0, cloud_pct=79) == "\U0001f319\u2601\ufe0f"

    def test_overcast_night(self):
        assert wetter_emoji(is_day=0, cloud_pct=80) == "\u2601\ufe0f"
        assert wetter_emoji(is_day=0, cloud_pct=100) == "\u2601\ufe0f"

    def test_none_cloud(self):
        assert wetter_emoji(is_day=0, cloud_pct=None) == "\U0001f319"


class TestCloudPctEmoji:
    """Issue #1214 Scheibe 6: kanonische Skala (<=10/30/70/90) statt der
    vormals eigenen weather_metrics-Skala (20/40/70/90) \u2014 vier von fuenf
    Boundary-Werten aendern sich (Spec-Korrektur, s. Changelog Punkt 3)."""

    def test_clear(self):
        assert wetter_emoji(cloud_pct=0) == "\u2600\ufe0f"
        assert wetter_emoji(cloud_pct=19) == "\U0001f324\ufe0f"  # NEU: >10 -> \ud83c\udf24\ufe0f

    def test_mostly_clear(self):
        assert wetter_emoji(cloud_pct=20) == "\U0001f324\ufe0f"
        assert wetter_emoji(cloud_pct=39) == "\u26c5"  # NEU: >30 -> \u26c5

    def test_partly_cloudy(self):
        assert wetter_emoji(cloud_pct=40) == "\u26c5"
        assert wetter_emoji(cloud_pct=69) == "\u26c5"

    def test_mostly_cloudy(self):
        assert wetter_emoji(cloud_pct=70) == "\u26c5"  # NEU: <=70 -> \u26c5
        assert wetter_emoji(cloud_pct=89) == "\U0001f325\ufe0f"

    def test_overcast(self):
        assert wetter_emoji(cloud_pct=90) == "\U0001f325\ufe0f"  # NEU: <=90 -> \ud83c\udf25\ufe0f
        assert wetter_emoji(cloud_pct=100) == "\u2601\ufe0f"

    def test_none(self):
        assert wetter_emoji(cloud_pct=None) == "?"


class TestWmoMappings:
    def test_all_precip_codes_have_emoji(self):
        expected_codes = {45, 48, 51, 53, 55, 56, 57, 61, 63, 65, 66, 67, 71, 73, 75, 77, 80, 81, 82, 85, 86, 95, 96, 99}
        assert set(WMO_EMOJI.keys()) == expected_codes

    def test_severity_ranking_unique(self):
        values = list(_WMO_SEVERITY.values())
        assert len(values) == len(set(values))

    def test_severity_covers_all_precip_codes(self):
        for code in WMO_EMOJI:
            assert code in _WMO_SEVERITY

    def test_clear_codes_not_in_precip(self):
        for code in [0, 1, 2, 3]:
            assert code not in WMO_EMOJI
