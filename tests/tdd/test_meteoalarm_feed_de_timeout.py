"""TDD RED -- MeteoAlarm Deutschland: eigene, laengere Abruffrist (Issue #3833).

SPEC: docs/specs/modules/fix_3833_meteoalarm_de_timeout.md (AC-1 bis AC-4)

Befund: Der DE-Feed (~12 MB) braucht auf dem Server 8-35 s bis zu den
Antwortkoepfen; die allgemeine Frist ``TIMEOUT = 15.0`` reisst mit
``httpcore.ReadTimeout``. Der Fix fuehrt ``meteoalarm_feed.DE_TIMEOUT``
(connect 5 s, read 50 s) NUR fuer ``country == "DE"`` ein.

Kein Mock-Theater: der Abruf laeuft echt ueber ``httpx`` gegen einen echten
lokalen HTTP-Server (``http.server``), der seine Antwort verzoegert.
``FEED_BASE_URL`` wird auf diesen Server umgelenkt (Muster
``test_meteoalarm_feed_italien.py``), die Fristen werden als Modul-Attribute
skaliert (allgemein 1 s, DE read 3 s), damit der Test in Sekunden laeuft.
Localhost ist in der CI-Kernschicht erlaubt (``--allow-hosts=127.0.0.1``),
daher kein ``live``-Marker.

AC -> Test:
- AC-1 ``test_ac1_de_abruf_gelingt_trotz_verzoegerung_ueber_allgemeiner_frist``
- AC-2 ``test_ac2_at_abruf_bleibt_bei_allgemeiner_frist``
- AC-3 ``test_ac3_de_ohne_antwort_gibt_nach_de_frist_auf``
- AC-4 ``test_ac4_fristen_passen_in_mitflieger_wartezeit_und_go_budget`` (ohne Netz)
"""
from __future__ import annotations

import http.server
import json
import re
import threading
import time
from pathlib import Path

import httpx
import pytest

from services.official_alerts import meteoalarm_feed, warn_egress

_REPO_ROOT = Path(__file__).resolve().parents[2]

# Skalierte Fristen: Server-Verzoegerung liegt zwischen allgemeiner Frist und
# DE-Lesefrist (1 s < 2 s < 3 s).
_GENERAL_TIMEOUT_S = 1.0
_DE_READ_S = 3.0
_DELAY_BETWEEN_S = 2.0
_NO_ANSWER_S = 8.0
_TOLERANCE_S = 2.0

# Beobachteter laengster Einzel-Trip-Ueberhang (ADR-0038, Spec "Invarianten").
_LONGEST_TRIP_OVERHANG_S = 64.0
_TRANSFER_RESERVE_S = 10.0

_FEED_BODY = json.dumps({"warnings": []}).encode()


def _assert_pruefling_aus_diesem_baum() -> None:
    """#1409: der Pruefling muss aus dem Baum DIESER Testdatei stammen."""
    pruefling = Path(meteoalarm_feed.__file__).resolve()
    assert _REPO_ROOT in pruefling.parents, (
        f"Pruefling {pruefling} stammt nicht aus {_REPO_ROOT}"
    )


class _DelayedFeedServer:
    """Echter lokaler HTTP-Server, der jede Antwort um ``delay`` Sekunden
    verzoegert (Zeit vor den Antwortkoepfen, wie beim echten DE-Feed)."""

    def __init__(self, delay: float) -> None:
        delay_s = delay

        class _Handler(http.server.BaseHTTPRequestHandler):
            def do_GET(self) -> None:  # noqa: N802
                time.sleep(delay_s)
                try:
                    self.send_response(200)
                    self.send_header("Content-Type", "application/json")
                    self.send_header("Content-Length", str(len(_FEED_BODY)))
                    self.end_headers()
                    self.wfile.write(_FEED_BODY)
                except (BrokenPipeError, ConnectionResetError):
                    pass

            def log_message(self, *args) -> None:
                pass

        self._server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), _Handler)
        self._server.daemon_threads = True
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)

    @property
    def base_url(self) -> str:
        host, port = self._server.server_address[:2]
        return f"http://{host}:{port}"

    def __enter__(self) -> "_DelayedFeedServer":
        self._thread.start()
        return self

    def __exit__(self, *exc) -> None:
        self._server.shutdown()
        self._server.server_close()


@pytest.fixture
def skalierte_fristen(monkeypatch):
    """Fristen skalieren, Cache leeren. ``raising=False`` fuer ``DE_TIMEOUT``,
    damit der Test vor dem Fix am VERHALTEN scheitert, nicht am Setup."""
    _assert_pruefling_aus_diesem_baum()
    monkeypatch.setattr(meteoalarm_feed, "TIMEOUT", _GENERAL_TIMEOUT_S)
    monkeypatch.setattr(
        meteoalarm_feed, "DE_TIMEOUT",
        httpx.Timeout(connect=1.0, read=_DE_READ_S, write=1.0, pool=1.0),
        raising=False,
    )
    monkeypatch.setattr(meteoalarm_feed, "_cache", {})


def _abruf(country: str, base_url: str, monkeypatch) -> tuple[object, float]:
    monkeypatch.setattr(meteoalarm_feed, "FEED_BASE_URL", base_url)
    start = time.monotonic()
    feed = meteoalarm_feed._get_cached_feed(country)
    return feed, time.monotonic() - start


def test_ac1_de_abruf_gelingt_trotz_verzoegerung_ueber_allgemeiner_frist(
    skalierte_fristen, monkeypatch,
):
    """GIVEN Server antwortet nach 2 s (> allgemeine 1 s, < DE-read 3 s)
    WHEN Deutschland abgerufen wird THEN kommt der Feed an."""
    with _DelayedFeedServer(_DELAY_BETWEEN_S) as server:
        feed, _ = _abruf("DE", server.base_url, monkeypatch)
    assert feed == {"warnings": []}, (
        "DE-Abruf scheitert an der allgemeinen Frist, obwohl die Antwort "
        "innerhalb der DE-Lesefrist kam"
    )


def test_ac2_at_abruf_bleibt_bei_allgemeiner_frist(skalierte_fristen, monkeypatch):
    """GIVEN derselbe verzoegerte Server WHEN Oesterreich abgerufen wird
    THEN scheitert der Abruf an der allgemeinen Frist (nur DE ist verlaengert)."""
    with _DelayedFeedServer(_DELAY_BETWEEN_S) as server:
        feed, dauer = _abruf("AT", server.base_url, monkeypatch)
    assert feed is None, "AT darf nicht die verlaengerte DE-Frist bekommen"
    assert dauer < _DELAY_BETWEEN_S, f"AT wartete {dauer:.1f} s statt ~{_GENERAL_TIMEOUT_S} s"


def test_ac3_de_ohne_antwort_gibt_nach_de_frist_auf(skalierte_fristen, monkeypatch):
    """GIVEN Server antwortet nicht WHEN Deutschland abgerufen wird THEN gibt
    der Abruf nach der DE-Lesefrist (nicht frueher, nicht viel spaeter) auf."""
    with _DelayedFeedServer(_NO_ANSWER_S) as server:
        feed, dauer = _abruf("DE", server.base_url, monkeypatch)
    assert feed is None
    assert dauer >= _DE_READ_S - 0.5, (
        f"DE gab nach {dauer:.1f} s auf -- die DE-Lesefrist ({_DE_READ_S} s) greift nicht"
    )
    assert dauer <= _DE_READ_S + _TOLERANCE_S, (
        f"DE blockierte {dauer:.1f} s, mehr als Frist + Toleranz"
    )


def _go_alert_wait_budget_s() -> float:
    src = (_REPO_ROOT / "internal" / "scheduler" / "scheduler.go").read_text()
    m = re.search(r"alertWaitBudget:\s+(\d+)\s*\*\s*time\.Second", src)
    assert m, "alertWaitBudget nicht in internal/scheduler/scheduler.go gefunden"
    return float(m.group(1))


def test_ac4_fristen_passen_in_mitflieger_wartezeit_und_go_budget():
    """GIVEN die echten (unskalierten) Fristen WHEN die Zeitbudgets geprueft
    werden THEN passt DE in die Mitflieger-Wartezeit und ins Go-Budget."""
    from services.trip_alert import ALERT_RUN_DEADLINE_SECONDS

    _assert_pruefling_aus_diesem_baum()
    de = meteoalarm_feed.DE_TIMEOUT
    general = meteoalarm_feed.TIMEOUT
    assert isinstance(general, float) and general == 15.0
    assert isinstance(de, httpx.Timeout)
    assert de.read > general, "DE-Lesefrist muss laenger sein als die allgemeine"
    assert de.read >= 45.0, "DE-Lesefrist muss die gemessene Spitze (35 s) mit Reserve decken"
    assert de.connect <= 5.0, "Verbindungsaufbau soll kurz bleiben (toter Host)"

    assert de.connect + de.read + _TRANSFER_RESERVE_S <= warn_egress.WARN_FLIGHT_WAIT_TIMEOUT_S

    budget = _go_alert_wait_budget_s()
    assert (
        ALERT_RUN_DEADLINE_SECONDS + _LONGEST_TRIP_OVERHANG_S + (de.read - general)
        <= budget
    ), f"ADR-0038: Alarmlauf + Ueberhang + DE-Fristzuwachs > Go-Budget {budget} s"
