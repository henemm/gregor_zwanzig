"""Issue #4096: Konfiguration und Datenmodell lesen Metrik-Kennungen aus dem Katalog.

SPEC: docs/specs/fast/katalog-loader-models-4096.md — AC-1..AC-3.

Reine Umstellung: die drei Fakten (Grundauswahl der Tages-Summe,
Alt-Schluessel -> Alarm-Name, abgeleitete Groessen samt Elterngroesse) stehen
im Katalog, ``metric_format`` liefert die Ableitung, Loader und Modell lesen sie.
Die Erwartungswerte hier sind der bisherige Bestand (Verhalten identisch).
Ohne Mocks: echte Funktionen, echte Datenklassen, echter Lade-Pfad.
"""
from __future__ import annotations

import copy

from app import metric_catalog
from app.loader import (
    _ALT_ALERT_LEVEL_KEYS, _DERIVED_METRIC_RULES, _append_derived_metrics,
    _migrate_metric_alert_levels, load_trip_from_dict,
)
from app.models import MetricConfig, TripReportConfig
from output import metric_format

GRUNDAUSWAHL = ["precipitation", "wind", "visibility", "thunder"]

ALT_SCHLUESSEL = {
    "temp_max_c": "temperature_max",
    "temp_min_c": "temperature_min",
    "gust_max_kmh": "wind_gust",
    "precip_sum_mm": "precipitation_sum",
    "visibility_min_m": "visibility",
    "cape_max_jkg": "cape",
    "thunder_level_max": "thunder_level",
    "wind_max_kmh": "wind_change",
    "snow_line": "freezing_level",
    "wind_chill_min_c": None,
}

ABGELEITET = (
    ("temperature_night", "temperature"),
    ("wind_chill_night", "wind_chill"),
    ("temperature_day_low", "temperature"),
    ("temperature_day_high", "temperature"),
    ("wind_chill_day_low", "wind_chill"),
    ("wind_chill_day_high", "wind_chill"),
)


# ------------------------------------------------------------ Katalog-Fakten

def test_katalog_fuehrt_die_grundauswahl_der_tages_summe():
    assert list(metric_catalog.TAGES_SUMME_GRUNDAUSWAHL) == GRUNDAUSWAHL


def test_katalog_fuehrt_die_alt_schluessel_zuordnung():
    assert dict(metric_catalog.ALARM_ALT_SCHLUESSEL) == ALT_SCHLUESSEL
    assert list(metric_catalog.ALARM_ALT_SCHLUESSEL) == list(ALT_SCHLUESSEL)


def test_katalog_fuehrt_abgeleitete_groessen_samt_eltern_in_reihenfolge():
    assert tuple(metric_catalog.ABGELEITETE_GROESSEN) == ABGELEITET


def test_katalog_kennungen_sind_katalog_groessen():
    """Grundauswahl und abgeleitete Groessen sind Katalog-Groessen (kein Tippfehler)."""
    ids = set(metric_catalog.TAGES_SUMME_GRUNDAUSWAHL)
    ids |= {k for paar in metric_catalog.ABGELEITETE_GROESSEN for k in paar}
    assert ids <= {m.id for m in metric_catalog._METRICS}


# -------------------------------------------------- Ableitung in metric_format

def test_metric_format_liefert_grundauswahl_als_frische_liste():
    erste = metric_format.tages_summe_grundauswahl()
    assert erste == GRUNDAUSWAHL
    erste.append("cape")
    assert metric_format.tages_summe_grundauswahl() == GRUNDAUSWAHL


def test_metric_format_liefert_alt_schluessel_zuordnung():
    zuordnung = metric_format.alarm_alt_schluessel()
    assert dict(zuordnung) == ALT_SCHLUESSEL
    assert zuordnung["wind_chill_min_c"] is None
    assert zuordnung["snow_line"] == "freezing_level"


def test_metric_format_liefert_abgeleitete_groessen_in_reihenfolge():
    assert tuple(metric_format.abgeleitete_groessen()) == ABGELEITET


def test_loader_tabellen_folgen_dem_katalog():
    """Die Lader-Namen bleiben fuer Leser (Validator, Skripte) erhalten, sind
    aber reine Ableitung des Katalogs, keine eigene Tabelle."""
    assert dict(_ALT_ALERT_LEVEL_KEYS) == dict(metric_catalog.ALARM_ALT_SCHLUESSEL)
    assert tuple((k, e) for k, e, _a in _DERIVED_METRIC_RULES) == ABGELEITET
    assert all(a is None for _k, _e, a in _DERIVED_METRIC_RULES)


# ------------------------------------------------------------------- AC-1

def test_ac1_modell_ohne_angabe_hat_die_grundauswahl():
    a, b = TripReportConfig(), TripReportConfig()
    assert a.daily_summary_metrics == GRUNDAUSWAHL
    a.daily_summary_metrics.append("cape")
    assert b.daily_summary_metrics == GRUNDAUSWAHL
    assert TripReportConfig().daily_summary_metrics == GRUNDAUSWAHL


def test_ac1_geladener_trip_ohne_auswahl_hat_die_grundauswahl():
    trip = load_trip_from_dict({"id": "t4096", "name": "T", "stages": [], "report_config": {}})
    assert trip.report_config.daily_summary_metrics == GRUNDAUSWAHL


def test_ac1_gespeicherte_auswahl_bleibt_unveraendert():
    trip = load_trip_from_dict({"id": "t4096", "name": "T", "stages": [],
                                "report_config": {"daily_summary_metrics": ["wind"]}})
    assert trip.report_config.daily_summary_metrics == ["wind"]


# ------------------------------------------------------------------- AC-2

def test_ac2_alt_schluessel_werden_verschoben_und_verworfen():
    levels = {"temp_max_c": {"gelb": 30}, "snow_line": {"gelb": 2000},
              "wind_chill_min_c": {"gelb": -10}, "cape": {"gelb": 500}}
    eingabe = copy.deepcopy(levels)
    ergebnis = _migrate_metric_alert_levels(levels)
    assert ergebnis == {"temperature_max": {"gelb": 30}, "freezing_level": {"gelb": 2000},
                        "cape": {"gelb": 500}}
    assert levels == eingabe  # Read-Modify-Write auf Kopie, Eingabe unberuehrt


def test_ac2_vorhandener_neu_schluessel_gewinnt():
    ergebnis = _migrate_metric_alert_levels(
        {"temp_max_c": {"gelb": 30}, "temperature_max": {"gelb": 35}})
    assert ergebnis == {"temperature_max": {"gelb": 35}}


def test_ac2_jeder_alt_schluessel_wird_wie_bisher_abgebildet():
    for alt, neu in ALT_SCHLUESSEL.items():
        ergebnis = _migrate_metric_alert_levels({alt: 1, "wind": 2})
        erwartet = {"wind": 2} if neu is None else {neu: 1, "wind": 2}
        assert ergebnis == erwartet, alt


def test_ac2_ohne_alt_schluessel_bleibt_dasselbe_objekt_und_idempotent():
    levels = {"wind": {"gelb": 40}}
    assert _migrate_metric_alert_levels(levels) is levels
    assert _migrate_metric_alert_levels(None) is None
    einmal = _migrate_metric_alert_levels({"gust_max_kmh": 70})
    assert _migrate_metric_alert_levels(einmal) == einmal == {"wind_gust": 70}


def test_ac2_geladener_trip_migriert_alt_schluessel():
    trip = load_trip_from_dict({
        "id": "t4096", "name": "T", "stages": [],
        "display_config": {"metrics": [], "metric_alert_levels": {
            "precip_sum_mm": {"gelb": 5}, "wind_chill_min_c": {"gelb": -5}, "wind": {"gelb": 50},
        }},
    })
    assert trip.display_config.metric_alert_levels == {
        "precipitation_sum": {"gelb": 5}, "wind": {"gelb": 50}}


# ------------------------------------------------------------------- AC-3

def test_ac3_sechs_kinder_in_reihenfolge_mit_eltern_eigenschaften():
    metrics = [
        MetricConfig(metric_id="temperature", enabled=True, bucket="primary", order=3),
        MetricConfig(metric_id="wind_chill", enabled=False, bucket="secondary", order=7),
    ]
    ergebnis = _append_derived_metrics(metrics)
    assert ergebnis is metrics
    kinder = ergebnis[2:]
    assert [m.metric_id for m in kinder] == [k for k, _e in ABGELEITET]
    for kind in kinder:
        elter = "temperature" if kind.metric_id.startswith("temperature") else "wind_chill"
        erwartet = {"temperature": (True, "primary", 3), "wind_chill": (False, "secondary", 7)}[elter]
        assert (kind.enabled, kind.bucket, kind.order) == erwartet, kind.metric_id
        assert kind.derived is True


def test_ac3_nur_temperatur_erzeugt_nur_temperatur_kinder():
    ergebnis = _append_derived_metrics([MetricConfig(metric_id="temperature")])
    assert [m.metric_id for m in ergebnis] == [
        "temperature", "temperature_night", "temperature_day_low", "temperature_day_high"]


def test_ac3_ohne_elterngroesse_entsteht_nichts():
    assert _append_derived_metrics([]) == []
    ergebnis = _append_derived_metrics([MetricConfig(metric_id="wind")])
    assert [m.metric_id for m in ergebnis] == ["wind"]


def test_ac3_vorhandene_eintraege_bleiben_unberuehrt():
    vorhanden = MetricConfig(metric_id="wind_chill_night", enabled=False, bucket="secondary",
                             order=9, derived=False)
    ergebnis = _append_derived_metrics([MetricConfig(metric_id="wind_chill", order=1), vorhanden])
    nacht = [m for m in ergebnis if m.metric_id == "wind_chill_night"]
    assert nacht == [vorhanden]
    assert (nacht[0].enabled, nacht[0].order, nacht[0].derived) == (False, 9, False)
    assert [m.metric_id for m in ergebnis] == [
        "wind_chill", "wind_chill_night", "wind_chill_day_low", "wind_chill_day_high"]
