"""TDD RED — Open-Meteo-Ensemble: Kontingentschutz (Issue #3834).

Spec: docs/specs/modules/fix_3834_ensemble_kontingent.md (AC-1 bis AC-8;
AC-9 = Bestandstest tests/tdd/test_egress_ensemble_host_freigabe.py).

Symptom: Gregor fragt das Ensemble ohne Cache mehrfach je Trip-Lauf ab und
nach einem 429 immer wieder neu; Kern-Tests erreichen den echten Host. Das
leert das Tageskontingent der gemeinsamen IP, dann bekommt auch Prod 429.

Beweisfuehrung ohne Mock-Theater: ein ECHTER lokaler HTTP-Ersatzserver
(``http.server`` im Thread auf 127.0.0.1, Port 0) zaehlt Aufrufe
thread-sicher, protokolliert die Query und liefert wahlweise die
aufgezeichnete Ensemble-Antwort, eine je Datumsfenster unterscheidbare
synthetische Antwort, 429 mit/ohne "Daily" und eine kuenstliche Verzoegerung.
Der Provider laeuft immer echt:
``OpenMeteoProvider(ensemble_base_host=f"http://127.0.0.1:{port}")``.
Zeit wird ueber die injizierbare Uhr ``ensemble_cache.set_clock`` vorgestellt
(kein ``patch()``).

Erwartete Schnittstelle des neuen Moduls ``providers.ensemble_cache``:
``reset()`` (Cache/Locks/Pause im SPEICHER leeren, Datei bleibt),
``set_clock(fn | None)``, ``PAUSE_FILENAME = "ensemble_pause.json"`` unter
``<Datenwurzel>/diagnostics/``; dazu ``enrichment_health.PATH_ENSEMBLE``.

AC-8 (Test-Riegel) — erwartete Ebene: Der Riegel sitzt in ``tests/conftest.py``
(autouse, nach Muster ``_install_mail_riegel``) auf
``httpx.HTTPTransport.handle_request`` UEBER dem Egress-Waechter, prueft den
Host der Request-URL und wirft fuer ``ensemble-api.open-meteo.com``
``EgressBlockedError`` mit Hinweis "#3834". Damit greift er fuer das
Provider-``httpx.Client`` (echter HTTPTransport), laesst 127.0.0.1/localhost
(Ersatzserver, ``ensemble_base_host``-Umlenkung) durch und beruehrt Tests
NICHT, die ``HTTPTransport.handle_request`` selbst VOR ``install_egress_guard``
durch einen Netzersatz ersetzen (test_egress_ensemble_host_freigabe.py, AC-9)
oder ``httpx.MockTransport`` verwenden (test_thunder_modelllauf_mehrheit.py) —
diese muessen gruen bleiben. Der RED-Lauf erreicht den echten Host nie: die
AC-8-Tests leiten ueber einen toten lokalen Proxy (127.0.0.1:1), ohne Riegel
gibt es also ConnectError statt EgressBlockedError.
"""
from __future__ import annotations

import json
import threading
import time
from datetime import date, datetime, timedelta, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import parse_qs, urlparse

import httpx
import pytest

from app.config import Location
from app.models import (
    ForecastMeta,
    GPXPoint,
    NormalizedTimeseries,
    Provider,
    SegmentWeatherData,
    SegmentWeatherSummary,
    TripSegment,
)

_FIXTURE_PATH = (
    Path(__file__).resolve().parents[1]
    / "fixtures"
    / "openmeteo_ensemble"
    / "wolayersee_2026-09-19_weather_code.json"
)

_WOLAYERSEE = Location(latitude=46.61, longitude=12.87, name="Wolayersee", elevation_m=1950)
_TAG_A = datetime(2026, 9, 19, 6, 0, tzinfo=timezone.utc)
_TAG_A_ENDE = datetime(2026, 9, 19, 18, 0, tzinfo=timezone.utc)
_TAG_B = datetime(2026, 9, 20, 6, 0, tzinfo=timezone.utc)
_TAG_B_ENDE = datetime(2026, 9, 20, 18, 0, tzinfo=timezone.utc)

# Feste Uhr: Vormittag UTC, weit weg von der Tagesgrenze.
_JETZT = datetime(2026, 12, 12, 10, 0, tzinfo=timezone.utc)

_ECHTER_HOST = "ensemble-api.open-meteo.com"
_TOTER_PROXY = "http://127.0.0.1:1"


# ---------------------------------------------------------------------------
# Lokaler Ersatzserver
# ---------------------------------------------------------------------------


def _synthetische_antwort(start: str, end: str, gewittercode: Dict[str, int]) -> dict:
    """Ensemble-Antwort fuer das angefragte Datumsfenster. Je Tag ist der
    Wettercode ALLER 30 Member gleich ``gewittercode[tag]`` (Default 0), so
    dass der Gewitteranteil je Tag eindeutig 100 oder 0 % ist."""
    d0 = date.fromisoformat(start)
    d1 = date.fromisoformat(end)
    times: List[str] = []
    codes: List[int] = []
    tag = d0
    while tag <= d1:
        for h in range(24):
            times.append(f"{tag.isoformat()}T{h:02d}:00")
            codes.append(gewittercode.get(tag.isoformat(), 0))
        tag += timedelta(days=1)
    hourly: Dict[str, list] = {"time": times}
    for m in range(1, 31):
        hourly[f"temperature_2m_member{m:02d}_icon_seamless_eps"] = [
            10.0 + m * 0.1 for _ in times
        ]
        hourly[f"precipitation_member{m:02d}_icon_seamless_eps"] = [
            0.1 * (m % 3) for _ in times
        ]
        hourly[f"weather_code_member{m:02d}_icon_seamless_eps"] = list(codes)
    return {"latitude": 46.61, "longitude": 12.87, "hourly": hourly}


class _Ersatzserver:
    """Echter HTTP-Server auf 127.0.0.1; zaehlt Aufrufe thread-sicher."""

    def __init__(self) -> None:
        self.modus = "fixture"  # fixture | synthetisch | leer | 500 | 429_daily | 429_short
        self.verzoegerung_s = 0.0
        self.gewittercode: Dict[str, int] = {}
        self.queries: List[Dict[str, List[str]]] = []
        self._lock = threading.Lock()
        self._fixture = json.loads(_FIXTURE_PATH.read_text())
        server = self

        class _Handler(BaseHTTPRequestHandler):
            def do_GET(self):  # noqa: N802
                teile = urlparse(self.path)
                with server._lock:
                    server.queries.append(parse_qs(teile.query))
                    modus = server.modus
                    verzoegerung = server.verzoegerung_s
                if verzoegerung:
                    time.sleep(verzoegerung)
                if modus == "429_daily":
                    self._antwort(429, {"error": True,
                                        "reason": "Daily API request limit exceeded. "
                                                  "Please try again tomorrow."})
                    return
                if modus == "429_short":
                    self._antwort(429, {"error": True,
                                        "reason": "Minutely API request limit exceeded. "
                                                  "Please try again in one minute."})
                    return
                if modus == "leer":
                    self._antwort(200, {})
                    return
                if modus == "500":
                    self._antwort(500, {"error": True})
                    return
                if modus == "synthetisch":
                    q = parse_qs(teile.query)
                    self._antwort(200, _synthetische_antwort(
                        q["start_date"][0], q["end_date"][0], server.gewittercode))
                    return
                self._antwort(200, server._fixture)

            def _antwort(self, status: int, payload: dict) -> None:
                body = json.dumps(payload).encode()
                self.send_response(status)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def log_message(self, *args):  # noqa: D401
                return

        self._httpd = ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._httpd.daemon_threads = True
        self.port = self._httpd.server_address[1]
        self._thread = threading.Thread(target=self._httpd.serve_forever, daemon=True)
        self._thread.start()

    @property
    def aufrufe(self) -> int:
        with self._lock:
            return len(self.queries)

    @property
    def host(self) -> str:
        return f"http://127.0.0.1:{self.port}"

    def stop(self) -> None:
        self._httpd.shutdown()
        self._httpd.server_close()


@pytest.fixture
def server():
    s = _Ersatzserver()
    try:
        yield s
    finally:
        s.stop()


@pytest.fixture
def cache(monkeypatch, tmp_path):
    """Leerer Cache und feste Uhr je Test (autouse-Reset kommt erst in
    Phase 6 in die conftest). Provider-Aufruflog in tmp_path."""
    from providers import ensemble_cache

    monkeypatch.setattr(
        "providers.openmeteo.DIAGNOSTICS_PATH", tmp_path / "openmeteo_calls.jsonl"
    )
    ensemble_cache.reset()
    ensemble_cache.set_clock(lambda: _JETZT)
    try:
        yield ensemble_cache
    finally:
        ensemble_cache.reset()
        ensemble_cache.set_clock(None)


def _provider(server: _Ersatzserver):
    from providers.openmeteo import OpenMeteoProvider

    return OpenMeteoProvider(ensemble_base_host=server.host)


def _pause_datei(ensemble_cache) -> Path:
    from app.loader import get_data_root

    return get_data_root() / "diagnostics" / ensemble_cache.PAUSE_FILENAME


def _ensemble_journal() -> List[dict]:
    from app.loader import get_data_root

    pfad = get_data_root() / "diagnostics" / "enrichment_calls.jsonl"
    if not pfad.exists():
        return []
    zeilen = [json.loads(z) for z in pfad.read_text().splitlines() if z.strip()]
    return [z for z in zeilen if z.get("path") == "ensemble"]


def _andere_schluessel() -> List[tuple]:
    """Fuenf voneinander verschiedene Schluessel (Ort, Hoehe, Datum)."""
    return [
        (Location(latitude=46.61, longitude=12.87, name="A", elevation_m=1950), _TAG_B, _TAG_B_ENDE),
        (Location(latitude=47.01, longitude=11.50, name="B", elevation_m=800), _TAG_A, _TAG_A_ENDE),
        (Location(latitude=46.611, longitude=12.87, name="C", elevation_m=1950), _TAG_A, _TAG_A_ENDE),
        (Location(latitude=46.61, longitude=12.87, name="D", elevation_m=2400), _TAG_A, _TAG_A_ENDE),
        (Location(latitude=45.00, longitude=7.00, name="E", elevation_m=None), _TAG_B, _TAG_B_ENDE),
    ]


# ---------------------------------------------------------------------------
# AC-1: Cache — gleicher Schluessel, ein Netzaufruf
# ---------------------------------------------------------------------------


def test_ac1_gleicher_schluessel_mehrfach_ein_netzaufruf(server, cache):
    """GIVEN ein Ersatzserver, der Ensemble-Aufrufe zaehlt
    WHEN derselbe Punkt mit gleicher Hoehe und gleichem Zeitfenster viermal
         nacheinander abgerufen wird (auch ueber neue Provider-Instanzen,
         wie get_provider() sie je Aufruf liefert)
    THEN geht genau 1 Netzaufruf raus und alle Aufrufe liefern dieselben Werte.
    """
    ergebnisse = [
        _provider(server)._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE)
        for _ in range(4)
    ]

    assert server.aufrufe == 1, (
        f"{server.aufrufe} Netzaufrufe fuer denselben Schluessel — erwartet 1 (Cache)."
    )
    assert ergebnisse[0], "Erster Abruf lieferte keine Ensemble-Werte."
    for e in ergebnisse[1:]:
        assert e == ergebnisse[0], "Gecachter Abruf liefert andere Werte als der erste."


def _segment(start: datetime, ende: datetime, lat: float = 46.61, lon: float = 12.87) -> TripSegment:
    return TripSegment(
        segment_id=1,
        start_point=GPXPoint(lat=lat - 0.05, lon=lon - 0.05, elevation_m=1700),
        end_point=GPXPoint(lat=lat, lon=lon, elevation_m=1950),
        start_time=start,
        end_time=ende,
        duration_hours=(ende - start).total_seconds() / 3600,
        distance_km=10.0,
        ascent_m=400,
        descent_m=100,
    )


def _seg_wetter(seg: TripSegment) -> SegmentWeatherData:
    meta = ForecastMeta(provider=Provider.OPENMETEO, model="test", grid_res_km=1.0)
    return SegmentWeatherData(
        segment=seg,
        timeseries=NormalizedTimeseries(meta=meta, data=[]),
        aggregated=SegmentWeatherSummary(),
        fetched_at=datetime.now(timezone.utc),
        provider="openmeteo",
    )


def _scheduler_klasse():
    """Echte Unterklasse (kein Mock, Muster _briefing_parallel_fixtures):
    nur ``_fetch_weather`` liefert vorbereitete Segmentdaten, der
    Ensemble-Pfad (``_enrich_ensemble_for_trip`` -> Provider -> Netz) laeuft echt."""
    from services.trip_report_scheduler import TripReportSchedulerService

    class _Dienst(TripReportSchedulerService):
        def _fetch_weather(self, segments, provider=None):
            return [_seg_wetter(s) for s in segments]

    return _Dienst


def _dienst():
    klasse = _scheduler_klasse()
    svc = klasse.__new__(klasse)
    svc._user_id = "default"
    return svc


def test_ac1_trip_lauf_mehrere_anreicherungen_selber_punkt_ein_aufruf(server, cache, monkeypatch):
    """GIVEN ein Trip-Lauf, dessen Briefing, Trend, Gewitter- und
         Wetterlage-Fallback dasselbe Etappenziel am selben Tag anreichern
    WHEN ``_enrich_ensemble_for_trip`` dafuer viermal laeuft (get_provider
         liefert jeweils eine NEUE Provider-Instanz mit Ersatzserver-Host)
    THEN verbraucht der Lauf genau 1 statt 4 Ensemble-Aufrufe.
    """
    from providers.openmeteo import OpenMeteoProvider

    monkeypatch.setattr(
        "providers.base.get_provider",
        lambda name: OpenMeteoProvider(ensemble_base_host=server.host),
    )
    svc = _dienst()
    for _ in range(4):
        wetter = [_seg_wetter(_segment(_TAG_A, _TAG_A_ENDE))]
        svc._enrich_ensemble_for_trip(None, wetter)

    assert server.aufrufe == 1, (
        f"Trip-Lauf verbrauchte {server.aufrufe} Ensemble-Aufrufe fuer denselben "
        "Punkt+Tag — erwartet 1."
    )


# ---------------------------------------------------------------------------
# AC-2: Single-Flight
# ---------------------------------------------------------------------------


def test_ac2_parallele_threads_gleicher_schluessel_ein_aufruf(server, cache):
    """GIVEN ein Ersatzserver mit 0,5 s Antwortverzoegerung
    WHEN acht Threads gleichzeitig (Barriere) denselben Schluessel abrufen
    THEN geht genau 1 Netzaufruf raus und alle Threads erhalten dasselbe,
         nicht-leere Ergebnis.
    """
    server.verzoegerung_s = 0.5
    n = 8
    barriere = threading.Barrier(n)
    ergebnisse: List[Optional[dict]] = [None] * n
    fehler: List[BaseException] = []

    def _lauf(i: int) -> None:
        try:
            p = _provider(server)
            barriere.wait(timeout=5)
            ergebnisse[i] = p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE)
        except BaseException as e:  # noqa: BLE001
            fehler.append(e)

    threads = [threading.Thread(target=_lauf, args=(i,)) for i in range(n)]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=20)

    assert not fehler, f"Thread-Fehler: {fehler!r}"
    assert server.aufrufe == 1, (
        f"{server.aufrufe} parallele Netzaufrufe fuer denselben Schluessel — "
        "erwartet 1 (Single-Flight)."
    )
    assert ergebnisse[0], "Kein Thread erhielt Ensemble-Werte."
    assert all(e == ergebnisse[0] for e in ergebnisse), (
        "Nicht alle Threads erhielten das Ergebnis des ersten Abrufs."
    )


def test_ac2_parallele_etappen_abrufe_ein_aufruf(server, cache, monkeypatch):
    """GIVEN drei Etappen mit demselben Ziel und Tag, Ersatzserver mit 0,5 s
         Verzoegerung
    WHEN ``_abrufe_fuer_etappen`` sie parallel abruft (echter fetch_ordered)
    THEN loest das nur einen Ensemble-Netzaufruf aus und alle Etappen kommen
         ohne Fehler zurueck.
    """
    from providers.openmeteo import OpenMeteoProvider

    monkeypatch.setattr(
        "providers.base.get_provider",
        lambda name: OpenMeteoProvider(ensemble_base_host=server.host),
    )
    server.verzoegerung_s = 0.5
    svc = _dienst()
    vorbereitet = [
        (f"stage-{i}", [_segment(_TAG_A, _TAG_A_ENDE)], None) for i in range(3)
    ]

    ergebnis = svc._abrufe_fuer_etappen(vorbereitet)

    assert [grund for _item, _w, grund in ergebnis] == [None, None, None], ergebnis
    assert server.aufrufe == 1, (
        f"Parallele Etappen-Abrufe loesten {server.aufrufe} Ensemble-Aufrufe aus — "
        "erwartet 1."
    )


# ---------------------------------------------------------------------------
# AC-3: anderer Schluessel -> eigener Aufruf, richtiges Zeitfenster
# ---------------------------------------------------------------------------


def test_ac3_anderes_datum_eigener_aufruf_gewitteranteil_aus_richtigem_fenster(server, cache):
    """GIVEN Tag A mit Gewittercode 95 bei allen Membern (100 %), Tag B ohne
         Gewitter (0 %), Tag A bereits gecacht
    WHEN Tag B angefragt wird
    THEN gibt es einen eigenen Netzaufruf mit start_date/end_date von Tag B,
         alle Stunden des Ergebnisses liegen in Tag B und der Gewitteranteil
         ist 0 — nie der 100-%-Wert aus der Antwort fuer Tag A (#1983).
    """
    server.modus = "synthetisch"
    server.gewittercode = {"2026-09-19": 95, "2026-09-20": 0}
    p = _provider(server)

    a = p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE)
    b = p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_B, _TAG_B_ENDE)
    a2 = p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE)

    assert server.aufrufe == 2, f"{server.aufrufe} Aufrufe — erwartet 2 (je Tag einer)."
    assert server.queries[1]["start_date"] == ["2026-09-20"]
    assert server.queries[1]["end_date"] == ["2026-09-20"]
    assert a and {ts.date() for ts in a} == {date(2026, 9, 19)}
    assert {s.thunder_member_share_pct for s in a.values()} == {100}
    assert b, "Tag B lieferte keine Werte."
    assert {ts.date() for ts in b} == {date(2026, 9, 20)}, (
        "Ergebnis fuer Tag B enthaelt Stunden eines anderen Tages."
    )
    assert {s.thunder_member_share_pct for s in b.values()} == {0}, (
        "Gewitteranteil fuer Tag B stammt aus der Antwort fuer Tag A."
    )
    assert a2 == a, "Tag A nach Tag B liefert andere Werte als der erste Abruf."


@pytest.mark.parametrize(
    "anders",
    [
        Location(latitude=46.611, longitude=12.87, name="3. Dezimale", elevation_m=1950),
        Location(latitude=46.61, longitude=12.871, name="3. Dezimale lon", elevation_m=1950),
        Location(latitude=46.61, longitude=12.87, name="Hoehe +1", elevation_m=1951),
        Location(latitude=46.61, longitude=12.87, name="ohne Hoehe", elevation_m=None),
    ],
    ids=["lat_3_dezimale", "lon_3_dezimale", "hoehe_gerundet_anders", "hoehe_fehlt"],
)
def test_ac3_anderer_punkt_oder_hoehe_eigener_aufruf(server, cache, anders):
    """GIVEN ein bereits gecachter Abruf fuer Wolayersee (46.61/12.87, 1950 m)
    WHEN ein Punkt mit anderer 3. Dezimale oder anderer gerundeter Hoehe
         angefragt wird
    THEN gibt es einen eigenen Netzaufruf (Zaehler 2) und die Query traegt
         die neuen Koordinaten/Hoehe.
    """
    p = _provider(server)
    p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE)
    p._fetch_ensemble_spread(anders, _TAG_A, _TAG_A_ENDE)

    assert server.aufrufe == 2, (
        f"{server.aufrufe} Aufrufe — anderer Schluessel ({anders.name}) muss "
        "eigenen Netzaufruf ausloesen."
    )
    q = server.queries[1]
    assert float(q["latitude"][0]) == anders.latitude
    assert float(q["longitude"][0]) == anders.longitude
    if anders.elevation_m is None:
        assert "elevation" not in q
    else:
        assert int(q["elevation"][0]) == int(round(anders.elevation_m))


# ---------------------------------------------------------------------------
# AC-4: 429 Daily -> Pause bis 00:00 UTC fuer alle Schluessel
# ---------------------------------------------------------------------------


def test_ac4_429_daily_keine_weiteren_aufrufe_auch_fuer_andere_schluessel(server, cache):
    """GIVEN ein Ersatzserver antwortet mit 429 "Daily API request limit exceeded"
    WHEN ein Abruf scheitert und danach Abrufe fuer andere Schluessel folgen
         (auch kurz vor Mitternacht UTC)
    THEN bleibt der Zaehler bei 1 und alle Abrufe liefern {}.
    """
    server.modus = "429_daily"
    p = _provider(server)

    assert p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE) == {}
    assert server.aufrufe == 1

    server.modus = "fixture"  # auch eine jetzt gesunde Quelle wird nicht gefragt
    for loc, s, e in _andere_schluessel():
        assert p._fetch_ensemble_spread(loc, s, e) == {}
    assert p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE) == {}

    cache.set_clock(lambda: datetime(2026, 12, 12, 23, 59, 0, tzinfo=timezone.utc))
    assert p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_B, _TAG_B_ENDE) == {}

    assert server.aufrufe == 1, (
        f"Nach 429-Daily gingen {server.aufrufe - 1} weitere Netzaufrufe raus — "
        "erwartet 0 bis 00:00 UTC."
    )


# ---------------------------------------------------------------------------
# AC-5: Pause uebersteht Neustart; fail-open bei Dateifehlern
# ---------------------------------------------------------------------------


def test_ac5_pause_uebersteht_neustart_und_endet_nach_mitternacht(server, cache):
    """GIVEN eine Tages-Pause ist aktiv (429 Daily um 10:00 UTC)
    WHEN Cache und Speicherzustand zurueckgesetzt werden (Neustart) und erneut
         abgerufen wird
    THEN liest der Provider die Pause aus diagnostics/ensemble_pause.json und
         sendet keinen Netzaufruf; nach 00:00 UTC geht wieder genau ein
         Aufruf raus und liefert Werte.
    """
    server.modus = "429_daily"
    _provider(server)._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE)
    assert server.aufrufe == 1
    assert _pause_datei(cache).exists(), (
        "Pause wurde nicht unter <Datenwurzel>/diagnostics/ persistiert."
    )

    server.modus = "fixture"
    cache.reset()  # Neustart-Simulation: Speicher leer, Datei bleibt
    cache.set_clock(lambda: _JETZT + timedelta(minutes=5))
    assert _provider(server)._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE) == {}
    assert server.aufrufe == 1, "Pause ging beim Neustart verloren — Netzaufruf trotz Pause."

    cache.reset()
    cache.set_clock(lambda: datetime(2026, 12, 13, 0, 0, 30, tzinfo=timezone.utc))
    ergebnis = _provider(server)._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE)
    assert server.aufrufe == 2, (
        f"Nach 00:00 UTC {server.aufrufe - 1} neue Aufrufe — erwartet genau 1."
    )
    assert ergebnis, "Nach Ablauf der Pause lieferte der Abruf keine Werte."


@pytest.mark.parametrize(
    "inhalt",
    ["{kaputt", "", '"nur ein string"', '{"until": "kein datum"}', "[]"],
    ids=["json_kaputt", "leer", "falscher_typ", "falsches_datum", "liste"],
)
def test_ac5_beschaedigte_pausedatei_fail_open(server, cache, inhalt):
    """GIVEN eine beschaedigte Pause-Datei unter diagnostics/ (Neustart)
    WHEN abgerufen wird
    THEN kein Absturz, normaler Netzaufruf (fail-open) mit Werten.
    """
    pfad = _pause_datei(cache)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(inhalt)
    cache.reset()
    cache.set_clock(lambda: _JETZT)

    ergebnis = _provider(server)._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE)

    assert server.aufrufe == 1, "Beschaedigte Pause-Datei blockiert den Abruf (nicht fail-open)."
    assert ergebnis


def test_ac5_pausedatei_waehrend_pause_beschaedigt_fail_open(server, cache):
    """GIVEN eine aktive Tages-Pause, deren Datei danach beschaedigt wird
    WHEN der Prozess neu startet (reset) und abruft
    THEN fail-open: genau ein normaler Netzaufruf, kein Absturz.
    """
    server.modus = "429_daily"
    _provider(server)._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE)
    assert server.aufrufe == 1
    _pause_datei(cache).write_text("\x00\x01 kein json")
    server.modus = "fixture"
    cache.reset()
    cache.set_clock(lambda: _JETZT)

    ergebnis = _provider(server)._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE)

    assert server.aufrufe == 2
    assert ergebnis


def test_ac5_fehlende_pausedatei_normaler_abruf(server, cache):
    """GIVEN keine Pause-Datei (frische Datenwurzel)
    WHEN abgerufen wird
    THEN normaler Netzaufruf mit Werten.
    """
    assert not _pause_datei(cache).exists()
    ergebnis = _provider(server)._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE)
    assert server.aufrufe == 1
    assert ergebnis


# ---------------------------------------------------------------------------
# AC-6: 429 kurz -> 15 Minuten Pause
# ---------------------------------------------------------------------------


def test_ac6_429_kurz_15_minuten_pause(server, cache):
    """GIVEN ein Ersatzserver antwortet mit 429 ohne "Daily"
    WHEN ein Abruf scheitert
    THEN bei +14 min (gleicher und anderer Schluessel) kein Netzaufruf,
         bei +16 min genau ein Netzaufruf mit Werten.
    """
    server.modus = "429_short"
    p = _provider(server)
    assert p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE) == {}
    assert server.aufrufe == 1

    server.modus = "fixture"
    cache.set_clock(lambda: _JETZT + timedelta(minutes=14))
    assert p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE) == {}
    assert p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_B, _TAG_B_ENDE) == {}
    assert server.aufrufe == 1, "Netzaufruf waehrend der 15-Minuten-Pause."

    cache.set_clock(lambda: _JETZT + timedelta(minutes=16))
    ergebnis = p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE)
    assert server.aufrufe == 2, (
        f"Nach 15 min {server.aufrufe - 1} neue Aufrufe — erwartet genau 1."
    )
    assert ergebnis


# ---------------------------------------------------------------------------
# AC-7: Journal — genau ein Eintrag je Pause-Eintritt
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "modus,detail",
    [("429_daily", "429_daily"), ("429_short", "429_short")],
)
def test_ac7_journal_genau_ein_eintrag_je_pause(server, cache, modus, detail):
    """GIVEN eine 429-Pause tritt ein und es folgen viele blockierte Abrufe
    WHEN das Enrichment-Journal gelesen wird
    THEN steht genau 1 Eintrag path=ensemble, outcome=self_throttled,
         detail=429_daily bzw. 429_short.
    """
    from providers.enrichment_health import OUTCOME_SELF_THROTTLED, PATH_ENSEMBLE

    assert PATH_ENSEMBLE == "ensemble"
    server.modus = modus
    p = _provider(server)
    p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE)
    for _ in range(3):
        for loc, s, e in _andere_schluessel():
            p._fetch_ensemble_spread(loc, s, e)

    eintraege = _ensemble_journal()
    assert len(eintraege) == 1, (
        f"{len(eintraege)} Journal-Eintraege fuer den Pfad ensemble — erwartet "
        f"genau 1 beim Eintritt der Pause: {eintraege}"
    )
    assert eintraege[0]["outcome"] == OUTCOME_SELF_THROTTLED
    assert eintraege[0]["detail"] == detail
    assert server.aufrufe == 1


# ---------------------------------------------------------------------------
# AC-8: Test-Riegel fuer den echten Ensemble-Host
# ---------------------------------------------------------------------------


def test_ac8_riegel_sperrt_echten_ensemble_host():
    """GIVEN der Kern-Testlauf (kein live/staging-Marker)
    WHEN ein httpx-Client eine Anfrage an https://ensemble-api.open-meteo.com
         stellt (ueber toten lokalen Proxy, damit der RED-Lauf den echten Host
         nie erreicht)
    THEN wirft der Riegel EgressBlockedError mit Hinweis auf #3834 — nicht
         erst der Verbindungsfehler zum Proxy.
    """
    from app.egress_guard import EgressBlockedError

    with httpx.Client(proxy=_TOTER_PROXY, timeout=2) as client:
        with pytest.raises(EgressBlockedError) as exc:
            client.get(f"https://{_ECHTER_HOST}/v1/ensemble", params={"latitude": 46.61})
    assert "3834" in str(exc.value)


def test_ac8_riegel_stoppt_provider_mit_standard_host(monkeypatch, tmp_path):
    """GIVEN ein Provider mit Standard-Host ensemble-api.open-meteo.com
         (Client ueber toten lokalen Proxy, damit RED nie live geht)
    WHEN er seinen Ensemble-Abruf ausfuehrt
    THEN stoppt der Riegel den Zugriff (Aufruflog nennt #3834) und der
         Provider liefert best-effort {}.
    """
    from providers.openmeteo import OpenMeteoProvider

    log = tmp_path / "openmeteo_calls.jsonl"
    monkeypatch.setattr("providers.openmeteo.DIAGNOSTICS_PATH", log)
    provider = OpenMeteoProvider()
    provider._client = httpx.Client(proxy=_TOTER_PROXY, timeout=2)

    assert provider._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE) == {}
    zeilen = [json.loads(z) for z in log.read_text().splitlines() if z.strip()]
    fehler = [z.get("error") or "" for z in zeilen]
    assert any("3834" in f for f in fehler), (
        f"Provider-Abruf an {_ECHTER_HOST} wurde nicht vom Riegel gestoppt: {fehler}"
    )


def test_ac8_riegel_laesst_lokalen_ersatzserver_durch(server, tmp_path, monkeypatch):
    """GIVEN Riegel aktiv
    WHEN der Provider per ensemble_base_host auf 127.0.0.1 bzw. localhost
         umgelenkt ist
    THEN erreicht der Abruf den Ersatzserver und liefert Werte.
    (Regressionsschutz: der Riegel darf nicht pauschal httpx sperren.)
    """
    from providers.openmeteo import OpenMeteoProvider

    monkeypatch.setattr(
        "providers.openmeteo.DIAGNOSTICS_PATH", tmp_path / "openmeteo_calls.jsonl"
    )
    for host in (server.host, f"http://localhost:{server.port}"):
        ergebnis = OpenMeteoProvider(ensemble_base_host=host)._fetch_ensemble_spread(
            Location(latitude=46.61, longitude=12.87, name="x", elevation_m=1950 + len(host)),
            _TAG_A, _TAG_A_ENDE,
        )
        assert ergebnis, f"Umgelenkter Host {host} wurde blockiert."
    assert server.aufrufe == 2


# ---------------------------------------------------------------------------
# Cache-Lebensdauer und Groessengrenze (Spec Implementation Details 1)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("modus", ["leer", "500"])
def test_negativ_cache_leer_und_fehler_10_minuten(server, cache, modus):
    """GIVEN der Ersatzserver liefert eine leere Antwort bzw. HTTP 500
    WHEN derselbe Schluessel nach 9 min und nach 11 min erneut abgerufen wird
         (Quelle inzwischen gesund)
    THEN bei 9 min kein Netzaufruf ({} aus dem Negativ-Cache), bei 11 min
         genau ein neuer Aufruf mit Werten.
    """
    server.modus = modus
    p = _provider(server)
    assert p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE) == {}
    assert server.aufrufe == 1

    server.modus = "fixture"
    cache.set_clock(lambda: _JETZT + timedelta(minutes=9))
    assert p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE) == {}
    assert server.aufrufe == 1, "Leeres/fehlerhaftes Ergebnis nicht 10 min gecacht."

    cache.set_clock(lambda: _JETZT + timedelta(minutes=11))
    ergebnis = p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE)
    assert server.aufrufe == 2, "Negativ-Cache laeuft nicht nach 10 min ab."
    assert ergebnis


def test_erfolg_cache_3_stunden(server, cache):
    """GIVEN ein erfolgreicher Abruf
    WHEN derselbe Schluessel nach 2:59 h und nach 3:01 h erneut abgerufen wird
    THEN bei 2:59 h kein Netzaufruf (gleiche Werte), bei 3:01 h genau ein neuer.
    """
    p = _provider(server)
    erst = p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE)
    assert erst and server.aufrufe == 1

    cache.set_clock(lambda: _JETZT + timedelta(hours=2, minutes=59))
    assert p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE) == erst
    assert server.aufrufe == 1, "Erfolg nicht 3 h gecacht."

    cache.set_clock(lambda: _JETZT + timedelta(hours=3, minutes=1))
    assert p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE)
    assert server.aufrufe == 2, "Erfolgs-Cache laeuft nicht nach 3 h ab."


def _ort(i: int) -> Location:
    return Location(latitude=round(40.0 + i * 0.001, 3), longitude=12.87,
                    name=f"L{i}", elevation_m=1950)


def test_lru_grenze_256_aeltester_fliegt_kuerzlich_genutzter_bleibt(server, cache):
    """GIVEN 256 verschiedene Schluessel im Cache, Schluessel 0 danach erneut
         genutzt (Treffer)
    WHEN ein 257. Schluessel dazukommt
    THEN bleibt der kuerzlich genutzte Schluessel 0 im Cache (kein Netzaufruf),
         der nun aelteste Schluessel 1 ist verdraengt (neuer Netzaufruf).
    """
    p = _provider(server)
    for i in range(256):
        p._fetch_ensemble_spread(_ort(i), _TAG_A, _TAG_A_ENDE)
    assert server.aufrufe == 256

    p._fetch_ensemble_spread(_ort(0), _TAG_A, _TAG_A_ENDE)
    assert server.aufrufe == 256, "Schluessel 0 sollte noch gecacht sein."

    p._fetch_ensemble_spread(_ort(256), _TAG_A, _TAG_A_ENDE)
    assert server.aufrufe == 257

    p._fetch_ensemble_spread(_ort(0), _TAG_A, _TAG_A_ENDE)
    assert server.aufrufe == 257, "Kuerzlich genutzter Schluessel wurde verdraengt."

    p._fetch_ensemble_spread(_ort(1), _TAG_A, _TAG_A_ENDE)
    assert server.aufrufe == 258, (
        "Aeltester Schluessel nicht verdraengt — Cache waechst ueber 256 Eintraege."
    )


# ---------------------------------------------------------------------------
# Nachtrag Gegenpruefung (F001-F007)
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "start,ende,erwartet",
    [
        (_TAG_A - timedelta(days=1), _TAG_A_ENDE, ("2026-09-18", "2026-09-19")),
        (_TAG_A, _TAG_B_ENDE, ("2026-09-19", "2026-09-20")),
    ],
    ids=["nur_start_anders", "nur_end_anders"],
)
def test_f001_nur_start_oder_nur_end_anders_eigener_aufruf(server, cache, start, ende, erwartet):
    """GIVEN ein gecachter Abruf fuer Wolayersee, Fenster 19.09.-19.09.
    WHEN derselbe Punkt mit gleicher Hoehe abgerufen wird, nur start bzw. nur
         end anders
    THEN eigener Netzaufruf mit genau diesem Fenster (#1983).
    """
    p = _provider(server)
    p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE)
    p._fetch_ensemble_spread(_WOLAYERSEE, start, ende)

    assert server.aufrufe == 2, "Anderes Datumsfenster lieferte Werte aus dem Cache."
    q = server.queries[1]
    assert (q["start_date"][0], q["end_date"][0]) == erwartet


def test_f002_echte_uhr_pause_utc_hoechstens_24h(server, cache):
    """GIVEN die echte Uhr (kein set_clock) und ein 429 Daily
    WHEN die Pause eintritt
    THEN ist ihr Ende in der Pausedatei zeitzonenbehaftet in UTC, liegt in
         (jetzt, jetzt+24 h] und weitere Abrufe gehen nicht ans Netz.
    """
    cache.set_clock(None)
    server.modus = "429_daily"
    p = _provider(server)
    vorher = datetime.now(timezone.utc)
    assert p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE) == {}

    daten = json.loads(_pause_datei(cache).read_text())
    bis = datetime.fromisoformat(daten["until"])
    assert bis.tzinfo is not None and bis.utcoffset() == timedelta(0), (
        f"Pause-Ende nicht in UTC: {daten['until']!r}"
    )
    assert vorher < bis <= vorher + timedelta(hours=24, seconds=5)
    assert (bis.hour, bis.minute, bis.second) == (0, 0, 0), "Daily-Pause endet nicht um 00:00 UTC."

    server.modus = "fixture"
    assert p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_B, _TAG_B_ENDE) == {}
    cache.reset()  # Neustart: Pause muss aus der Datei weiter greifen
    assert p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_B, _TAG_B_ENDE) == {}
    assert server.aufrufe == 1


def test_f003_zwei_threads_429_gleichzeitig_ein_journaleintrag(server, cache):
    """GIVEN zwei Threads mit verschiedenen Schluesseln, Ersatzserver mit
         Verzoegerung antwortet beiden mit 429 Daily
    WHEN beide gleichzeitig abrufen
    THEN beide gehen ans Netz (2 Aufrufe), im Journal steht genau 1 Eintrag.
    """
    server.modus = "429_daily"
    server.verzoegerung_s = 0.5
    barriere = threading.Barrier(2)
    fehler: List[BaseException] = []
    orte = [_WOLAYERSEE, Location(latitude=47.01, longitude=11.5, name="B", elevation_m=800)]

    def _lauf(loc: Location) -> None:
        try:
            p = _provider(server)
            barriere.wait(timeout=5)
            p._fetch_ensemble_spread(loc, _TAG_A, _TAG_A_ENDE)
        except BaseException as e:  # noqa: BLE001
            fehler.append(e)

    threads = [threading.Thread(target=_lauf, args=(o,)) for o in orte]
    for t in threads:
        t.start()
    for t in threads:
        t.join(timeout=20)

    assert not fehler, fehler
    assert server.aufrufe == 2
    eintraege = _ensemble_journal()
    assert len(eintraege) == 1, f"{len(eintraege)} Journal-Eintraege bei zwei 429: {eintraege}"


def test_f004_veraendertes_ergebnis_veraendert_den_cache_nicht(server, cache):
    """GIVEN ein erfolgreicher Abruf
    WHEN der Aufrufer das zurueckgegebene Dict veraendert (beim Netzabruf und
         beim Cache-Treffer) und erneut abruft
    THEN liefert der Cache die unveraenderten Werte, ohne Netzaufruf.
    """
    p = _provider(server)
    erst = p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE)
    original = dict(erst)
    assert original
    erst.clear()

    zweit = p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE)
    assert zweit == original, "Veraenderung am Netzabruf-Ergebnis schlug in den Cache durch."
    zweit[next(iter(zweit))] = None
    zweit.pop(next(reversed(list(zweit))))

    dritt = p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE)
    assert dritt == original, "Veraenderung am Cache-Treffer schlug in den Cache durch."
    assert server.aufrufe == 1


def test_f005_pausedatei_nicht_schreibbar_pause_greift_trotzdem(server, cache):
    """GIVEN <Datenwurzel>/diagnostics ist eine Datei statt eines Ordners
    WHEN ein 429 Daily eintritt
    THEN kein Absturz, die Pause im Speicher blockiert weitere Abrufe.
    """
    import shutil

    from app.loader import get_data_root

    diag = get_data_root() / "diagnostics"
    if diag.is_dir():
        shutil.rmtree(diag)
    diag.parent.mkdir(parents=True, exist_ok=True)
    diag.write_text("kein ordner")

    server.modus = "429_daily"
    p = _provider(server)
    assert p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE) == {}
    server.modus = "fixture"
    for loc, s, e in _andere_schluessel():
        assert p._fetch_ensemble_spread(loc, s, e) == {}
    assert server.aufrufe == 1, "Pause im Speicher greift nicht, wenn die Datei fehlschlaegt."


def test_f005_pausedatei_mit_naivem_zeitstempel_fail_open(server, cache):
    """GIVEN eine Pausedatei mit naivem Zeitstempel (ohne Zeitzone), der nach
         jetzt liegt
    WHEN nach Neustart abgerufen wird
    THEN kein Absturz, normaler Netzaufruf mit Werten (fail-open).
    """
    pfad = _pause_datei(cache)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_text(json.dumps({"until": "2026-12-12T23:00:00", "detail": "429_daily"}))
    cache.reset()
    cache.set_clock(lambda: _JETZT)

    ergebnis = _provider(server)._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE)
    assert server.aufrufe == 1
    assert ergebnis


def test_f007_schluessel_locks_wachsen_nicht(server, cache):
    """GIVEN viele verschiedene Schluessel nacheinander abgerufen
    WHEN die Abrufe fertig sind
    THEN haelt das Modul keine Locks je Schluessel mehr (begrenzt, kein Leck).
    """
    p = _provider(server)
    for i in range(50):
        p._fetch_ensemble_spread(_ort(i), _TAG_A, _TAG_A_ENDE)
    assert server.aufrufe == 50
    assert len(cache._key_locks) == 0, (
        f"{len(cache._key_locks)} Schluessel-Locks nach 50 Abrufen — waechst unbegrenzt."
    )


def test_f005_pausedatei_ersetzen_scheitert_pause_und_journal_greifen(server, cache):
    """GIVEN der Pfad der Pausedatei ist ein Ordner (Ersetzen scheitert),
         diagnostics/ selbst ist beschreibbar
    WHEN ein 429 Daily eintritt
    THEN kein Absturz, die Pause im Speicher blockiert weitere Abrufe und
         der Journal-Eintrag wird trotzdem geschrieben (genau 1).
    """
    _pause_datei(cache).mkdir(parents=True, exist_ok=True)

    server.modus = "429_daily"
    p = _provider(server)
    assert p._fetch_ensemble_spread(_WOLAYERSEE, _TAG_A, _TAG_A_ENDE) == {}
    server.modus = "fixture"
    for loc, s, e in _andere_schluessel():
        assert p._fetch_ensemble_spread(loc, s, e) == {}
    assert server.aufrufe == 1
    eintraege = _ensemble_journal()
    assert len(eintraege) == 1 and eintraege[0]["detail"] == "429_daily", eintraege
