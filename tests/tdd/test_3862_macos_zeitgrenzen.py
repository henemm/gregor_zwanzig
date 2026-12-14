"""#3862: macOS-Testlauf, Zeitgrenzen und Warteschlange.

Spec: docs/specs/modules/macos_test_zeitgrenzen.md

- AC-1..AC-3: reine Funktion ``skaliere_timeout`` (darwin x3, sonst unveraendert,
  0/None bleiben ausgeschaltet).
- AC-4/AC-5: Anwendung auf ECHTE pytest-Items (``pytest.Function`` aus diesem
  Modul), wie sie der Collection-Hook in ``tests/conftest.py`` aufruft: auf
  darwin ein vorangestellter ``timeout``-Marker mit skaliertem Wert und
  durchgereichtem ``method``; auf Linux bleibt die Marker-Liste unveraendert.
- AC-6: der Test-HTTP-Server ``_Server`` nimmt 12 gleichzeitige Verbindungen an,
  ohne dass ``serve_forever`` laeuft (Backlog 128 statt Default 5).
"""

from __future__ import annotations

import errno
import select
import socket
import time

import pytest

from tests.tdd.test_dwd_thunder_parallel_fetch import _Handler, _Server


def _skaliere():
    from tests.helpers.plattform_timeout import skaliere_timeout

    return skaliere_timeout


def _wende_an():
    from tests.helpers.plattform_timeout import wende_plattform_timeouts_an

    return wende_plattform_timeouts_an


# ---------------------------------------------------------------------------
# AC-1 bis AC-3: reine Funktion
# ---------------------------------------------------------------------------

def test_ac1_linux_bleibt_unveraendert():
    """AC-1: Given skaliere_timeout / When Plattform linux mit 30 bzw. 120 s /
    Then unveraendert 30 bzw. 120 (Linux/CI behalten ihre Pruefschaerfe)."""
    skaliere = _skaliere()
    assert skaliere(30, "linux") == 30
    assert skaliere(120, "linux") == 120


def test_ac2_darwin_verdreifacht():
    """AC-2: Given skaliere_timeout / When Plattform darwin / Then 30 -> 90 und
    ein Marker-Wert 120 -> 360."""
    skaliere = _skaliere()
    assert skaliere(30, "darwin") == 90
    assert skaliere(120, "darwin") == 360


def test_ac3_ausgeschaltete_grenze_bleibt_aus():
    """AC-3: Given Timeout 0 oder None (ausgeschaltet) / When darwin / Then bleibt
    0 bzw. None, keine kuenstliche Grenze."""
    skaliere = _skaliere()
    assert skaliere(0, "darwin") == 0
    assert skaliere(None, "darwin") is None


# ---------------------------------------------------------------------------
# AC-4 / AC-5: Anwendung auf echte Items
# ---------------------------------------------------------------------------

def _beispiel_ohne_marker():  # wird nur als Item-Vorlage gesammelt, nie ausgefuehrt
    pass


@pytest.mark.timeout(120, method="thread")
def _beispiel_mit_marker():  # wird nur als Item-Vorlage gesammelt, nie ausgefuehrt
    pass


def _beispiel_items(request):
    modul = request.node.parent
    return [
        pytest.Function.from_parent(modul, name="_beispiel_ohne_marker"),
        pytest.Function.from_parent(modul, name="_beispiel_mit_marker"),
    ]


def _marker_bild(item):
    return [(m.name, m.args, dict(m.kwargs)) for m in item.iter_markers()]


def test_ac4_darwin_setzt_skalierte_marker(request):
    """AC-4: Given macOS, globaler timeout 30 und ein Test mit
    @pytest.mark.timeout(120, method="thread") / When die Items behandelt werden /
    Then wirkt global 90 s, beim Marker-Test 360 s, und method="thread" bleibt."""
    ohne, mit = _beispiel_items(request)
    assert ohne.get_closest_marker("timeout") is None  # Ausgangszustand

    _wende_an()([ohne, mit], 30, "darwin")

    m_ohne = ohne.get_closest_marker("timeout")
    assert m_ohne is not None, "darwin: globaler Fall braucht einen eigenen Marker"
    assert m_ohne.args == (90,)

    m_mit = mit.get_closest_marker("timeout")
    assert m_mit.args == (360,)
    assert m_mit.kwargs.get("method") == "thread"


def test_ac5_linux_laesst_marker_unveraendert(request):
    """AC-5: Given Linux/CI / When die Items behandelt werden / Then ist die
    Marker-Liste jedes Items identisch zum Ausgangszustand."""
    items = _beispiel_items(request)
    vorher = [_marker_bild(i) for i in items]

    _wende_an()(items, 30, "linux")

    assert [_marker_bild(i) for i in items] == vorher
    assert items[1].get_closest_marker("timeout").args == (120,)


def test_ac4_konftest_hook_liefert_pruefschaerfe_auf_diesem_host(request):
    """AC-5 (Verdrahtung): im laufenden Linux-/CI-Lauf traegt dieser Test keinen
    vom Hook ergaenzten timeout-Marker -- die globale Grenze bleibt 30 s."""
    import sys

    if sys.platform == "darwin":
        pytest.skip("Pruefung der Linux-/CI-Seite")
    assert request.node.get_closest_marker("timeout") is None
    assert int(request.config.getini("timeout")) == 30


# ---------------------------------------------------------------------------
# AC-6: Warteschlange des Test-HTTP-Servers
# ---------------------------------------------------------------------------

def test_ac6_server_nimmt_zwoelf_gleichzeitige_verbindungen_an():
    """AC-6: Given _Server ohne serve_forever / When 12 nicht-blockierende
    Verbindungen gleichzeitig aufgebaut werden / Then sind alle 12 binnen 1 s
    etabliert, ohne Abbruch (Backlog 128 statt 5)."""
    server = _Server(("127.0.0.1", 0), _Handler, verzoegerung_s=0.0, regel=None)
    socks = []
    try:
        for _ in range(12):
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            s.setblocking(False)
            rc = s.connect_ex(server.server_address)
            assert rc in (0, errno.EINPROGRESS, errno.EWOULDBLOCK), rc
            socks.append(s)

        offen = set(socks)
        ende = time.monotonic() + 1.0
        while offen and time.monotonic() < ende:
            _, beschreibbar, _ = select.select([], list(offen), [], ende - time.monotonic())
            for s in beschreibbar:
                fehler = s.getsockopt(socket.SOL_SOCKET, socket.SO_ERROR)
                assert fehler == 0, f"Verbindungsabbruch: errno {fehler}"
                offen.discard(s)

        assert not offen, (
            f"{len(offen)} von 12 Verbindungen nach 1 s nicht etabliert "
            f"(request_queue_size={server.request_queue_size})"
        )
    finally:
        for s in socks:
            s.close()
        server.server_close()
