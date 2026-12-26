#!/usr/bin/env python3
"""Handregister der Metrik-Fakten fuer die Mail-Pruefer (Issue #4015, Teil von
#3825; ADR-0127 Nr. 5, Grundsatz T6).

``_soll_aus_konfiguration.py`` und ``email_spec_validator.py`` bilden ihr Soll
aus diesen Literalen statt aus dem Produkt (``app.*``, ``output.*``): eine
Katalogaenderung im Produkt zieht das Soll nicht mehr mit. Dass das Register
nicht still vom Produkt abweicht, bewacht ``tests/test_soll_register_drift.py``
(Vertrag der Namen im Docstring dort). Schlaegt der Waechter an: Produkt bewusst
geaendert -> Register nachziehen; sonst ist das Produkt falsch.

Nur die Felder, die die Pruefer lesen. Bezeichnungen und Auswertungs-Woerter
stehen wie im Produkt (``label_de``/``label_en``, ``_AGGREGATION_LABELS_DE/EN``)
als de/en-Paare; die Sprache waehlt ``lang`` mit demselben Rueckfall.
"""
from __future__ import annotations

from typing import NamedTuple

#: Metriken in Register-Folge (``app.metric_catalog._METRICS``).
METRIKEN = (
    {'id': 'temperature', 'col_label': 'Temp', 'selectable': True, 'trip_default_rank': 1,
     'default_format_mode': 'raw', 'format_modes': ('raw',)},
    {'id': 'temperature_cold', 'col_label': 'TmpMin', 'selectable': False, 'trip_default_rank': None,
     'default_format_mode': 'raw', 'format_modes': ('raw',)},
    {'id': 'temperature_night', 'col_label': 'Night', 'selectable': True, 'trip_default_rank': None,
     'default_format_mode': 'raw', 'format_modes': ('raw',)},
    {'id': 'temperature_day_low', 'col_label': 'DayMin', 'selectable': True, 'trip_default_rank': 8,
     'default_format_mode': 'raw', 'format_modes': ('raw',)},
    {'id': 'temperature_day_high', 'col_label': 'DayMax', 'selectable': True, 'trip_default_rank': 9,
     'default_format_mode': 'raw', 'format_modes': ('raw',)},
    {'id': 'wind_chill', 'col_label': 'Feels', 'selectable': True, 'trip_default_rank': None,
     'default_format_mode': 'raw', 'format_modes': ('raw',)},
    {'id': 'wind_chill_night', 'col_label': 'NightF', 'selectable': True, 'trip_default_rank': None,
     'default_format_mode': 'raw', 'format_modes': ('raw',)},
    {'id': 'wind_chill_day_low', 'col_label': 'DayMinF', 'selectable': True, 'trip_default_rank': None,
     'default_format_mode': 'raw', 'format_modes': ('raw',)},
    {'id': 'wind_chill_day_high', 'col_label': 'DayMaxF', 'selectable': True, 'trip_default_rank': None,
     'default_format_mode': 'raw', 'format_modes': ('raw',)},
    {'id': 'humidity', 'col_label': 'Humid', 'selectable': True, 'trip_default_rank': None,
     'default_format_mode': 'raw', 'format_modes': ('raw',)},
    {'id': 'dewpoint', 'col_label': 'Dew', 'selectable': True, 'trip_default_rank': None,
     'default_format_mode': 'raw', 'format_modes': ('raw',)},
    {'id': 'wind', 'col_label': 'Wind', 'selectable': True, 'trip_default_rank': 2,
     'default_format_mode': 'raw', 'format_modes': ('raw', 'simplified')},
    {'id': 'gust', 'col_label': 'Gust', 'selectable': True, 'trip_default_rank': 3,
     'default_format_mode': 'raw', 'format_modes': ('raw', 'simplified')},
    {'id': 'wind_direction', 'col_label': 'WDir', 'selectable': True, 'trip_default_rank': None,
     'default_format_mode': 'scale', 'format_modes': ('raw', 'scale')},
    {'id': 'precipitation', 'col_label': 'Rain', 'selectable': True, 'trip_default_rank': 4,
     'default_format_mode': 'raw', 'format_modes': ('raw', 'simplified')},
    {'id': 'rain_probability', 'col_label': 'Rain%', 'selectable': True, 'trip_default_rank': None,
     'default_format_mode': 'raw', 'format_modes': ('raw', 'simplified')},
    {'id': 'confidence', 'col_label': 'Conf', 'selectable': False, 'trip_default_rank': None,
     'default_format_mode': 'raw', 'format_modes': ('raw',)},
    {'id': 'thunder', 'col_label': 'Thdr', 'selectable': True, 'trip_default_rank': 5,
     'default_format_mode': 'symbol', 'format_modes': ('raw', 'symbol')},
    {'id': 'cape', 'col_label': 'CAPE', 'selectable': False, 'trip_default_rank': None,
     'default_format_mode': 'symbol', 'format_modes': ('raw', 'symbol')},
    {'id': 'snowfall_limit', 'col_label': 'SnowL', 'selectable': True, 'trip_default_rank': None,
     'default_format_mode': 'raw', 'format_modes': ('raw',)},
    {'id': 'precip_type', 'col_label': 'PType', 'selectable': True, 'trip_default_rank': None,
     'default_format_mode': 'raw', 'format_modes': ('raw',)},
    {'id': 'cloud_total', 'col_label': 'Cloud', 'selectable': True, 'trip_default_rank': None,
     'default_format_mode': 'symbol', 'format_modes': ('raw', 'symbol')},
    {'id': 'cloud_low', 'col_label': 'CldLow', 'selectable': True, 'trip_default_rank': None,
     'default_format_mode': 'symbol', 'format_modes': ('raw', 'symbol')},
    {'id': 'cloud_mid', 'col_label': 'CldMid', 'selectable': True, 'trip_default_rank': None,
     'default_format_mode': 'symbol', 'format_modes': ('raw', 'symbol')},
    {'id': 'cloud_high', 'col_label': 'CldHi', 'selectable': True, 'trip_default_rank': None,
     'default_format_mode': 'symbol', 'format_modes': ('raw', 'symbol')},
    {'id': 'visibility', 'col_label': 'Visib', 'selectable': True, 'trip_default_rank': 7,
     'default_format_mode': 'raw', 'format_modes': ('raw',)},
    {'id': 'sunshine', 'col_label': 'Sun', 'selectable': True, 'trip_default_rank': None,
     'default_format_mode': 'symbol', 'format_modes': ('raw', 'symbol')},
    {'id': 'uv_index', 'col_label': 'UV', 'selectable': True, 'trip_default_rank': None,
     'default_format_mode': 'raw', 'format_modes': ('raw',)},
    {'id': 'pressure', 'col_label': 'Press', 'selectable': True, 'trip_default_rank': None,
     'default_format_mode': 'raw', 'format_modes': ('raw',)},
    {'id': 'freezing_level', 'col_label': '0°Line', 'selectable': True, 'trip_default_rank': 6,
     'default_format_mode': 'raw', 'format_modes': ('raw',)},
    {'id': 'snow_depth', 'col_label': 'SnowH', 'selectable': True, 'trip_default_rank': None,
     'default_format_mode': 'raw', 'format_modes': ('raw',)},
    {'id': 'fresh_snow', 'col_label': 'NewSn', 'selectable': True, 'trip_default_rank': None,
     'default_format_mode': 'raw', 'format_modes': ('raw',)},
)

#: Anzeigename je Groesse als (de, en) -- wie ``label_de``/``label_en`` im Produkt.
_BEZEICHNUNG = {
    'temperature': ('Temperatur', 'Temperature'),
    'temperature_cold': ('Tiefsttemperatur-Alarm', 'Low temperature alert'),
    'temperature_night': ('Tiefsttemperatur Nacht', 'Night low'),
    'temperature_day_low': ('Tages-Tiefsttemperatur', 'Daytime low'),
    'temperature_day_high': ('Tages-Höchsttemperatur', 'Daytime high'),
    'wind_chill': ('Gefühlte Temperatur', 'Feels-like temperature'),
    'wind_chill_night': ('Gefühlte Tiefsttemperatur Nacht', 'Feels-like night low'),
    'wind_chill_day_low': ('Gefühlte Tages-Tiefsttemperatur', 'Feels-like daytime low'),
    'wind_chill_day_high': ('Gefühlte Tages-Höchsttemperatur', 'Feels-like daytime high'),
    'humidity': ('Luftfeuchte', 'Humidity'),
    'dewpoint': ('Taupunkt', 'Dew point'),
    'wind': ('Wind', 'Wind'),
    'gust': ('Böen', 'Wind gusts'),
    'wind_direction': ('Windrichtung', 'Wind direction'),
    'precipitation': ('Niederschlag', 'Precipitation'),
    'rain_probability': ('Regenwahrscheinlichkeit', 'Rain probability'),
    'confidence': ('Sicherheit', 'Confidence'),
    'thunder': ('Gewitter', 'Thunderstorm'),
    'cape': ('Gewitterenergie (CAPE)', 'Thunderstorm energy (CAPE)'),
    'snowfall_limit': ('Schneefallgrenze', 'Snow line'),
    'precip_type': ('Niederschlagsart', 'Precipitation type'),
    'cloud_total': ('Bewölkung', 'Cloud cover'),
    'cloud_low': ('Tiefe Wolken', 'Low clouds'),
    'cloud_mid': ('Mittelhohe Wolken', 'Mid-level clouds'),
    'cloud_high': ('Hohe Wolken', 'High clouds'),
    'visibility': ('Sichtweite', 'Visibility'),
    'sunshine': ('Sonnenstunden', 'Sunshine hours'),
    'uv_index': ('UV-Index', 'UV index'),
    'pressure': ('Luftdruck', 'Air pressure'),
    'freezing_level': ('Nullgradgrenze', 'Freezing level'),
    'snow_depth': ('Schneehöhe', 'Snow depth'),
    'fresh_snow': ('Neuschnee', 'Fresh snow'),
}

#: Beschriftung der Auswertungen je Sprache (``_AGGREGATION_LABELS_DE/EN``).
_AUSWERTUNG_WORT = {
    'de': {'min': 'Minimum', 'max': 'Maximum', 'avg': 'Mittel', 'sum': 'Summe'},
    'en': {'min': 'Minimum', 'max': 'Maximum', 'avg': 'Average', 'sum': 'Total'},
}

_VIER_STELLEN = frozenset({'email', 'hourly', 'outlook', 'telegram'})
#: Stellen mit zwei Formen je Groesse (``STELLEN_ZWEI_FORMEN``).
ZWEI_FORMEN_STELLEN = {
    'wind': _VIER_STELLEN,
    'gust': _VIER_STELLEN,
    'precipitation': _VIER_STELLEN,
    'rain_probability': _VIER_STELLEN,
    'cloud_total': _VIER_STELLEN,
    'cloud_low': _VIER_STELLEN,
    'cloud_mid': _VIER_STELLEN,
    'cloud_high': _VIER_STELLEN,
    'sunshine': frozenset({'email', 'outlook', 'telegram'}),
    'wind_direction': frozenset({'email', 'outlook', 'telegram'}),
    'thunder': frozenset({'email'}),
}

#: Reines Merge-Signal im Stundenverlauf (``HOURLY_MERGE_ONLY_METRIC_IDS``).
STUNDEN_NUR_VERSCHMELZEN = frozenset({'wind_direction'})

#: Im Stundenverlauf angebotene Groessen (``hourly_selectable_metric_ids``).
STUNDEN_WAEHLBAR = (
    'temperature', 'wind_chill', 'humidity', 'dewpoint', 'wind', 'gust', 'wind_direction',
    'precipitation', 'rain_probability', 'thunder', 'snowfall_limit', 'precip_type',
    'cloud_total', 'cloud_low', 'cloud_mid', 'cloud_high', 'visibility', 'uv_index',
    'pressure', 'freezing_level', 'snow_depth', 'fresh_snow',
)

#: Vorgabemenge des Orte-Stundenverlaufs (``HOURLY_DEFAULT_METRIC_IDS``), in dieser Folge (#4016).
STUNDEN_VORGABE = (
    'temperature', 'wind_chill', 'wind', 'gust', 'precipitation', 'uv_index', 'thunder',
    'rain_probability', 'visibility',
)

#: Feste Ausblick-Spalten eines nie eingestellten Orte-Abos
#: (``email.helpers.OUTLOOK_FIXED_METRIC_IDS``), in dieser Folge (#4016).
AUSBLICK_FEST = ('temperature', 'precipitation', 'rain_probability', 'wind', 'gust', 'thunder')

#: Groessen, die die Trip-E-Mail ohne Einstellung Einfach zeigt
#: (``app.metric_catalog.AMPEL_METRIC_IDS``, #4016).
TRIP_EMAIL_AMPEL = frozenset({'gust', 'precipitation', 'rain_probability', 'wind'})

#: Primaer-Plaetze der Kachelfolge (``_PRIMARY_SLOTS``).
PRIMAER_PLAETZE = 5

#: Platz-Prioritaet je Groesse (``METRIC_PRIORITY``).
METRIK_PRIORITAET = {
    'temperature': 95, 'wind': 90, 'gust': 88, 'rain_probability': 85, 'precipitation': 78,
    'wind_chill': 70, 'cloud_total': 65, 'thunder': 60, 'fresh_snow': 55, 'visibility': 55,
    'freezing_level': 50, 'uv_index': 45, 'wind_direction': 40, 'snow_depth': 35,
    'precip_type': 35, 'snowfall_limit': 35, 'cloud_low': 30, 'humidity': 25, 'sunshine': 25,
    'dewpoint': 20, 'pressure': 18, 'cape': 15, 'cloud_mid': 12, 'cloud_high': 10,
    'confidence': 8,
}

#: Tagesauswertungen der Orte (``COMPARE_METRIC_CATALOG``), Katalogfolge.
VERGLEICH_KATALOG = (
    {'key': 'snow_depth_cm', 'metric_id': 'snow_depth', 'aggregation': 'max'},
    {'key': 'snow_new_sum_cm', 'metric_id': 'fresh_snow', 'aggregation': 'sum'},
    {'key': 'sunny_hours_h', 'metric_id': 'sunshine', 'aggregation': 'sum'},
    {'key': 'wind_max_kmh', 'metric_id': 'wind', 'aggregation': 'max'},
    {'key': 'cloud_avg_pct', 'metric_id': 'cloud_total', 'aggregation': 'avg'},
    {'key': 'visibility_min_m', 'metric_id': 'visibility', 'aggregation': 'min'},
    {'key': 'precip_sum_mm', 'metric_id': 'precipitation', 'aggregation': 'sum'},
    {'key': 'uv_index_max', 'metric_id': 'uv_index', 'aggregation': 'max'},
    {'key': 'temp_max_c', 'metric_id': 'temperature', 'aggregation': 'max'},
    {'key': 'thunder_level_max', 'metric_id': 'thunder', 'aggregation': 'max'},
    {'key': 'temp_min_c', 'metric_id': 'temperature', 'aggregation': 'min'},
    {'key': 'gust_max_kmh', 'metric_id': 'gust', 'aggregation': 'max'},
    {'key': 'cape_max_jkg', 'metric_id': 'cape', 'aggregation': 'max'},
    {'key': 'freezing_level_m', 'metric_id': 'freezing_level', 'aggregation': 'min'},
    {'key': 'pop_max_pct', 'metric_id': 'rain_probability', 'aggregation': 'max'},
    {'key': 'wind_direction_deg', 'metric_id': 'wind_direction', 'aggregation': 'avg'},
    {'key': 'wind_chill_min_c', 'metric_id': 'wind_chill', 'aggregation': 'min'},
    {'key': 'wind_chill_max_c', 'metric_id': 'wind_chill', 'aggregation': 'max'},
    {'key': 'humidity_avg_pct', 'metric_id': 'humidity', 'aggregation': 'avg'},
    {'key': 'dewpoint_avg_c', 'metric_id': 'dewpoint', 'aggregation': 'avg'},
    {'key': 'snowfall_limit_m', 'metric_id': 'snowfall_limit', 'aggregation': 'min'},
    {'key': 'precip_type_dominant', 'metric_id': 'precip_type', 'aggregation': 'max'},
    {'key': 'cloud_low_avg_pct', 'metric_id': 'cloud_low', 'aggregation': 'avg'},
    {'key': 'cloud_mid_avg_pct', 'metric_id': 'cloud_mid', 'aggregation': 'avg'},
    {'key': 'cloud_high_avg_pct', 'metric_id': 'cloud_high', 'aggregation': 'avg'},
    {'key': 'pressure_avg_hpa', 'metric_id': 'pressure', 'aggregation': 'avg'},
)

#: Standardzeilen der Orte-Uebersicht (``CV2_ZEILEN`` ohne Warnzeile), Tabellenfolge.
VERGLEICH_ZEILEN = (
    ('temperature', 'max'), ('wind', 'max'), ('precipitation', 'sum'),
    ('rain_probability', 'max'), ('thunder', 'max'), ('sunshine', 'sum'),
    ('cloud_total', 'avg'), ('uv_index', 'max'), ('visibility', 'min'),
    ('snow_depth', 'max'), ('fresh_snow', 'sum'), ('temperature', 'min'),
    ('gust', 'max'), ('freezing_level', 'min'), ('wind_direction', 'avg'),
    ('wind_chill', 'min'), ('wind_chill', 'max'), ('cloud_low', 'avg'),
    ('cloud_mid', 'avg'), ('cloud_high', 'avg'), ('humidity', 'avg'),
    ('dewpoint', 'avg'), ('pressure', 'avg'), ('precip_type', 'max'),
    ('snowfall_limit', 'min'),
)

#: Kachel-Weisse-Liste des Trip-Ueberblicks (``_PILL_CATALOG_ORDER``).
PILLEN_FOLGE = (
    'temperature', 'wind_chill', 'wind', 'gust', 'precipitation', 'rain_probability',
    'thunder', 'cloud_total', 'cloud_low', 'visibility', 'uv_index', 'freezing_level',
    'snowfall_limit', 'humidity', 'dewpoint', 'sunshine', 'temperature_night',
)

_O = (None, None, None)


def _vorlage(**metriken: tuple) -> dict:
    """``metrik=((gelb, orange, rot) oben, (rot, orange, gelb) unten)`` ->
    ``{"metrics": {metrik: {"upper": {...}, "lower": {...}}}}``."""
    return {'metrics': {
        m: {'upper': {'yellow': o[0], 'orange': o[1], 'red': o[2]},
            'lower': {'red': u[0], 'orange': u[1], 'yellow': u[2]}}
        for m, (o, u) in metriken.items()}}


#: Ampel-Grenzen je Vorlage und Groesse (``AMPEL_TEMPLATES``, nur upper/lower;
#: Tupel: oben (gelb, orange, rot), unten (rot, orange, gelb); None = offen).
AMPEL_VORLAGEN = {
    'alpen-trekking': _vorlage(
        temperature=((27, 30, 33), (-10, -3, 2)), temperature_night=(_O, (-8, -3, 0)),
        wind_chill=(_O, (-15, -8, -2)), dewpoint=((16, 18, 21), _O), humidity=(_O, _O),
        wind=((30, 45, 60), _O), gust=((35, 50, 70), _O), wind_direction=(_O, _O),
        precipitation=((1, 5, 15), _O), rain_probability=((30, 60, 80), _O),
        thunder=(_O, _O), visibility=(_O, (100, 300, 1000)),
        cloud_total=((70, 90, None), _O), cloud_low=((50, 80, None), _O),
        sunshine=(_O, (None, 1, 3)), uv_index=((6, 8, 10), _O),
        freezing_level=(_O, (-300, 0, 300)), snowfall_limit=(_O, (-500, 0, 300)),
        fresh_snow=((5, 10, 20), _O), snow_depth=(_O, _O)),
    'wandern': _vorlage(
        temperature=((26, 30, 33), (-10, -5, 0)), temperature_night=(_O, (-8, -3, 0)),
        wind_chill=((28, 31, 34), (-15, -5, 0)), dewpoint=((16, 18, 21), _O),
        humidity=(_O, _O), wind=((30, 50, 70), _O), gust=((40, 60, 75), _O),
        wind_direction=(_O, _O), precipitation=((1, 5, 10), _O),
        rain_probability=((30, 60, 80), _O), thunder=(_O, _O),
        visibility=(_O, (500, 1000, 2000)), cloud_total=((70, 90, None), _O),
        cloud_low=((50, 80, None), _O), sunshine=(_O, (None, 1, 3)),
        uv_index=((5, 7, 9), _O), freezing_level=(_O, (-300, 0, 300)),
        snowfall_limit=(_O, (-300, 0, 300)), fresh_snow=((10, 20, 30), _O),
        snow_depth=(_O, _O)),
    'skitouren': _vorlage(
        temperature=((3, 8, 15), (-30, -20, -15)),
        temperature_night=((0, 2, 5), (-25, -18, -12)),
        wind_chill=(_O, (-35, -25, -15)), dewpoint=((16, 18, 21), _O), humidity=(_O, _O),
        wind=((30, 45, 60), _O), gust=((40, 55, 70), _O), wind_direction=(_O, _O),
        precipitation=((2, 10, 20), _O), rain_probability=((30, 60, 80), _O),
        thunder=(_O, _O), visibility=(_O, (200, 500, 1000)),
        cloud_total=((70, 90, None), _O), cloud_low=((40, 70, 90), _O),
        sunshine=(_O, (None, 1, 3)), uv_index=((3, 6, 8), _O),
        freezing_level=((300, 800, 1500), _O), snowfall_limit=((0, 300, 800), _O),
        fresh_snow=((20, 30, 50), _O), snow_depth=(_O, (15, 30, 50))),
    'wintersport': _vorlage(
        temperature=((5, 10, 15), (-25, -20, -15)),
        temperature_night=((0, 2, 5), (-25, -18, -12)),
        wind_chill=(_O, (-30, -22, -15)), dewpoint=((16, 18, 21), _O), humidity=(_O, _O),
        wind=((30, 50, 70), _O), gust=((40, 60, 80), _O), wind_direction=(_O, _O),
        precipitation=((2, 10, 20), _O), rain_probability=((30, 60, 80), _O),
        thunder=(_O, _O), visibility=(_O, (200, 500, 1000)),
        cloud_total=((70, 90, None), _O), cloud_low=((50, 80, None), _O),
        sunshine=(_O, (None, 1, 3)), uv_index=((3, 6, 8), _O),
        freezing_level=(_O, (-300, 0, 300)), snowfall_limit=(_O, (-300, 0, 300)),
        fresh_snow=(_O, _O), snow_depth=(_O, (10, 20, 40))),
    'radtour': _vorlage(
        temperature=((28, 32, 35), (-5, 0, 5)), temperature_night=(_O, (-5, 0, 5)),
        wind_chill=((28, 31, 34), (-15, -5, 0)), dewpoint=((16, 18, 21), _O),
        humidity=(_O, _O), wind=((20, 30, 45), _O), gust=((35, 50, 65), _O),
        wind_direction=((10, 20, 30), _O), precipitation=((0.5, 2, 5), _O),
        rain_probability=((30, 50, 70), _O), thunder=(_O, _O),
        visibility=(_O, (500, 1000, 2000)), cloud_total=((80, 95, None), _O),
        cloud_low=((50, 80, None), _O), sunshine=(_O, (None, 1, 3)),
        uv_index=((6, 8, 10), _O), freezing_level=(_O, (-300, 0, 300)),
        snowfall_limit=(_O, (-300, 0, 300)), fresh_snow=((10, 20, 30), _O),
        snow_depth=(_O, _O)),
    'wassersport': _vorlage(
        temperature=((30, 33, 36), (0, 5, 10)), temperature_night=(_O, (0, 5, 8)),
        wind_chill=((28, 31, 34), (-15, -5, 0)), dewpoint=((16, 18, 21), _O),
        humidity=(_O, _O), wind=((30, 40, 50), (None, 4, 8)), gust=((40, 50, 62), _O),
        wind_direction=(_O, _O), precipitation=((2, 5, 10), _O),
        rain_probability=((30, 60, 80), _O), thunder=(_O, _O),
        visibility=(_O, (500, 1000, 2000)), cloud_total=((80, 95, None), _O),
        cloud_low=((50, 80, None), _O), sunshine=(_O, (None, 1, 3)),
        uv_index=((6, 8, 10), _O), freezing_level=(_O, (-300, 0, 300)),
        snowfall_limit=(_O, (-300, 0, 300)), fresh_snow=((10, 20, 30), _O),
        snow_depth=(_O, _O)),
    'allgemein': _vorlage(
        temperature=((28, 31, 34), (-15, -5, 0)), temperature_night=(_O, (-10, -5, 0)),
        wind_chill=((28, 31, 34), (-15, -5, 0)), dewpoint=((16, 18, 21), _O),
        humidity=(_O, _O), wind=((30, 50, 70), _O), gust=((30, 45, 60), _O),
        wind_direction=(_O, _O), precipitation=((1, 5, 10), _O),
        rain_probability=((30, 60, 80), _O), thunder=(_O, _O),
        visibility=(_O, (500, 1000, 2000)), cloud_total=((60, 85, None), _O),
        cloud_low=((50, 80, None), _O), sunshine=(_O, (None, 1, 3)),
        uv_index=((3, 6, 8), _O), freezing_level=(_O, (-300, 0, 300)),
        snowfall_limit=(_O, (-300, 0, 300)), fresh_snow=((10, 20, 30), _O),
        snow_depth=(_O, _O)),
}

#: Rueckfall-Vorlage (``DEFAULT_TEMPLATE``).
STANDARD_VORLAGE = 'allgemein'

#: Zell-Toenung je Stufe: (Hintergrund, Schrift) (``_TONE_CSS``).
TOENUNG = {
    'green': ('#dbeadd', '#2f6b39'),
    'yellow': ('#fdf4cd', '#5e4a00'),
    'orange': ('#fbe3cc', '#7d3400'),
    'red': ('#f7d3e2', '#7d0c39'),
}

#: Ampelpunkt je Stufe: (Fuellung, Ring) (``_AMPEL_DOT_COLORS``).
AMPEL_PUNKT = {
    'green': ('#15803d', 'rgba(21,128,61,0.18)'),
    'yellow': ('#d69500', 'rgba(214,149,0,0.20)'),
    'orange': ('#d4530a', 'rgba(212,83,10,0.20)'),
    'red': ('#a8104a', 'rgba(168,16,74,0.22)'),
}


def bezeichnung(metric_id: str, lang: str = "de") -> str:
    """Voller Anzeigename in ``lang`` (en ohne Eintrag: deutsch)."""
    de, en = _BEZEICHNUNG[metric_id]
    return (en or de) if lang == "en" else de


def auswertung_wort(aggregation: object, lang: str = "de") -> str:
    """Beschriftung einer Auswertung in ``lang`` (``""`` wenn unbekannt)."""
    if not isinstance(aggregation, str):
        return ""
    return _AUSWERTUNG_WORT["en" if lang == "en" else "de"].get(aggregation, "")


def zwei_formen_stellen(metric_id: object) -> frozenset:
    """Stellen, an denen ``metric_id`` zwei Formen hat."""
    if not isinstance(metric_id, str):
        return frozenset()
    return ZWEI_FORMEN_STELLEN.get(metric_id, frozenset())


class Metrik(NamedTuple):
    """Lese-Sicht eines ``METRIKEN``-Eintrags (Attribute wie im Produkt)."""

    id: str
    col_label: str
    selectable: bool
    trip_default_rank: int | None
    default_format_mode: str
    format_modes: tuple

    def label(self, lang: str = "de") -> str:
        return bezeichnung(self.id, lang)


#: Groesse -> Lese-Sicht, in Register-Folge.
METRIK_JE_ID: dict[str, Metrik] = {m["id"]: Metrik(**m) for m in METRIKEN}


def standard_form(metric_id: str) -> str:
    """Standard ``raw | simplified``: Einfach, wenn der Standard-Modus keine
    Rohzahl ist; unbekannte Groesse: ``raw``."""
    m = METRIK_JE_ID.get(metric_id)
    return "raw" if m is None or m.default_format_mode == "raw" else "simplified"


def metrik(metric_id: str) -> Metrik:
    """Lese-Sicht einer Groesse (``KeyError`` wenn unbekannt)."""
    return METRIK_JE_ID[metric_id]
