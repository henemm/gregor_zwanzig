"""Gleichlauf #4095 (Teil von #4019): Metrik-Kennungen der Dienste aus dem Katalog.

SPEC: docs/specs/fast/katalog-kennungen-dienste-4095.md -- AC-1, AC-4, AC-5, AC-6.

Die Soll-Tabellen unten sind die Handtabellen der Dienste vor dem Umbau
(``day_comparison._METRIC_ID_TO_ENTRY_ATTR``/``_DIRECTION_METRICS``/
``_DISPLAY_SALIENCE_OVERRIDES`` samt Gewitter-Sonderzweig 0,5 und
Verdraengungs-Regel, ``trip_command_processor._DRILLDOWN_TOKEN_METRIC`` samt
Hagel-Zweig, ``weather_snapshot._HOURLY_ENUM_FIELDS``,
``channel_layout.METRIC_PRIORITY``, Windrichtungs-Zweig in
``render_for_channel``, ``tokens.builder.INVERS_MIN_AMPEL_METRIK``,
``weather_change_detection._ALERT_METRIC_TO_CATALOG_ID``), einmal am Bestand
abgelesen und hier FEST eingetragen -- kein Import der Soll-Werte aus dem
Produkt.

Erwartete neue Stellen (die Implementierung uebernimmt diese Namen):

``app.metric_catalog.MetricDefinition`` -- neue Felder:
    vortag_feld          Optional[str]       Feld des DayComparisonEntry
    vortag_salienz       Optional[float]     eigene Spuerbarkeits-Schwelle
    vortag_verdraengt    tuple[str, ...]     Kennungen, die diese Metrik verdraengt
    drilldown_token      Optional[str]       Telegram-Button-Token (Bestand)
    drilldown_zusatzfeld Optional[str]       zweiter Abruf (Gewitter: hail_flag)
    aufzaehlung          Optional[str]       Name der Enum-Klasse in app.models
    aufzaehlung_i18n     Optional[str]       i18n-Praefix der Aufzaehlungs-Texte
    kanal_prioritaet     Optional[int]       Rang der Auto-Verteilung
    windzelle_richtung   bool                Richtung steht in der Windzelle
    invers_min_ampel     bool                Invers-Min-Kuerzel liest die Ampel
``app.metric_catalog.ALARM_KATALOG_IDS: dict[str, tuple[str, ...]]``
    Schluessel = AlertMetric-Wert als Text, Reihenfolge wie bisher.

``output.metric_format`` -- Ableitungsfunktionen:
    vortag_feld(metric_id) -> Optional[str]            (unbekannt: None)
    vortag_verdraengte(metric_ids) -> frozenset[str]   (von Vorhandenen verdraengt)
    drilldown_metrik(token) -> Optional[str]           (Button-Token -> Kennung)
    aufzaehlungs_felder() -> dict[str, type]           (dp_field -> Enum-Klasse)
    in_windzelle(metric_id) -> bool                    (unbekannt: False)
    invers_min_ampel_metrik(symbol) -> Optional[str]   (SMS-Kuerzel -> Kennung)

Leere Felder werden tolerant verglichen (``None`` oder ``""``/``()``/``0``
gelten gleich), damit der Test die Wahl des Standardwerts offen laesst.
"""
from __future__ import annotations

import pytest

from app.metric_catalog import _METRICS
from app.models import AlertMetric, PrecipType, ThunderLevel

ALLE_IDS = (
    "temperature", "temperature_cold", "temperature_night", "temperature_day_low",
    "temperature_day_high", "wind_chill", "wind_chill_night", "wind_chill_day_low",
    "wind_chill_day_high", "humidity", "dewpoint", "wind", "gust", "wind_direction",
    "precipitation", "rain_probability", "confidence", "thunder", "cape",
    "snowfall_limit", "precip_type", "cloud_total", "cloud_low", "cloud_mid",
    "cloud_high", "visibility", "sunshine", "uv_index", "pressure",
    "freezing_level", "snow_depth", "fresh_snow",
)

#: day_comparison._METRIC_ID_TO_ENTRY_ATTR (== _DIRECTION_METRICS als Menge).
SOLL_VORTAG_FELD = {
    "wind": "wind_max", "gust": "gust_max", "precipitation": "precip_sum",
    "temperature": "temp_max", "wind_chill": "wind_chill_min", "thunder": "thunder",
    "cloud_total": "cloud_avg", "rain_probability": "pop_max",
    "uv_index": "uv_index_max", "sunshine": "sunshine_sum",
    "visibility": "visibility_min", "dewpoint": "dewpoint_avg",
    "freezing_level": "freezing_level", "humidity": "humidity_avg",
    "pressure": "pressure_avg",
}

#: day_comparison._DISPLAY_SALIENCE_OVERRIDES + Gewitter-Sonderzweig (0,5).
SOLL_VORTAG_SALIENZ = {
    "humidity": 12.0, "rain_probability": 12.0, "cloud_total": 18.0,
    "pressure": 6.0, "wind_chill": 3.0, "dewpoint": 3.0, "thunder": 0.5,
}

#: AC-5 Vortag: gefuehlte Temperatur verdraengt Temperatur.
SOLL_VORTAG_VERDRAENGT = {"wind_chill": ("temperature",)}

#: trip_command_processor._DRILLDOWN_TOKEN_METRIC (Kennung -> Token).
SOLL_DRILLDOWN_TOKEN = {"thunder": "thunder", "wind": "wind", "precipitation": "precip"}

#: Hagel-Zweig ``field == "thunder_level"``.
SOLL_DRILLDOWN_ZUSATZFELD = {"thunder": "hail_flag"}

#: weather_snapshot._HOURLY_ENUM_FIELDS (Kennung -> Enum-Klassenname).
SOLL_AUFZAEHLUNG = {"thunder": "ThunderLevel", "precip_type": "PrecipType"}

#: Zweig ``dp_field == "precip_type"`` in _metric_formatter.
SOLL_AUFZAEHLUNG_I18N = {"precip_type": "inbound.niederschlagsart"}

#: channel_layout.METRIC_PRIORITY (25 Werte).
SOLL_KANAL_PRIORITAET = {
    "temperature": 95, "wind": 90, "gust": 88, "rain_probability": 85,
    "precipitation": 78, "wind_chill": 70, "cloud_total": 65, "thunder": 60,
    "fresh_snow": 55, "visibility": 55, "freezing_level": 50, "uv_index": 45,
    "wind_direction": 40, "snow_depth": 35, "precip_type": 35, "snowfall_limit": 35,
    "cloud_low": 30, "humidity": 25, "sunshine": 25, "dewpoint": 20,
    "pressure": 18, "cape": 15, "cloud_mid": 12, "cloud_high": 10, "confidence": 8,
}

#: Zweig ``metric_id != "wind_direction"`` in render_for_channel.
SOLL_WINDZELLE_RICHTUNG = frozenset({"wind_direction"})

#: tokens.builder.INVERS_MIN_AMPEL_METRIK (Kuerzel -> Kennung).
SOLL_INVERS_MIN = {"VS": "visibility", "TF": "wind_chill"}

#: weather_change_detection._ALERT_METRIC_TO_CATALOG_ID -- Schluessel- und
#: Tupel-Reihenfolge sind Teil des Vertrags (erstes Element = Vergleichsrichtung).
SOLL_ALARM = [
    ("wind_gust", ("gust",)),
    ("precipitation_sum", ("precipitation",)),
    ("temperature_min", ("temperature_cold", "temperature")),
    ("temperature_max", ("temperature",)),
    ("thunder_level", ("thunder",)),
    ("snow_line", ("snowfall_limit", "freezing_level")),
    ("freezing_level", ("freezing_level",)),
    ("fresh_snow", ("fresh_snow",)),
    ("cape", ("cape",)),
    ("temperature_change", ("temperature",)),
    ("wind_change", ("wind",)),
    ("precipitation_change", ("precipitation",)),
    ("visibility", ("visibility",)),
    ("thunder_onset", ("thunder",)),
    ("precipitation_heavy_onset", ("precipitation",)),
]

#: Effektive Vortags-Schwelle je Metrik (Eigenwert -> Katalog x 0,6 -> 3,0).
SOLL_SCHWELLE = {
    "humidity": 12.0, "rain_probability": 12.0, "cloud_total": 18.0,
    "pressure": 6.0, "wind_chill": 3.0, "dewpoint": 3.0, "thunder": 0.5,
    "wind": 12.0, "gust": 12.0, "precipitation": 6.0, "temperature": 3.0,
    "uv_index": 1.8, "sunshine": 3.0, "visibility": 600.0, "freezing_level": 120.0,
}

#: Dateien, deren 14 Kennungs-Funde #4095 abbaut.
SECHS_DATEIEN = (
    "src/services/day_comparison.py",
    "src/services/trip_command_processor.py",
    "src/services/weather_change_detection.py",
    "src/services/weather_snapshot.py",
    "src/output/renderers/channel_layout.py",
    "src/output/tokens/builder.py",
)


def _leer(wert):
    """``None``/``""``/``()``/``0``/``False`` -> ``None`` (Standardwert offen)."""
    return wert if wert else None


def test_katalog_hat_32_metriken():
    assert tuple(m.id for m in _METRICS) == ALLE_IDS


# (Feld, Soll je Kennung, Vergleichsform)
_FELDER = [
    ("vortag_feld", SOLL_VORTAG_FELD, _leer),
    ("vortag_salienz", SOLL_VORTAG_SALIENZ, _leer),
    ("vortag_verdraengt", SOLL_VORTAG_VERDRAENGT, lambda w: tuple(w) if w else None),
    ("drilldown_token", SOLL_DRILLDOWN_TOKEN, _leer),
    ("drilldown_zusatzfeld", SOLL_DRILLDOWN_ZUSATZFELD, _leer),
    ("aufzaehlung", SOLL_AUFZAEHLUNG, _leer),
    ("aufzaehlung_i18n", SOLL_AUFZAEHLUNG_I18N, _leer),
    ("kanal_prioritaet", SOLL_KANAL_PRIORITAET, _leer),
    ("windzelle_richtung", {i: True for i in SOLL_WINDZELLE_RICHTUNG}, _leer),
    ("invers_min_ampel", {v: True for v in SOLL_INVERS_MIN.values()}, _leer),
]


@pytest.mark.parametrize("feld,soll,form", _FELDER, ids=[f[0] for f in _FELDER])
def test_ac1_katalogfeld_gleich_handtabelle(feld, soll, form):
    """AC-1: fuer alle 32 Metriken stimmt das neue Katalogfeld mit der
    Handtabelle ueberein (Metriken ohne Eintrag: leer)."""
    abweichung = {}
    for m in _METRICS:
        ist = form(getattr(m, feld))
        if ist != soll.get(m.id):
            abweichung[m.id] = (ist, soll.get(m.id))
    assert abweichung == {}, f"{feld}: (ist, soll) {abweichung}"


def test_ac1_vortag_feld_ableitung():
    from output.metric_format import vortag_feld

    ist = {mid: vortag_feld(mid) for mid in ALLE_IDS if vortag_feld(mid) is not None}
    assert ist == SOLL_VORTAG_FELD
    assert vortag_feld("gibt_es_nicht") is None


def test_ac1_vortag_schwelle_inkl_gewitter_0_5():
    """AC-1/AC-2: _get_threshold liefert die bisherige effektive Schwelle;
    Gewitter 0,5 statt Katalog-Aenderungsschwelle x 0,6 (= 0,6)."""
    from services.day_comparison import _get_threshold

    ist = {mid: _get_threshold(mid) for mid in SOLL_SCHWELLE}
    assert ist == pytest.approx(SOLL_SCHWELLE)


def test_ac1_verdraengung_allgemein():
    from output.metric_format import vortag_verdraengte

    assert vortag_verdraengte(["wind_chill", "temperature"]) == frozenset({"temperature"})
    assert vortag_verdraengte(["temperature", "wind", "thunder"]) == frozenset()
    assert vortag_verdraengte(["wind_chill"]) == frozenset({"temperature"})
    assert vortag_verdraengte([]) == frozenset()


def test_ac1_drilldown_token_loesen_auf():
    from output.metric_format import drilldown_metrik

    assert {tok: drilldown_metrik(tok) for tok in ("thunder", "wind", "precip")} == {
        tok: mid for mid, tok in SOLL_DRILLDOWN_TOKEN.items()}
    assert drilldown_metrik("gust") is None
    assert drilldown_metrik("precipitation") is None


def test_ac4_aufzaehlungs_felder_aus_katalog():
    """AC-4: Stundenfelder, die beim Laden des Schnappschusses wieder Enums
    werden -- genau Gewitterstufe und Niederschlagsart."""
    from output.metric_format import aufzaehlungs_felder

    assert aufzaehlungs_felder() == {"thunder_level": ThunderLevel, "precip_type": PrecipType}


def test_ac5_windzelle_richtung():
    from output.metric_format import in_windzelle

    assert {mid for mid in ALLE_IDS if in_windzelle(mid)} == SOLL_WINDZELLE_RICHTUNG
    assert in_windzelle("gibt_es_nicht") is False


def test_ac5_invers_min_ampel_kuerzel():
    from output.metric_format import invers_min_ampel_metrik

    for symbol, mid in SOLL_INVERS_MIN.items():
        assert invers_min_ampel_metrik(symbol) == mid
    for symbol in ("FZ", "T", "NL", "W", ""):
        assert invers_min_ampel_metrik(symbol) is None


def test_ac5_metric_priority_gleich_handtabelle():
    from output.renderers.channel_layout import METRIC_PRIORITY

    assert dict(METRIC_PRIORITY) == SOLL_KANAL_PRIORITAET


def test_ac4_alarm_katalog_ids_im_katalog():
    from app.metric_catalog import ALARM_KATALOG_IDS

    assert list(ALARM_KATALOG_IDS.items()) == SOLL_ALARM


def test_ac4_alert_metric_to_catalog_id_unveraendert():
    """AC-4: gleiche Schluesselfolge, gleiche Tupel-Reihenfolge."""
    from services.weather_change_detection import _ALERT_METRIC_TO_CATALOG_ID

    assert list(_ALERT_METRIC_TO_CATALOG_ID.items()) == [
        (AlertMetric(k), v) for k, v in SOLL_ALARM]


def test_ac6_sechs_dateien_ohne_kennungsfund():
    """AC-6: der Katalog-Scan meldet in den sechs Dateien keinen
    ID_SAMMLUNG- oder ID_VERZWEIGUNG-Fund mehr."""
    from tests.helpers.katalog_verarbeitung_scan import (
        ID_SAMMLUNG, ID_VERZWEIGUNG, scanne_python,
    )

    funde = [str(f) for f in scanne_python(SECHS_DATEIEN)
             if f.art in (ID_SAMMLUNG, ID_VERZWEIGUNG)]
    assert funde == []


# --------------------------------------------------- Wirkungstests (Adversary)

def _vortag_vergleich(*, temp_max: float, wind_chill_min: float, wind_max: float):
    """Ein Segment mit Deltas heute - gestern (echte Dataclasses, kein Mock)."""
    from services.day_comparison import (
        DayComparison, DayComparisonEntry, _missing_delta, _scalar_delta,
    )

    return DayComparison([DayComparisonEntry(
        segment_id=1,
        temp_min=_missing_delta(), temp_max=_scalar_delta(temp_max),
        wind_max=_scalar_delta(wind_max, lower_is_better=True),
        gust_max=_missing_delta(), precip_sum=_missing_delta(), thunder=_missing_delta(),
        wind_chill_min=_scalar_delta(wind_chill_min),
    )])


@pytest.mark.parametrize("lang,erwartet", [
    ("de", "Vergleich zum Vortag: heute windiger und gefühlt kälter als gestern"),
    ("en", "Compared with yesterday: today windier and colder (feels-like) than yesterday"),
])
def test_ac2_gefuehlte_temperatur_verdraengt_temperatur_im_vortagssatz(lang, erwartet):
    """AC-2 (Adversary F001): Temperatur (+6 °C, Schwelle 3) UND gefuehlte
    Temperatur (-5 °C, Schwelle 3) liegen ueber der Schwelle -- im Satz steht
    nur die gefuehlte Temperatur, das Temperatur-Wort fehlt. Wind (+15 km/h)
    zeigt, dass nur die verdraengte Metrik wegfaellt. Ohne Verdraengung stuende
    ``wärmer``/``warmer`` (|6| > |5|) vor dem gefuehlten Wort."""
    from services.day_comparison import summarize_day_comparison

    vergleich = _vortag_vergleich(temp_max=6.0, wind_chill_min=-5.0, wind_max=15.0)
    satz = summarize_day_comparison(
        vergleich, selected_metrics=["temperature", "wind_chill", "wind"], lang=lang)
    assert satz == erwartet


def test_ac2_temperatur_bleibt_ohne_gefuehlte_temperatur():
    """Gegenstueck: ohne gewaehlte gefuehlte Temperatur bleibt das Temperatur-Wort."""
    from services.day_comparison import summarize_day_comparison

    vergleich = _vortag_vergleich(temp_max=6.0, wind_chill_min=-5.0, wind_max=15.0)
    satz = summarize_day_comparison(
        vergleich, selected_metrics=["temperature", "wind"], lang="de")
    assert satz == "Vergleich zum Vortag: heute windiger und wärmer als gestern"


def test_ac4_schnappschuss_stundenfelder_werden_wieder_enums():
    """AC-4 (Adversary F002): beim Laden eines Schnappschusses werden
    Gewitterstufe und Niederschlagsart aus dem gespeicherten Text wieder
    Enum-Instanzen; andere Felder bleiben unveraendert."""
    from services.weather_snapshot import _deserialize_timeseries

    reihe = _deserialize_timeseries({"hourly": [{
        "ts": "2026-07-01T12:00:00+00:00", "t2m_c": 12.5,
        "thunder_level": "HIGH", "precip_type": "SNOW",
    }]}, "openmeteo")

    punkt = reihe.data[0]
    assert type(punkt.thunder_level) is ThunderLevel
    assert punkt.thunder_level is ThunderLevel.HIGH
    assert type(punkt.precip_type) is PrecipType
    assert punkt.precip_type is PrecipType.SNOW
    assert punkt.t2m_c == 12.5
