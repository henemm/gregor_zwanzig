"""Issue #3903: das Ausfallmerkmal je Stunde ist ein internes Anzeigemerkmal.

Spec: docs/specs/modules/feat_3903_gewitter_ausfall_sichtbar.md

Der echte Endpunkt gegen lokale HTTP-Server: Open-Meteo antwortet 503, die
Grundvorhersage kommt vom DWD, alle Gewitterquellen sind tot. Die Reihe ist dann an
jeder Stunde markiert, die Antwort nach aussen traegt das Merkmal trotzdem nicht.
"""
from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from freezegun import freeze_time

from _dwd_neue_ablage import konstante_datei
from api.routers import forecast
from providers import dwd
from services.forecast import ForecastService
from tests.helpers.gewitterquellen import BERLIN, gewitterdienste
from tests.tdd.test_dwd_direct_fallback import _total_outage_seam

pytestmark = pytest.mark.timeout(120)


def test_antwort_nennt_das_ausfallmerkmal_der_stunden_nicht(monkeypatch, tmp_path):
    app = FastAPI()
    app.include_router(forecast.router)
    with freeze_time("2026-12-16T13:20:00+00:00", tick=True), \
            gewitterdienste(monkeypatch) as dienste, \
            _total_outage_seam(monkeypatch, tmp_path) as (anbieter, _om, _diag):
        dienste.de.daten = lambda a: (
            konstante_datei(dienste.de.gitter, 5.0) if a.param in dwd.PARAMS else None)
        intern = ForecastService(anbieter).get_forecast(BERLIN, hours_ahead=24)
        antwort = TestClient(app).get("/forecast", params={
            "lat": BERLIN.latitude, "lon": BERLIN.longitude, "hours": 24})

    assert intern.data and all(dp.thunder_gap for dp in intern.data), "Aufbau: nicht markiert"
    assert antwort.status_code == 200, antwort.text
    punkte = antwort.json()["data"]
    assert len(punkte) == len(intern.data)
    assert [p["t2m_c"] for p in punkte] == [dp.t2m_c for dp in intern.data]
    assert "thunder_gap" not in antwort.text
