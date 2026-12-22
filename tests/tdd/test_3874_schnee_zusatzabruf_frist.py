"""#3874: Schneehöhen-Zusatzabruf mit kurzer Frist und Pause nach Ausfall.

SPEC: docs/specs/modules/fix_3874_schnee_zusatzabruf_frist.md (AC-1..AC-8)

Nutzersicht: Versände mit mehreren Alpen-Orten blockierten minutenlang, weil
jeder Ort bis zu 180 s auf einen hängenden Schneedienst wartete.

Kein Mock-Theater: echter lokaler HTTP-Server, echtes httpx, echtes tenacity.
Gemessen wird am Server (Anfragezähler), an der Zeitreihe und am Journal, also
dort, wo die Zusicherung wirkt. Einstieg ist überall `_enrich_snow`, der Weg des
Versands. Konstanten werden mit `raising=False` gesetzt, damit die Tests vor der
Umsetzung am Verhalten scheitern und nicht am fehlenden Namen.
"""
from __future__ import annotations

import importlib.util
import json
import socket
import sys
import threading
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlparse

import pytest
import tenacity

import providers.geosphere as geo
from app.models import ForecastDataPoint, ForecastMeta, NormalizedTimeseries, Provider
from providers.geosphere import GeoSphereProvider
from providers.openmeteo import OpenMeteoProvider

_ORT_A = (46.40, 12.52)
_ORT_B = (47.26, 11.39)
_ORT_C = (46.66, 12.74)
_OBERGRENZE_S = 12.0
_HAENGT = "haengt"  # schweigt bis `freigeben`, antwortet danach regulär
_WERKZEUG = Path(__file__).resolve().parents[2] / ".claude/tools/staging_befehl_pruefen.py"

_SCHNEE = {"features": [{"properties": {"parameters": {
    "snow_depth": {"data": [0.10, 0.42]}, "swe_tot": {"data": [10.0, 99.0]},
}}}]}


def _nwp() -> dict:
    jetzt = datetime.now(timezone.utc)
    return {
        "timestamps": [(jetzt + timedelta(hours=h)).strftime("%Y-%m-%dT%H:%M+00:00")
                       for h in range(1, 4)],
        "features": [{"properties": {"parameters": {"t2m": {"data": [1.0, 2.0, 3.0]}}}}],
    }


class _Schneedienst:
    """Lokaler Dienst: Verhalten (Status oder `_HAENGT`) umschaltbar, auch je Ort."""

    def __init__(self) -> None:
        self.verhalten: object = 200
        self.je_ort: dict[tuple, object] = {}
        self.verzoegerung = 0.0
        self.schnee_anfragen = 0
        self.freigeben = threading.Event()
        self.angekommen = threading.Event()
        dienst = self

        class _Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802 (http.server API)
                url = urlparse(self.path)
                if "snowgrid" not in url.path:
                    return self._antworte(200, _nwp())
                dienst.schnee_anfragen += 1
                lat, lon = parse_qs(url.query)["lat_lon"][0].split(",")
                was = dienst.je_ort.get((float(lat), float(lon)), dienst.verhalten)
                dienst.angekommen.set()
                if was == _HAENGT:
                    dienst.freigeben.wait(60)
                    was = 200
                time.sleep(dienst.verzoegerung)
                self._antworte(was, _SCHNEE if was == 200 else {})

            def _antworte(self, status, body):
                roh = json.dumps(body).encode()
                try:
                    self.send_response(status)
                    self.send_header("Content-Length", str(len(roh)))
                    self.end_headers()
                    self.wfile.write(roh)
                except OSError:
                    pass  # Gegenseite hat wegen ihrer Frist schon aufgelegt

            def log_message(self, *args):
                pass

        self.server = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self.url = f"http://127.0.0.1:{self.server.server_address[1]}"


@contextmanager
def _laufender_dienst():
    dienst = _Schneedienst()
    thread = threading.Thread(target=dienst.server.serve_forever, daemon=True)
    thread.start()
    try:
        yield dienst
    finally:
        dienst.freigeben.set()
        dienst.server.shutdown()
        dienst.server.server_close()
        thread.join(timeout=5)


@pytest.fixture
def dienst(monkeypatch):
    with _laufender_dienst() as d:
        monkeypatch.setattr(geo, "BASE_URL", d.url)
        yield d


@pytest.fixture
def schnell(monkeypatch):
    """Kurze Frist und keine Wartepausen, für Tests, die nicht die Dauer prüfen."""
    monkeypatch.setattr(geo, "SNOWGRID_ZUSATZ_FRIST_SECONDS", 0.5, raising=False)
    monkeypatch.setattr(geo, "TIMEOUT", 1.0)
    monkeypatch.setattr(GeoSphereProvider._request.retry, "wait", tenacity.wait_none())


def _reihe() -> NormalizedTimeseries:
    jetzt = datetime.now(timezone.utc)
    return NormalizedTimeseries(
        meta=ForecastMeta(provider=Provider.OPENMETEO, model="test", run=jetzt,
                          grid_res_km=2.0, interp="point_grid"),
        data=[ForecastDataPoint(ts=jetzt + timedelta(hours=h)) for h in range(3)],
    )


def _hole(ort=_ORT_A) -> NormalizedTimeseries:
    reihe = _reihe()
    OpenMeteoProvider()._enrich_snow(reihe, *ort, True)
    return reihe


def _schnee(reihe) -> list:
    return [dp.snow_depth_cm for dp in reihe.data]


def _journal() -> list[dict]:
    from app.loader import get_data_root

    pfad = get_data_root() / "diagnostics" / "enrichment_calls.jsonl"
    if not pfad.is_file():
        return []
    zeilen = [json.loads(z) for z in pfad.read_text().splitlines() if z.strip()]
    return [z for z in zeilen if z["path"] == "snowgrid"]


def _hole_im_hintergrund(ort, ziel: list) -> threading.Thread:
    t = threading.Thread(target=lambda: ziel.append(_hole(ort)), daemon=True)
    t.start()
    return t


# --- AC-1: Frist ------------------------------------------------------------


@pytest.mark.timeout(60)
@pytest.mark.parametrize("verhalten", [_HAENGT, 503])
def test_ac1_ausfall_kostet_hoechstens_zwoelf_sekunden(dienst, verhalten):
    """Mit den Produktionswerten; der Abruf läuft im Nebenthread, damit ein
    Überziehen als lesbarer Fehler endet und nicht als Timeout-Abbruch."""
    dienst.verhalten = verhalten
    ergebnis: list = []
    start = time.monotonic()
    thread = _hole_im_hintergrund(_ORT_A, ergebnis)
    thread.join(_OBERGRENZE_S)
    fertig, dauer = not thread.is_alive(), time.monotonic() - start

    dienst.verhalten = 200
    dienst.freigeben.set()
    thread.join(25)

    assert fertig, f"Zusatzabruf läuft nach {dauer:.1f}s noch, erlaubt sind {_OBERGRENZE_S}s"
    assert _schnee(ergebnis[0]) == [None] * 3


def test_ac1_ac2_produktionswerte():
    assert getattr(geo, "SNOWGRID_ZUSATZ_FRIST_SECONDS", None) == 5.0
    assert getattr(geo, "SNOWGRID_PAUSE_SECONDS", None) == 60.0


# --- AC-2/AC-3: Pause -------------------------------------------------------


@pytest.mark.timeout(30)
def test_ac2_zweiter_ort_fragt_waehrend_der_pause_nicht_an(dienst, schnell):
    dienst.verhalten = _HAENGT
    _hole(_ORT_A)
    vorher = dienst.schnee_anfragen
    assert vorher >= 1, "Der erste Abruf muss den Dienst erreicht haben"

    start = time.monotonic()
    reihe = _hole(_ORT_B)
    dauer = time.monotonic() - start

    assert dienst.schnee_anfragen == vorher, "Dienst wurde trotz Pause angefragt"
    assert dauer < 1.0
    assert _schnee(reihe) == [None] * 3


@pytest.mark.timeout(30)
def test_ac2_pause_liefert_leere_werte_statt_einer_ausnahme(dienst, schnell):
    """Direkt am Abruf, weil `_enrich_snow` jede Ausnahme verschluckt und ein
    werfender Pausenpfad dort nicht auffiele."""
    dienst.verhalten = 503
    _hole(_ORT_A)
    vorher = dienst.schnee_anfragen
    assert vorher >= 1, "Der erste Abruf muss den Dienst erreicht haben"

    assert GeoSphereProvider().fetch_snowgrid_zusatz(*_ORT_B) == (None, None)
    assert dienst.schnee_anfragen == vorher, "Dienst wurde trotz Pause angefragt"


@pytest.mark.timeout(30)
def test_ac3_nach_ablauf_der_pause_kommt_die_schneehoehe_zurueck(dienst, schnell, monkeypatch):
    monkeypatch.setattr(geo, "SNOWGRID_PAUSE_SECONDS", 1.0, raising=False)
    dienst.verhalten = 503
    _hole(_ORT_A)
    dienst.verhalten = 200
    assert _schnee(_hole(_ORT_B)) == [None] * 3, "Während der Pause kein Wert"

    time.sleep(1.1)
    vorher = dienst.schnee_anfragen
    assert _schnee(_hole(_ORT_B)) == [42.0] * 3
    assert _schnee(_hole(_ORT_C)) == [42.0] * 3
    assert dienst.schnee_anfragen == vorher + 2


@pytest.mark.timeout(30)
def test_ac3_erfolg_loescht_eine_laufende_pause(dienst, schnell, monkeypatch):
    """Ein schon laufender Abruf gelingt, nachdem ein anderer die Pause gesetzt
    hat: der Dienst lebt, also darf der nächste Ort sofort wieder fragen."""
    monkeypatch.setattr(geo, "SNOWGRID_ZUSATZ_FRIST_SECONDS", 10.0, raising=False)
    monkeypatch.setattr(geo, "TIMEOUT", 10.0)
    dienst.je_ort = {_ORT_A: _HAENGT, _ORT_B: 503}
    ergebnis: list = []
    thread = _hole_im_hintergrund(_ORT_A, ergebnis)
    assert dienst.angekommen.wait(5)
    _hole(_ORT_B)
    vorher = dienst.schnee_anfragen
    assert _schnee(_hole(_ORT_C)) == [None] * 3, "Pause nach dem Ausfall fehlt"
    assert dienst.schnee_anfragen == vorher

    dienst.freigeben.set()
    thread.join(10)
    assert _schnee(ergebnis[0]) == [42.0] * 3
    assert _schnee(_hole(_ORT_C)) == [42.0] * 3


# --- AC-4: was als Ausfall zählt --------------------------------------------


@pytest.mark.timeout(30)
@pytest.mark.parametrize("verhalten, pause", [
    (429, False), (400, False), (404, False),
    (500, True), (503, True), (_HAENGT, True),
])
def test_ac4_nur_dienstausfall_startet_die_pause(dienst, schnell, verhalten, pause):
    dienst.verhalten = verhalten
    assert _schnee(_hole(_ORT_A)) == [None] * 3
    dienst.verhalten = 200
    vorher = dienst.schnee_anfragen
    reihe = _hole(_ORT_B)
    assert dienst.schnee_anfragen == vorher + (0 if pause else 1)
    assert _schnee(reihe) == [None if pause else 42.0] * 3


@pytest.mark.timeout(30)
def test_ac4_verbindungsfehler_startet_die_pause(dienst, schnell, monkeypatch):
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        toter_port = s.getsockname()[1]
    monkeypatch.setattr(geo, "BASE_URL", f"http://127.0.0.1:{toter_port}")
    _hole(_ORT_A)
    monkeypatch.setattr(geo, "BASE_URL", dienst.url)
    _hole(_ORT_B)
    assert dienst.schnee_anfragen == 0


@pytest.mark.timeout(30)
def test_ac4_erschoepftes_zeitbudget_startet_die_pause(dienst, schnell, monkeypatch):
    """503, dann eine Wartepause über die Frist hinaus: der nächste Versuch
    scheitert schon am Kopf-Check mit `ProviderRequestError`."""
    monkeypatch.setattr(GeoSphereProvider._request.retry, "wait", tenacity.wait_fixed(0.8))
    dienst.verhalten = 503
    _hole(_ORT_A)
    assert "Zeitbudget" in (_journal()[-1]["detail"] or ""), "Testaufbau trifft den Fall nicht"
    dienst.verhalten = 200
    vorher = dienst.schnee_anfragen
    _hole(_ORT_B)
    assert dienst.schnee_anfragen == vorher


# --- AC-5: Journal ----------------------------------------------------------


@pytest.mark.timeout(30)
def test_ac5_uebersprungener_abruf_steht_als_ausfall_im_journal(dienst, schnell):
    dienst.verhalten = 503
    _hole(_ORT_A)
    vorher = len(_journal())
    _hole(_ORT_B)
    neu = _journal()[vorher:]
    assert [z["outcome"] for z in neu] == ["unavailable"]
    assert "pause_nach_ausfall" in (neu[0]["detail"] or "")
    assert "pause_nach_ausfall" not in (_journal()[vorher - 1]["detail"] or "")


# --- AC-6: Grundvorhersage bleibt unberührt ---------------------------------


def _grundvorhersage() -> NormalizedTimeseries:
    return GeoSphereProvider().fetch_combined(*_ORT_A, include_cloud_layers=False)


@pytest.mark.timeout(30)
def test_ac6_grundvorhersage_beachtet_und_loescht_die_pause_nicht(dienst, schnell):
    dienst.verhalten = 503
    _hole(_ORT_A)
    dienst.verhalten = 200
    vorher = dienst.schnee_anfragen
    assert _schnee(_grundvorhersage()) == [42.0] * 3
    assert dienst.schnee_anfragen == vorher + 1
    _hole(_ORT_B)
    assert dienst.schnee_anfragen == vorher + 1, "Zusatzabruf muss weiter pausieren"


@pytest.mark.timeout(30)
def test_ac6_ausfall_in_der_grundvorhersage_setzt_keine_pause(dienst, schnell, monkeypatch):
    monkeypatch.setattr(geo, "FETCH_DEADLINE_SECONDS", 0.8)
    dienst.verhalten = _HAENGT
    assert _schnee(_grundvorhersage()) == [None] * 3
    dienst.verhalten = 200
    assert _schnee(_hole(_ORT_B)) == [42.0] * 3


@pytest.mark.timeout(30)
def test_ac6_grundvorhersage_behaelt_die_lange_frist(dienst, schnell, monkeypatch):
    assert geo.FETCH_DEADLINE_SECONDS == 180.0
    monkeypatch.setattr(geo, "SNOWGRID_ZUSATZ_FRIST_SECONDS", 0.1, raising=False)
    monkeypatch.setattr(geo, "TIMEOUT", 10.0)
    dienst.verzoegerung = 0.6
    assert _schnee(_grundvorhersage()) == [42.0] * 3


# --- AC-7: gesunder Dienst --------------------------------------------------


@pytest.mark.timeout(30)
def test_ac7_gesunder_dienst_liefert_die_schneehoehe(dienst):
    reihe = _hole()
    assert _schnee(reihe) == [42.0] * 3
    assert [dp.swe_kgm2 for dp in reihe.data] == [99.0] * 3
    assert _journal()[-1]["outcome"] == "ok"


# --- AC-8: Staging-Prüfwerkzeug ---------------------------------------------


@pytest.mark.timeout(30)
def test_ac8_pruefwerkzeug_wartet_laenger_als_die_server_grenze(dienst, monkeypatch):
    """Beobachtet die Zeitgrenze, mit der die echte Verbindung geöffnet wird."""
    spec = importlib.util.spec_from_file_location("staging_befehl_pruefen_3874", _WERKZEUG)
    werkzeug = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, spec.name, werkzeug)
    spec.loader.exec_module(werkzeug)

    grenzen: list = []
    echt = socket.create_connection

    def beobachtet(adresse, timeout=None, *args, **kwargs):
        grenzen.append(timeout)
        return echt(adresse, timeout, *args, **kwargs)

    monkeypatch.setattr(socket, "create_connection", beobachtet)
    status, _ = werkzeug.http_transport()("GET", f"{dienst.url}/api/x", {}, None)
    assert status == 200
    assert grenzen and grenzen[0] > 300
