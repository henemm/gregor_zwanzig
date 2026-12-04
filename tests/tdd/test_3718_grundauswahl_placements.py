"""#3718: Grundauswahl des Laders an der Antwort ``GET /api/briefings/{id}/placements``.

SPEC: docs/specs/modules/fix_3718_reiter_grundauswahl_ohne_anzeige.md (Variante A2),
AC-1 bis AC-4 (Server-Seite) und AC-8 (zwei Nutzer).

Soll-Form des neuen Feldes (Route, ``kind=route``)::

    "grundauswahl": {"quelle": "display_config" | "weather_config" | "profil",
                     "metrics": [<metric_id>, ...]}   # gewaehlte Metriken in Lader-Folge

``metrics`` ist die Liste, die der ECHTE Lader (``app.loader.load_trip``, unveraendert,
Produktregel #3122/#3273) fuer diesen Trip liefert: ``display_config.metrics`` mit
``enabled`` in Lader-Folge. Der Lader ist hier das Soll, kein Spiegel der neuen Funktion;
zusaetzlich steht fuer das Profil ``wandern`` (und ``allgemein``) ein von Hand aus
``WEATHER_TEMPLATES`` (src/app/metric_catalog.py) abgelesenes Literal.

Kern-Schicht: echte Trip-JSONs in der isolierten Datenwurzel (tests/conftest.py), echter
Router per FastAPI-TestClient, kein Netz, kein Mock.

Lauf:
    uv run pytest tests/tdd/test_3718_grundauswahl_placements.py -v
"""
from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

NUTZER_A, NUTZER_B = "p3718-grund-a", "p3718-grund-b"

#: Von Hand aus ``WEATHER_TEMPLATES["wandern"]`` (metric_catalog.py) abgelesen.
WANDERN_VORLAGE = [
    "temperature", "temperature_night", "humidity", "wind", "gust", "precipitation",
    "rain_probability", "cloud_total", "sunshine", "uv_index",
]
#: Von Hand aus ``WEATHER_TEMPLATES["allgemein"]`` abgelesen.
ALLGEMEIN_VORLAGE = [
    "temperature", "temperature_night", "wind", "gust", "precipitation",
    "rain_probability", "cloud_total", "sunshine",
]
#: Altformat ``weather_config`` (Feature 2.6) und was ``_OLD_METRIC_MAP`` daraus macht (von Hand).
ALT_WC = ["temp_max_c", "wind_max_kmh", "precip_sum_mm"]
ALT_WC_SOLL = ["temperature", "wind", "precipitation"]

#: Eine gespeicherte Tabelle "Was steht wo" (so legt Go sie bei einem Trip ohne
#: ``display_config`` an: ``{"placements": {...}}``, #3122 B2b).
TABELLE = {"rows": [{"metric_id": "wind", "cells": {"email": {"state": "on"}}}]}


# ---------------------------------------------------------------------------
# Daten
# ---------------------------------------------------------------------------

def _root() -> Path:
    from app.loader import get_data_root

    return Path(get_data_root())


def _trip(user: str, kennung: str, **extra) -> Path:
    """Trip-JSON wie gespeichert; ``extra`` setzt ``display_config``,
    ``weather_config``, ``aggregation`` -- fehlt ein Schluessel, fehlt er wirklich."""
    daten = {
        "id": kennung, "name": "Trip " + kennung, "kind": "route",
        "stages": [{"id": "T1", "name": "Etappe 1", "date": "2026-07-14", "waypoints": [
            {"id": "W1", "name": "Start", "lat": 47.27, "lon": 11.40, "elevation_m": 600},
            {"id": "W2", "name": "Ziel", "lat": 47.29, "lon": 11.42, "elevation_m": 900}]}],
        **extra,
    }
    pfad = _root() / "users" / user / "briefings" / f"{kennung}.json"
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps(daten), encoding="utf-8")
    return pfad


def _wc(kennung: str) -> dict:
    return {"trip_id": kennung, "enabled_metrics": ALT_WC, "updated_at": "2026-01-01T00:00:00"}


def _lader_grundauswahl(user: str, kennung: str) -> list[str]:
    """Die Produktregel: was der unveraenderte Lader fuer diesen Trip waehlt."""
    from app.loader import get_data_root, load_trip

    trip = load_trip(kennung, data_dir=get_data_root(), user_id=user)
    assert trip is not None, "Messaufbau: Trip nicht geladen"
    return [m.metric_id for m in trip.display_config.metrics if m.enabled]


def _register_standard() -> list[str]:
    """Register-Standard der Mail fuer ``{}``/``metrics: []``/``null`` (von Hand, wie
    ``editor_standard.json`` Zustand ``altbestand_ohne_metrics``; mit abgeleiteten Kindern)."""
    return [
        "temperature", "wind", "gust", "precipitation", "thunder", "freezing_level",
        "visibility", "temperature_day_low", "temperature_day_high",
    ]


@pytest.fixture
def client():
    from api.routers import placements

    app = FastAPI()
    app.include_router(placements.router)
    return TestClient(app)


def _get(client, kennung, user=NUTZER_A, kind="route"):
    return client.get(f"/api/briefings/{kennung}/placements",
                      params={"kind": kind, "user_id": user})


def _grundauswahl(client, kennung, user=NUTZER_A) -> dict:
    antwort = _get(client, kennung, user)
    assert antwort.status_code == 200, antwort.text
    body = antwort.json()
    assert "grundauswahl" in body, (
        "Antwort traegt kein Feld 'grundauswahl' (#3718 A2); Schluessel: " + ", ".join(sorted(body)))
    g = body["grundauswahl"]
    assert isinstance(g, dict) and set(g) >= {"quelle", "metrics"}, f"Form falsch: {g!r}"
    return g


# ---------------------------------------------------------------------------
# AC-1 / AC-2: display_config fehlt bzw. nur placements -> Profil-Vorlage
# ---------------------------------------------------------------------------

def test_ac1_ohne_display_config_profil_wandern(client):
    _trip(NUTZER_A, "t3718-wandern", aggregation={"profile": "wandern"})
    lader = _lader_grundauswahl(NUTZER_A, "t3718-wandern")
    assert set(lader) == set(WANDERN_VORLAGE), "Messaufbau: Lader nimmt die Wandern-Vorlage"
    g = _grundauswahl(client, "t3718-wandern")
    assert g["quelle"] == "profil"
    assert g["metrics"] == lader, "metrics = Lader-Grundauswahl in Lader-Folge"
    assert sorted(g["metrics"]) == sorted(WANDERN_VORLAGE), "Literal-Soll aus WEATHER_TEMPLATES['wandern']"


def test_ac1_ohne_display_config_ohne_profil_allgemein(client):
    _trip(NUTZER_A, "t3718-allgemein")
    lader = _lader_grundauswahl(NUTZER_A, "t3718-allgemein")
    g = _grundauswahl(client, "t3718-allgemein")
    assert g["quelle"] == "profil"
    assert g["metrics"] == lader
    assert sorted(g["metrics"]) == sorted(ALLGEMEIN_VORLAGE)
    assert sorted(g["metrics"]) != sorted(_register_standard()), \
        "Messaufbau: Profil-Vorlage weicht vom Register-Standard ab (sonst vakuum)"


def test_ac2_nur_placements_profil_wandern(client):
    pfad = _trip(NUTZER_A, "t3718-nur-tab", aggregation={"profile": "wandern"},
                 display_config={"placements": TABELLE})
    vorher = pfad.read_bytes()
    lader = _lader_grundauswahl(NUTZER_A, "t3718-nur-tab")
    g = _grundauswahl(client, "t3718-nur-tab")
    assert g["quelle"] == "profil"
    assert g["metrics"] == lader
    assert sorted(g["metrics"]) == sorted(WANDERN_VORLAGE)
    assert pfad.read_bytes() == vorher, "GET schreibt nichts (AC-5, Server-Seite)"


# ---------------------------------------------------------------------------
# AC-3: weather_config ohne display_config -> Migration
# ---------------------------------------------------------------------------

def test_ac3_weather_config_ohne_display_config(client):
    _trip(NUTZER_A, "t3718-wc", aggregation={"profile": "wandern"}, weather_config=_wc("t3718-wc"))
    lader = _lader_grundauswahl(NUTZER_A, "t3718-wc")
    g = _grundauswahl(client, "t3718-wc")
    assert g["quelle"] == "weather_config"
    assert g["metrics"] == lader
    assert g["metrics"] == ALT_WC_SOLL


def test_ac3_weather_config_mit_nur_placements(client):
    _trip(NUTZER_A, "t3718-wc-tab", weather_config=_wc("t3718-wc-tab"),
          display_config={"placements": TABELLE})
    g = _grundauswahl(client, "t3718-wc-tab")
    assert g["quelle"] == "weather_config"
    assert g["metrics"] == _lader_grundauswahl(NUTZER_A, "t3718-wc-tab") == ALT_WC_SOLL


# ---------------------------------------------------------------------------
# AC-4: {} / metrics: [] / null -> Register-Standard, quelle display_config
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("name,dc", [
    ("leer", {}),
    ("leere-liste", {"metrics": []}),
    ("null", None),
])
def test_ac4_leere_anzeige_einstellung_register_standard(client, name, dc):
    kennung = f"t3718-{name}"
    # Profil wandern UND weather_config gesetzt: beides darf hier NICHT greifen.
    _trip(NUTZER_A, kennung, aggregation={"profile": "wandern"},
          weather_config=_wc(kennung), display_config=dc)
    lader = _lader_grundauswahl(NUTZER_A, kennung)
    g = _grundauswahl(client, kennung)
    assert g["quelle"] == "display_config"
    assert g["metrics"] == lader
    assert sorted(g["metrics"]) == sorted(_register_standard()), "Register-Standard wie die Mail"


def test_eigene_metrics_liste_quelle_display_config(client):
    dc = {"metrics": [{"metric_id": m, "enabled": True, "bucket": "primary", "order": i}
                      for i, m in enumerate(["wind", "precipitation", "gust"])]}
    _trip(NUTZER_A, "t3718-eigen", aggregation={"profile": "wandern"}, display_config=dc)
    g = _grundauswahl(client, "t3718-eigen")
    assert g["quelle"] == "display_config"
    assert g["metrics"] == _lader_grundauswahl(NUTZER_A, "t3718-eigen")
    assert set(g["metrics"]) >= {"wind", "precipitation", "gust"}



def test_altes_dateiformat_mit_trip_huelle_eigene_liste_quelle_display_config(client):
    """Altbestand im Format ``{"trip": {...}}`` (der Lader packt aus): die eigene Liste
    steht in der Huelle und gilt als ``display_config``, nicht als Profil-Vorlage."""
    dc = {"metrics": [{"metric_id": m, "enabled": True, "bucket": "primary", "order": i}
                      for i, m in enumerate(["wind", "gust"])]}
    pfad = _trip(NUTZER_A, "t3718-huelle", aggregation={"profile": "wandern"}, display_config=dc)
    pfad.write_text(json.dumps({"trip": json.loads(pfad.read_text(encoding="utf-8"))}), encoding="utf-8")
    lader = _lader_grundauswahl(NUTZER_A, "t3718-huelle")
    assert set(lader) >= {"wind", "gust"} and set(lader) != set(WANDERN_VORLAGE), \
        "Messaufbau: Lader liest die Huelle und nimmt die eigene Liste"
    g = _grundauswahl(client, "t3718-huelle")
    assert g["quelle"] == "display_config"
    assert g["metrics"] == lader

# ---------------------------------------------------------------------------
# AC-8: zwei Nutzer
# ---------------------------------------------------------------------------

def test_ac8_zwei_nutzer_fremder_trip_404_eigener_mit_grundauswahl(client):
    _trip(NUTZER_A, "t3718-nur-a", aggregation={"profile": "wandern"})
    fremd = _get(client, "t3718-nur-a", NUTZER_B)
    assert fremd.status_code == 404
    assert "grundauswahl" not in fremd.json() and "humidity" not in fremd.text, "keine Daten von A"

    # Gleiche Kennung bei beiden, verschiedene Profile: jeder bekommt seine eigene Grundauswahl.
    _trip(NUTZER_A, "t3718-gleich", aggregation={"profile": "wandern"})
    _trip(NUTZER_B, "t3718-gleich", aggregation={"profile": "allgemein"})
    a = _grundauswahl(client, "t3718-gleich", NUTZER_A)
    b = _grundauswahl(client, "t3718-gleich", NUTZER_B)
    assert sorted(a["metrics"]) == sorted(WANDERN_VORLAGE)
    assert sorted(b["metrics"]) == sorted(ALLGEMEIN_VORLAGE)
    assert a["metrics"] == _lader_grundauswahl(NUTZER_A, "t3718-gleich")
    assert b["metrics"] == _lader_grundauswahl(NUTZER_B, "t3718-gleich")
