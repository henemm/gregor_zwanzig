"""Stundenausschluss im Ortsvergleich: Grund aus dem Katalog, Antwort je Sprache.

SPEC: docs/specs/modules/i18n_p12_python_ratsche_rest_2751.md AC-1 bis AC-3,
abgeloest durch docs/specs/modules/feat_3260_s6c_tote_reste_sperrliste.md
(#3819, AC-4): die Begruendungstexte ``hourlyNotSelectableReason`` samt
``HOURLY_EXCLUSION_REASON`` hatten keinen Leser und sind entfallen. Geprueft
bleibt, was die Bedienflaeche wirklich liest: welche Groessen stuendlich
gesperrt sind (aus dem Katalog) und dass der Endpunkt je Sprache dieselbe,
vollstaendige Antwort liefert.

Kern-Schicht: echter Katalog, echter FastAPI-Router per TestClient, kein Netz,
keine Mocks.
"""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.metric_catalog import get_all_metrics, stellen_sperre
from output.renderers.compare_hourly_metric_ids import (
    HOURLY_EXCLUDED_METRIC_IDS, hourly_selectable_metric_ids,
)
from output.renderers.compare_metric_catalog import get_compare_metric_catalog

_ENTFALLEN = ("hourlySelectable", "hourlyNotSelectableReason")


@pytest.fixture
def client() -> TestClient:
    from api.routers import compare

    app = FastAPI()
    app.include_router(compare.router)
    return TestClient(app)


def test_ac1_ausschluss_folgt_dem_katalog():
    """Gesperrt ist genau, was der Katalog an der Stelle ``hourly`` sperrt
    (Fenstergroessen und Sonnenstunden, Grund ``kein_stundenwert``)."""
    erwartet = {m.id for m in get_all_metrics()
                if stellen_sperre(m.id, "hourly", "compare") == "kein_stundenwert"}
    assert set(HOURLY_EXCLUDED_METRIC_IDS) == erwartet
    assert "sunshine" in erwartet and "wind_chill_day_low" in erwartet
    assert not erwartet & set(hourly_selectable_metric_ids())


def test_ac1_deutsch_gleich_ohne_und_mit_lang():
    assert get_compare_metric_catalog() == get_compare_metric_catalog(lang="de")


def test_ac2_katalog_englisch_und_deutsch_identisch_ohne_grundfelder():
    de = get_compare_metric_catalog(lang="de")
    en = get_compare_metric_catalog(lang="en")
    assert de and de == en
    mit_feld = [e["metric_id"] for e in de if any(f in e for f in _ENTFALLEN)]
    assert not mit_feld, mit_feld


def test_ac2_endpunkt_liefert_englisch(client):
    antwort = client.get("/api/compare/metrics", params={"lang": "en"})
    assert antwort.status_code == 200
    assert antwort.json()["metrics"] == get_compare_metric_catalog(lang="en")


@pytest.mark.parametrize("params", [{}, {"lang": "fr"}, {"lang": ""}, {"lang": "de"}])
def test_ac3_endpunkt_ohne_oder_mit_unbekannter_sprache_deutsch(client, params):
    antwort = client.get("/api/compare/metrics", params=params)
    assert antwort.status_code == 200
    assert antwort.json()["metrics"] == get_compare_metric_catalog()
