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


# ---------------------------------------------------------------------------
# Fix-Runde (Adversary F001-F004)
# ---------------------------------------------------------------------------

@pytest.mark.timeout(10, "thread")
def _beispiel_positional():  # wird nur als Item-Vorlage gesammelt, nie ausgefuehrt
    pass


@pytest.mark.timeout(0)
def _beispiel_aus():  # wird nur als Item-Vorlage gesammelt, nie ausgefuehrt
    pass


def _item(request, name):
    return pytest.Function.from_parent(request.node.parent, name=name)


def _erwarteter_grundwert(config):
    """Vorrang wie pytest-timeout: --timeout, PYTEST_TIMEOUT, ini."""
    import os

    for roh in (config.getoption("timeout", None),
                os.environ.get("PYTEST_TIMEOUT"),
                config.getini("timeout")):
        if roh is not None and str(roh).strip() != "":
            return float(roh)
    return None


def test_f001_f004_config_weg_darwin(request):
    """F001/F004: Given das echte request.config / When wende_auf_config_an auf
    darwin / Then Grundwert nach pytest-timeout-Vorrang (hier 30), global x3,
    Marker 120 -> 360 mit method="thread"."""
    from tests.helpers.plattform_timeout import (
        ermittle_grundwert,
        wende_auf_config_an,
    )

    erwartet = _erwarteter_grundwert(request.config)
    assert ermittle_grundwert(request.config) == erwartet
    if request.config.getoption("timeout", None) is None:
        import os

        if not os.environ.get("PYTEST_TIMEOUT"):
            assert erwartet == 30

    ohne, mit = _beispiel_items(request)
    wende_auf_config_an(request.config, [ohne, mit], "darwin")

    assert ohne.get_closest_marker("timeout").args == (erwartet * 3,)
    m_mit = mit.get_closest_marker("timeout")
    assert m_mit.args == (360,)
    assert m_mit.kwargs.get("method") == "thread"


def test_f001_config_weg_linux_unveraendert(request):
    """F001: Given das echte request.config / When wende_auf_config_an auf linux
    / Then bleiben die Marker aller Items unveraendert."""
    from tests.helpers.plattform_timeout import wende_auf_config_an

    items = _beispiel_items(request)
    vorher = [_marker_bild(i) for i in items]
    wende_auf_config_an(request.config, items, "linux")
    assert [_marker_bild(i) for i in items] == vorher


def test_f002_positionale_methode_bleibt(request):
    """F002: Given @pytest.mark.timeout(10, "thread") / When darwin / Then
    args (30, "thread")."""
    item = _item(request, "_beispiel_positional")
    _wende_an()([item], 30, "darwin")
    assert item.get_closest_marker("timeout").args == (30, "thread")


@pytest.mark.parametrize("grundwert", [0, None])
def test_f003_ausgeschaltet_ergaenzt_keinen_marker(request, grundwert):
    """F003: Given globale Grenze 0/None und Item ohne Marker / When darwin /
    Then kein timeout-Marker ergaenzt."""
    item = _item(request, "_beispiel_ohne_marker")
    _wende_an()([item], grundwert, "darwin")
    assert item.get_closest_marker("timeout") is None


def test_f003_marker_null_bleibt_null(request):
    """F003: Given @pytest.mark.timeout(0) / When darwin / Then bleibt 0."""
    item = _item(request, "_beispiel_aus")
    _wende_an()([item], 30, "darwin")
    assert [m.args for m in item.iter_markers("timeout")] == [(0,)]


# ---------------------------------------------------------------------------
# Zweite Fix-Runde (F005/F006)
# ---------------------------------------------------------------------------

class _FesteConfig:
    """Testdatenobjekt (kein Mock): liefert feste Option- und ini-Werte."""

    def __init__(self, option, ini):
        self._option = option
        self._ini = ini

    def getoption(self, name, default=None):
        return self._option if name == "timeout" else default

    def getini(self, name):
        return self._ini if name == "timeout" else ""


_KEINE = object()


@pytest.mark.parametrize(
    "option, umgebung, ini, erwartet",
    [
        (7, "8", "9", 7.0),
        (None, "8", "9", 8.0),
        (None, _KEINE, "9", 9.0),
        (None, "", "", None),
        (None, _KEINE, "", None),
    ],
)
def test_f005_vorrangfolge_grundwert(monkeypatch, option, umgebung, ini, erwartet):
    """F005: Given Option/PYTEST_TIMEOUT/ini / When ermittle_grundwert / Then
    --timeout vor PYTEST_TIMEOUT vor ini, Leerstring ergibt None."""
    from tests.helpers.plattform_timeout import ermittle_grundwert

    if umgebung is _KEINE:
        monkeypatch.delenv("PYTEST_TIMEOUT", raising=False)
    else:
        monkeypatch.setenv("PYTEST_TIMEOUT", umgebung)
    assert ermittle_grundwert(_FesteConfig(option, ini)) == erwartet


@pytest.mark.timeout(timeout=120, method="thread")
def _beispiel_kwarg():  # wird nur als Item-Vorlage gesammelt, nie ausgefuehrt
    pass


def test_f006_kwarg_form_wird_skaliert(request):
    """F006: Given @pytest.mark.timeout(timeout=120, method="thread") / When
    darwin / Then vorangestellt args (360,), kein timeout-kwarg, method bleibt."""
    item = _item(request, "_beispiel_kwarg")
    _wende_an()([item], 30, "darwin")
    m = item.get_closest_marker("timeout")
    assert m.args == (360,)
    assert "timeout" not in m.kwargs
    assert m.kwargs.get("method") == "thread"
