"""Gegenprobe #4077 (Teil von #4018): Wort- und Symbolfunktionen nur in metric_format.

SPEC: docs/specs/fast/s6d4b-wortfunktionen.md -- AC-2, AC-3.

Die erwarteten Werte sind die Ausgaben der Altfunktionen aus
services.weather_metrics (format_wind_strength,
format_precip_intensity, format_precip_daily_sum,
format_rain_probability_scale, format_sunshine_scale,
get_weather_emoji samt _night_emoji/_dni_emoji/_cloud_pct_emoji,
WeatherMetricsService.get_weather_symbol), einmal am Bestand vor dem Umbau
ermittelt und hier FEST eingetragen. Sie laufen gegen die neuen Wege
metric_format.wort / wetter_emoji / wetter_symbol; die Altnamen
duerfen in weather_metrics nicht mehr existieren.
"""
from __future__ import annotations

import pytest

from output import metric_format
from services import weather_metrics

#: (Skala, Wert, DE, EN) -- Bandgrenzen je Skala, None und Null.
WORT_FAELLE = [
    ("wind_strength", None, '–', '–'),
    ("wind_strength", 0, 'schwach', 'weak'),
    ("wind_strength", 9.9, 'schwach', 'weak'),
    ("wind_strength", 10, 'mäßig', 'moderate'),
    ("wind_strength", 24.9, 'mäßig', 'moderate'),
    ("wind_strength", 25, 'stark', 'strong'),
    ("wind_strength", 39.9, 'stark', 'strong'),
    ("wind_strength", 40, 'sehr stark', 'very strong'),
    ("wind_strength", 120, 'sehr stark', 'very strong'),
    ("precip_intensity", None, 'trocken', 'dry'),
    ("precip_intensity", 0, 'trocken', 'dry'),
    ("precip_intensity", 0.1, 'leicht', 'light'),
    ("precip_intensity", 2, 'leicht', 'light'),
    ("precip_intensity", 2.1, 'mäßig', 'moderate'),
    ("precip_intensity", 10, 'mäßig', 'moderate'),
    ("precip_intensity", 10.1, 'stark', 'heavy'),
    ("precip_intensity", 50, 'stark', 'heavy'),
    ("precip_daily_sum", None, 'trocken', 'dry'),
    ("precip_daily_sum", 0, 'trocken', 'dry'),
    ("precip_daily_sum", 0.1, 'leicht', 'light'),
    ("precip_daily_sum", 5, 'leicht', 'light'),
    ("precip_daily_sum", 5.1, 'mäßig', 'moderate'),
    ("precip_daily_sum", 20, 'mäßig', 'moderate'),
    ("precip_daily_sum", 20.1, 'stark', 'heavy'),
    ("precip_daily_sum", 80, 'stark', 'heavy'),
    ("rain_probability", None, '–', '–'),
    ("rain_probability", 0, 'unwahrscheinlich', 'unlikely'),
    ("rain_probability", 24.9, 'unwahrscheinlich', 'unlikely'),
    ("rain_probability", 25, 'möglich', 'possible'),
    ("rain_probability", 49.9, 'möglich', 'possible'),
    ("rain_probability", 50, 'wahrscheinlich', 'likely'),
    ("rain_probability", 74.9, 'wahrscheinlich', 'likely'),
    ("rain_probability", 75, 'sehr wahrscheinlich', 'very likely'),
    ("rain_probability", 100, 'sehr wahrscheinlich', 'very likely'),
    ("sunshine", None, '–', '–'),
    ("sunshine", 0, 'trübe', 'overcast'),
    ("sunshine", 1.9, 'trübe', 'overcast'),
    ("sunshine", 2, 'wechselhaft', 'changeable'),
    ("sunshine", 4.9, 'wechselhaft', 'changeable'),
    ("sunshine", 5, 'freundlich', 'fair'),
    ("sunshine", 7.9, 'freundlich', 'fair'),
    ("sunshine", 8, 'sonnig', 'sunny'),
    ("sunshine", 14, 'sonnig', 'sunny'),
]

#: (Argumente, Emoji) -- Nacht, DNI, Wolken-Rueckfall, jeder WMO-Code der
#: Tabelle bei Tag und Nacht, Codes ausserhalb der Tabelle, gar nichts.
EMOJI_FAELLE = [
    ({'is_day': 0, 'cloud_pct': None}, '🌙'),
    ({'is_day': 0, 'cloud_pct': 0}, '🌙'),
    ({'is_day': 0, 'cloud_pct': 39}, '🌙'),
    ({'is_day': 0, 'cloud_pct': 40}, '🌙☁️'),
    ({'is_day': 0, 'cloud_pct': 79}, '🌙☁️'),
    ({'is_day': 0, 'cloud_pct': 80}, '☁️'),
    ({'is_day': 0, 'cloud_pct': 100}, '☁️'),
    ({'is_day': 1, 'dni_wm2': 0, 'cloud_pct': 100}, '☁️'),
    ({'is_day': 1, 'dni_wm2': 0.1, 'cloud_pct': 100}, '🌥️'),
    ({'is_day': 1, 'dni_wm2': 119, 'cloud_pct': 100}, '🌥️'),
    ({'is_day': 1, 'dni_wm2': 120, 'cloud_pct': 100}, '⛅'),
    ({'is_day': 1, 'dni_wm2': 299, 'cloud_pct': 100}, '⛅'),
    ({'is_day': 1, 'dni_wm2': 300, 'cloud_pct': 100}, '🌤️'),
    ({'is_day': 1, 'dni_wm2': 599, 'cloud_pct': 100}, '🌤️'),
    ({'is_day': 1, 'dni_wm2': 600, 'cloud_pct': 100}, '☀️'),
    ({'is_day': 1, 'dni_wm2': 1000, 'cloud_pct': 100}, '☀️'),
    ({'is_day': None, 'dni_wm2': 800, 'cloud_pct': None}, '?'),
    ({'is_day': 1, 'dni_wm2': None, 'cloud_pct': None}, '?'),
    ({'is_day': None, 'dni_wm2': 800, 'cloud_pct': 0}, '☀️'),
    ({'is_day': 1, 'dni_wm2': None, 'cloud_pct': 0}, '☀️'),
    ({'is_day': None, 'dni_wm2': 800, 'cloud_pct': 10}, '☀️'),
    ({'is_day': 1, 'dni_wm2': None, 'cloud_pct': 10}, '☀️'),
    ({'is_day': None, 'dni_wm2': 800, 'cloud_pct': 11}, '🌤️'),
    ({'is_day': 1, 'dni_wm2': None, 'cloud_pct': 11}, '🌤️'),
    ({'is_day': None, 'dni_wm2': 800, 'cloud_pct': 30}, '🌤️'),
    ({'is_day': 1, 'dni_wm2': None, 'cloud_pct': 30}, '🌤️'),
    ({'is_day': None, 'dni_wm2': 800, 'cloud_pct': 31}, '⛅'),
    ({'is_day': 1, 'dni_wm2': None, 'cloud_pct': 31}, '⛅'),
    ({'is_day': None, 'dni_wm2': 800, 'cloud_pct': 70}, '⛅'),
    ({'is_day': 1, 'dni_wm2': None, 'cloud_pct': 70}, '⛅'),
    ({'is_day': None, 'dni_wm2': 800, 'cloud_pct': 71}, '🌥️'),
    ({'is_day': 1, 'dni_wm2': None, 'cloud_pct': 71}, '🌥️'),
    ({'is_day': None, 'dni_wm2': 800, 'cloud_pct': 90}, '🌥️'),
    ({'is_day': 1, 'dni_wm2': None, 'cloud_pct': 90}, '🌥️'),
    ({'is_day': None, 'dni_wm2': 800, 'cloud_pct': 91}, '☁️'),
    ({'is_day': 1, 'dni_wm2': None, 'cloud_pct': 91}, '☁️'),
    ({'is_day': None, 'dni_wm2': 800, 'cloud_pct': 100}, '☁️'),
    ({'is_day': 1, 'dni_wm2': None, 'cloud_pct': 100}, '☁️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 0, 'cloud_pct': 0}, '☀️'),
    ({'is_day': 0, 'wmo_code': 0, 'cloud_pct': 100}, '☁️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 1, 'cloud_pct': 0}, '☀️'),
    ({'is_day': 0, 'wmo_code': 1, 'cloud_pct': 100}, '☁️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 2, 'cloud_pct': 0}, '☀️'),
    ({'is_day': 0, 'wmo_code': 2, 'cloud_pct': 100}, '☁️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 3, 'cloud_pct': 0}, '☀️'),
    ({'is_day': 0, 'wmo_code': 3, 'cloud_pct': 100}, '☁️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 45, 'cloud_pct': 0}, '🌫️'),
    ({'is_day': 0, 'wmo_code': 45, 'cloud_pct': 100}, '🌫️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 48, 'cloud_pct': 0}, '🌫️'),
    ({'is_day': 0, 'wmo_code': 48, 'cloud_pct': 100}, '🌫️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 51, 'cloud_pct': 0}, '🌦️'),
    ({'is_day': 0, 'wmo_code': 51, 'cloud_pct': 100}, '🌦️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 53, 'cloud_pct': 0}, '🌦️'),
    ({'is_day': 0, 'wmo_code': 53, 'cloud_pct': 100}, '🌦️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 55, 'cloud_pct': 0}, '🌧️'),
    ({'is_day': 0, 'wmo_code': 55, 'cloud_pct': 100}, '🌧️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 56, 'cloud_pct': 0}, '🌧️'),
    ({'is_day': 0, 'wmo_code': 56, 'cloud_pct': 100}, '🌧️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 57, 'cloud_pct': 0}, '🌧️'),
    ({'is_day': 0, 'wmo_code': 57, 'cloud_pct': 100}, '🌧️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 61, 'cloud_pct': 0}, '🌧️'),
    ({'is_day': 0, 'wmo_code': 61, 'cloud_pct': 100}, '🌧️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 63, 'cloud_pct': 0}, '🌧️'),
    ({'is_day': 0, 'wmo_code': 63, 'cloud_pct': 100}, '🌧️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 65, 'cloud_pct': 0}, '🌧️'),
    ({'is_day': 0, 'wmo_code': 65, 'cloud_pct': 100}, '🌧️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 66, 'cloud_pct': 0}, '🌨️'),
    ({'is_day': 0, 'wmo_code': 66, 'cloud_pct': 100}, '🌨️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 67, 'cloud_pct': 0}, '🌨️'),
    ({'is_day': 0, 'wmo_code': 67, 'cloud_pct': 100}, '🌨️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 71, 'cloud_pct': 0}, '❄️'),
    ({'is_day': 0, 'wmo_code': 71, 'cloud_pct': 100}, '❄️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 73, 'cloud_pct': 0}, '❄️'),
    ({'is_day': 0, 'wmo_code': 73, 'cloud_pct': 100}, '❄️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 75, 'cloud_pct': 0}, '❄️'),
    ({'is_day': 0, 'wmo_code': 75, 'cloud_pct': 100}, '❄️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 77, 'cloud_pct': 0}, '❄️'),
    ({'is_day': 0, 'wmo_code': 77, 'cloud_pct': 100}, '❄️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 80, 'cloud_pct': 0}, '🌦️'),
    ({'is_day': 0, 'wmo_code': 80, 'cloud_pct': 100}, '🌦️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 81, 'cloud_pct': 0}, '🌧️'),
    ({'is_day': 0, 'wmo_code': 81, 'cloud_pct': 100}, '🌧️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 82, 'cloud_pct': 0}, '🌧️'),
    ({'is_day': 0, 'wmo_code': 82, 'cloud_pct': 100}, '🌧️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 85, 'cloud_pct': 0}, '🌨️'),
    ({'is_day': 0, 'wmo_code': 85, 'cloud_pct': 100}, '🌨️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 86, 'cloud_pct': 0}, '🌨️'),
    ({'is_day': 0, 'wmo_code': 86, 'cloud_pct': 100}, '🌨️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 95, 'cloud_pct': 0}, '⛈️'),
    ({'is_day': 0, 'wmo_code': 95, 'cloud_pct': 100}, '⛈️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 96, 'cloud_pct': 0}, '⛈️'),
    ({'is_day': 0, 'wmo_code': 96, 'cloud_pct': 100}, '⛈️'),
    ({'is_day': 1, 'dni_wm2': 800, 'wmo_code': 99, 'cloud_pct': 0}, '⛈️'),
    ({'is_day': 0, 'wmo_code': 99, 'cloud_pct': 100}, '⛈️'),
    ({}, '?'),
]

#: (Wolken %, Niederschlag mm, Temperatur C, Symbol) des Altwegs (compare.py).
SYMBOL_FAELLE = [
    (None, None, None, '?'),
    (None, 0.5, -5, '?'),
    (None, 0.6, None, '🌧️'),
    (None, 0.6, 0, '🌧️'),
    (None, 0.6, -0.1, '❄️'),
    (0, None, None, '☀️'),
    (0, 0.5, -5, '☀️'),
    (0, 0.6, None, '🌧️'),
    (0, 0.6, 0, '🌧️'),
    (0, 0.6, -0.1, '❄️'),
    (19, None, None, '☀️'),
    (19, 0.5, -5, '☀️'),
    (19, 0.6, None, '🌧️'),
    (19, 0.6, 0, '🌧️'),
    (19, 0.6, -0.1, '❄️'),
    (20, None, None, '⛅'),
    (20, 0.5, -5, '⛅'),
    (20, 0.6, None, '🌧️'),
    (20, 0.6, 0, '🌧️'),
    (20, 0.6, -0.1, '❄️'),
    (49, None, None, '⛅'),
    (49, 0.5, -5, '⛅'),
    (49, 0.6, None, '🌧️'),
    (49, 0.6, 0, '🌧️'),
    (49, 0.6, -0.1, '❄️'),
    (50, None, None, '🌥️'),
    (50, 0.5, -5, '🌥️'),
    (50, 0.6, None, '🌧️'),
    (50, 0.6, 0, '🌧️'),
    (50, 0.6, -0.1, '❄️'),
    (79, None, None, '🌥️'),
    (79, 0.5, -5, '🌥️'),
    (79, 0.6, None, '🌧️'),
    (79, 0.6, 0, '🌧️'),
    (79, 0.6, -0.1, '❄️'),
    (80, None, None, '☁️'),
    (80, 0.5, -5, '☁️'),
    (80, 0.6, None, '🌧️'),
    (80, 0.6, 0, '🌧️'),
    (80, 0.6, -0.1, '❄️'),
    (100, None, None, '☁️'),
    (100, 0.5, -5, '☁️'),
    (100, 0.6, None, '🌧️'),
    (100, 0.6, 0, '🌧️'),
    (100, 0.6, -0.1, '❄️'),
]

ALTNAMEN = (
    "get_weather_emoji", "_night_emoji", "_dni_emoji", "_cloud_pct_emoji",
    "format_wind_strength", "format_precip_intensity", "format_precip_daily_sum",
    "format_rain_probability_scale", "format_sunshine_scale",
)


@pytest.mark.parametrize("skala,wert,de,en", WORT_FAELLE)
def test_wort_liefert_die_woerter_der_altfunktionen(skala, wert, de, en):
    """AC-2: GIVEN ein Wert an einer Bandgrenze WHEN wort ihn in seiner
    Skala ausgibt THEN genau das Wort der bisherigen Funktion, DE und EN."""
    assert metric_format.wort(skala, wert, "de") == de
    assert metric_format.wort(skala, wert, "en") == en


def test_wort_ohne_sprache_ist_deutsch():
    """AC-2: Standardsprache bleibt Deutsch wie bei den Altfunktionen."""
    assert metric_format.wort("sunshine", 8) == "sonnig"
    assert metric_format.wort("wind_strength", 40) == "sehr stark"


@pytest.mark.parametrize("argumente,erwartet", EMOJI_FAELLE)
def test_wetter_emoji_liefert_das_emoji_der_altfunktion(argumente, erwartet):
    """AC-2: GIVEN Tag/Nacht, DNI, Wolken, WMO-Code WHEN wetter_emoji
    THEN dasselbe Emoji wie get_weather_emoji (Kette WMO > Nacht > DNI > Wolken)."""
    assert metric_format.wetter_emoji(**argumente) == erwartet


@pytest.mark.parametrize("wolken,niederschlag,temp,erwartet", SYMBOL_FAELLE)
def test_wetter_symbol_liefert_das_symbol_des_altwegs(wolken, niederschlag, temp, erwartet):
    """AC-2: wetter_symbol ersetzt WeatherMetricsService.get_weather_symbol."""
    assert metric_format.wetter_symbol(wolken, niederschlag, temp) == erwartet


def test_sonnenskala_ist_daten_im_katalog():
    """AC-2: die Sonnen-Wortskala steht als Skala sunshine in
    metric_catalog.WORTSKALEN (Grenzen 2/5/8 h als Daten)."""
    from app.metric_catalog import WORTSKALEN

    skala = WORTSKALEN["sunshine"]
    assert [g for g, _ in skala.stufen] == [2, 5, 8, None]


@pytest.mark.parametrize("name", ALTNAMEN)
def test_altfunktion_ist_aus_weather_metrics_entfernt(name):
    """AC-3: GIVEN ein Aufrufer WHEN er die Altfunktion aus weather_metrics
    importieren will THEN existiert sie dort nicht mehr (kein Durchreicher)."""
    with pytest.raises(ImportError):
        exec(f"from services.weather_metrics import {name}", {})


def test_get_weather_symbol_ist_aus_dem_service_entfernt():
    """AC-3: WeatherMetricsService.get_weather_symbol gibt es nicht mehr."""
    assert not hasattr(weather_metrics.WeatherMetricsService, "get_weather_symbol")


def test_wmo_tabelle_liegt_nicht_mehr_in_weather_metrics():
    """AC-3: die WMO-Emoji-Tabelle wandert mit wetter_emoji mit."""
    assert not hasattr(weather_metrics, "_WMO_PRECIP_EMOJI")
