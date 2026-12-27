"""Drift-Waechter: Metrik-Wissen in Go ist aus den Python-Quellen erzeugt (#4021).

SPEC: docs/specs/fast/go-ausnahmeliste-null-4021.md (AC-2, Python-Teil von AC-4).
Vorbild: ``scripts/generate_alert_metric_mapping.py`` und
``tests/tdd/test_alert_metric_mapping_parity.py`` (#2994). Ohne Netz, ohne Mocks:
verfaelscht werden echte Quelldaten im Speicher bzw. Dateien unter ``tmp_path``.

Vertrag
=======

Erzeuger ``scripts/generate_go_metrik_wissen.py`` (Aufruf
``uv run python -m scripts.generate_go_metrik_wissen`` schreibt alle Dateien):

- ``erzeuge_inhalte() -> dict[str, str]``: Pfad relativ zum Repo (mit ``/``) ->
  vollstaendiger Dateiinhalt, bei jedem Aufruf frisch aus der Quelle berechnet
  (Quellen als Modul-Attribut lesen, nicht beim Import festhalten).
- ``schreibe(wurzel: Path = REPO) -> None``: schreibt alle Dateien unter ``wurzel``.
- ``pruefe(wurzel: Path = REPO) -> list[str]``: je abweichender oder fehlender
  Datei eine Meldung, die ihren relativen Pfad nennt; leer = deckungsgleich.

Erzeugte Dateien und ihre Quellen:

1. ``internal/model/alert_metric.generated.go``: Konstanten ``AlertMetric<Name>``
   aus ``app.models.AlertMetric``; ``DefaultDeltaThreshold`` mit dem Wert aus
   ``default_change_threshold`` (``app.metric_catalog``) sowie Einheit und
   Schweregrad aus ``_ALERTABLE_METRIC_EINHEIT_SCHWEREGRAD``
   (``{Alarm-Name: (Einheit, Schweregrad)}``, neben ``_ALERTABLE_METRIC_VALUES``
   in ``services.weather_change_detection``).
2. ``internal/store/legacy_alert_level_keys.generated.go``:
   ``app.metric_catalog.ALARM_ALT_SCHLUESSEL`` (``None`` -> ``""``).
3. ``internal/handler/metrik_kennungen.generated.go``: erster Eintrag je Groesse
   aus ``get_compare_metric_catalog()``; dazu die zwei Kennungen der Ampel-Pruefung.
4. ``internal/provider/openmeteo/hourly_params.generated.go``:
   ``providers.openmeteo.FORECAST_HOURLY_PARAMS`` ohne ``uv_index`` und
   ``snowfall_height``.

``.generated.``-Dateien prueft die Ratsche „Ein Katalog" nicht. Deshalb darf unter
``internal/`` und ``cmd/`` keine liegen, die kein Erzeuger abdeckt (Test unten).
"""
from __future__ import annotations

from dataclasses import replace
from enum import Enum
from pathlib import Path

import pytest

from tests.test_3941_schneefallgrenze import (  # noqa: F401  (anbieter = Fixture)
    ALPEN, ICON, OpenMeteo, _abruf, _cache_eintraege, anbieter,
)

REPO = Path(__file__).resolve().parents[2]

MODEL = "internal/model/alert_metric.generated.go"
STORE = "internal/store/legacy_alert_level_keys.generated.go"
HANDLER = "internal/handler/metrik_kennungen.generated.go"
OPENMETEO = "internal/provider/openmeteo/hourly_params.generated.go"
DATEIEN = {MODEL, STORE, HANDLER, OPENMETEO}

#: Vom Erzeuger aus #2994 abgedeckt (eigener Paritaetstest).
ANDERER_ERZEUGER = {
    "internal/model/alert_metric_mapping.generated.json",
    "internal/model/alertable_metrics.generated.json",
}

#: Heutige Stundenliste des Python-Anbieters, von Hand (Inhalt und Folge bleiben).
ANFRAGELISTE = [
    "temperature_2m", "apparent_temperature", "relative_humidity_2m", "dewpoint_2m",
    "pressure_msl", "cloud_cover", "cloud_cover_low", "cloud_cover_mid",
    "cloud_cover_high", "wind_speed_10m", "wind_direction_10m", "wind_gusts_10m",
    "precipitation", "weather_code", "visibility", "precipitation_probability", "cape",
    "freezing_level_height", "snowfall_height", "uv_index", "direct_normal_irradiance",
    "is_day",
]


def _erzeuger():
    import scripts.generate_go_metrik_wissen as gen
    return gen


def _genannt(meldungen: list[str]) -> set[str]:
    """Welche der erzeugten Dateien die Meldungen nennen; jede muss eine nennen."""
    for meldung in meldungen:
        assert any(d in meldung for d in DATEIEN), f"Meldung ohne Dateipfad: {meldung!r}"
    return {d for d in DATEIEN if any(d in m for m in meldungen)}


# ------------------------------------------------------------- Deckungsgleich

def test_erzeugte_dateien_gleichen_der_python_quelle():
    """AC-2: jede eingecheckte Datei entspricht dem frisch berechneten Inhalt."""
    inhalte = _erzeuger().erzeuge_inhalte()
    assert set(inhalte) == DATEIEN
    abweichend = [
        datei for datei, soll in sorted(inhalte.items())
        if not (REPO / datei).is_file() or (REPO / datei).read_text(encoding="utf-8") != soll
    ]
    assert not abweichend, (
        f"weicht von der Python-Quelle ab oder fehlt: {abweichend}; neu erzeugen mit "
        "`uv run python -m scripts.generate_go_metrik_wissen`")
    assert _erzeuger().pruefe() == []


def test_keine_generated_datei_ohne_erzeuger():
    """Eine von Hand gepflegte ``.generated.``-Datei waere fuer die Ratsche unsichtbar."""
    gefunden = {
        p.relative_to(REPO).as_posix()
        for wurzel in ("internal", "cmd") for p in (REPO / wurzel).rglob("*.generated.*")
    }
    assert gefunden == DATEIEN | ANDERER_ERZEUGER


# ------------------------------------------- Gegenprobe: Quelle ohne Neuerzeugung

def _schwelle(mp):
    import app.metric_catalog as mc
    neu = [replace(m, default_change_threshold=21.0) if m.id == "gust" else m
           for m in mc._METRICS]
    mp.setattr(mc, "_METRICS", neu)
    mp.setattr(mc, "_METRICS_BY_ID", {m.id: m for m in neu})


def _einheit(mp):
    import services.weather_change_detection as wcd
    tabelle = wcd._ALERTABLE_METRIC_EINHEIT_SCHWEREGRAD
    mp.setitem(tabelle, "wind_gust", ("m/s", tabelle["wind_gust"][1]))


def _schweregrad(mp):
    import services.weather_change_detection as wcd
    tabelle = wcd._ALERTABLE_METRIC_EINHEIT_SCHWEREGRAD
    mp.setitem(tabelle, "wind_gust", (tabelle["wind_gust"][0], tabelle["temperature_max"][1]))


def _alarm_name(mp):
    import app.models as models
    namen = {m.name: m.value for m in models.AlertMetric} | {"NEUE_GROESSE": "neue_groesse"}
    mp.setattr(models, "AlertMetric", Enum("AlertMetric", namen, type=str))


def _alt_schluessel(mp):
    import app.metric_catalog as mc
    mp.setitem(mc.ALARM_ALT_SCHLUESSEL, "wind_chill_min_c", "wind_chill")


def _aggregation(mp):
    from output.renderers.compare_metric_catalog import COMPARE_METRIC_CATALOG
    erster = next(e for e in COMPARE_METRIC_CATALOG if e["metric_id"] == "humidity")
    mp.setitem(erster, "aggregation", "max")


def _parameter(mp):
    import providers.openmeteo as om
    mp.setattr(om, "FORECAST_HOURLY_PARAMS", [*om.FORECAST_HOURLY_PARAMS, "snow_depth"])


@pytest.mark.parametrize(("aendern", "datei"), [
    pytest.param(_schwelle, MODEL, id="schwelle"),
    pytest.param(_einheit, MODEL, id="einheit"),
    pytest.param(_schweregrad, MODEL, id="schweregrad"),
    pytest.param(_alarm_name, MODEL, id="alarm_name"),
    pytest.param(_alt_schluessel, STORE, id="alt_schluessel"),
    pytest.param(_aggregation, HANDLER, id="aggregation"),
    pytest.param(_parameter, OPENMETEO, id="parameter"),
])
def test_geaenderte_quelle_ohne_neuerzeugung_nennt_die_datei(
        monkeypatch, tmp_path, aendern, datei):
    """AC-2: genau die Datei, deren Quelle sich geaendert hat, wird gemeldet."""
    gen = _erzeuger()
    gen.schreibe(tmp_path)
    assert gen.pruefe(tmp_path) == []
    aendern(monkeypatch)
    assert _genannt(gen.pruefe(tmp_path)) == {datei}


# --------------------------------------------------- Gegenprobe: Datei verfaelscht

@pytest.mark.parametrize(("datei", "alt", "neu"), [
    pytest.param(MODEL, '"wind_gust"', '"wind_gusts"', id="model"),
    pytest.param(STORE, '"wind_change"', '"wind_gust"', id="store"),
    pytest.param(HANDLER, '"sum"', '"max"', id="handler"),
    pytest.param(OPENMETEO, '"cape"', '"capes"', id="openmeteo"),
])
def test_verfaelschte_oder_fehlende_datei_wird_genannt(tmp_path, datei, alt, neu):
    """AC-2: auch die von Hand geaenderte oder geloeschte Datei wird gemeldet."""
    gen = _erzeuger()
    gen.schreibe(tmp_path)
    pfad = tmp_path / datei
    text = pfad.read_text(encoding="utf-8")
    assert alt in text, f"{datei}: {alt} fehlt"
    pfad.write_text(text.replace(alt, neu, 1), encoding="utf-8")
    assert _genannt(gen.pruefe(tmp_path)) == {datei}
    pfad.unlink()
    assert _genannt(gen.pruefe(tmp_path)) == {datei}


# --------------------------------------- AC-4: die Anfrageliste des Python-Anbieters

def _hauptabfrage(bauen) -> list[str]:
    netz = OpenMeteo()
    _abruf(bauen, netz, ALPEN, cache=_cache_eintraege(mit_schneefall=True))
    return next(groessen for pfad, groessen in netz.abrufe if pfad == ICON)


def test_python_anfrage_unveraendert(anbieter):  # noqa: F811
    """Festgehaltenes Verhalten (vor und nach dem Umbau gruen): Inhalt und Folge."""
    assert _hauptabfrage(anbieter) == ANFRAGELISTE


def test_python_anfrage_nutzt_die_benannte_liste(monkeypatch, anbieter):  # noqa: F811
    """Die Liste, aus der Go erzeugt wird, ist die, die Python wirklich anfragt."""
    import providers.openmeteo as om
    assert list(om.FORECAST_HOURLY_PARAMS) == ANFRAGELISTE
    gekuerzt = [p for p in ANFRAGELISTE if p != "dewpoint_2m"]
    monkeypatch.setattr(om, "FORECAST_HOURLY_PARAMS", gekuerzt)
    assert _hauptabfrage(anbieter) == gekuerzt
