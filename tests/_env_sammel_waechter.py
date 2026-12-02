"""pytest-Plugin: Einsammel-Waechter gegen Umgebungs-Lecks (Issue #3582).

SPEC: docs/specs/modules/env_sammel_waechter_3582.md

Root Cause: Testmodule, die beim IMPORT (= beim Einsammeln, auch wenn sie
spaeter per Marker deselektiert werden) ``os.environ`` veraendern -- etwa per
``.env``-Laden auf Modulebene --, hinterlassen diese Werte dauerhaft im
Prozess. Fremde Tests sehen sie dann je nach Einsammel-Reihenfolge (auf dem
Server traf ``GZ_PUBLIC_HOST`` den Inbound-Golden-Fall ``weitere``). Gleiche
Fehlerklasse wie #1196 Klasse B, hier zentral statt je Datei abgesichert.

Mechanik:

* Hookwrapper um ``pytest_make_collect_report`` (nur ``pytest.Module``): vor
  dem Import wird ``os.environ`` festgehalten, danach die Differenz (neu,
  geaendert, geloescht) je Modul abgelegt und die Umgebung GEZIELT auf den
  Ausgangszustand zurueckgesetzt -- im ``finally``, also auch bei Importfehlern
  und bei ``--collect-only``.
* Modul-scoped autouse-Fixture: wendet die abgelegte Differenz nur waehrend
  der Tests dieses Moduls wieder an (``MonkeyPatch``, am Modulende ``undo``).

Import-zeitliche ``skipif``-Bedingungen werden waehrend des Imports
ausgewertet und sehen den gesetzten Wert daher unveraendert.
"""
from __future__ import annotations

import os

import pytest

# Differenz je Modul-nodeid: Schluessel -> neuer Wert, ``None`` = geloescht.
_DIFFERENZEN: dict[str, dict[str, str | None]] = {}


def _differenz(vorher: dict[str, str]) -> dict[str, str | None]:
    """Neue/geaenderte Schluessel mit neuem Wert, geloeschte mit ``None``."""
    jetzt = dict(os.environ)
    diff: dict[str, str | None] = {
        key: wert for key, wert in jetzt.items() if vorher.get(key) != wert
    }
    for key in vorher:
        if key not in jetzt:
            diff[key] = None
    return diff


def _zuruecksetzen(vorher: dict[str, str], diff: dict[str, str | None]) -> None:
    """Nur die betroffenen Schluessel zuruecksetzen (kein ``clear()``)."""
    for key in diff:
        if key in vorher:
            os.environ[key] = vorher[key]
        else:
            os.environ.pop(key, None)


@pytest.hookimpl(wrapper=True)
def pytest_make_collect_report(collector):
    if not isinstance(collector, pytest.Module):
        return (yield)
    vorher = dict(os.environ)
    try:
        return (yield)
    finally:
        diff = _differenz(vorher)
        if diff:
            _DIFFERENZEN[collector.nodeid] = diff
            _zuruecksetzen(vorher, diff)


@pytest.fixture(scope="module", autouse=True)
def _env_sammel_waechter_anwenden(request):
    """Import-Env-Werte des Moduls nur fuer dessen eigene Tests anwenden."""
    diff = _DIFFERENZEN.get(request.node.nodeid, {})
    mp = pytest.MonkeyPatch()
    try:
        for key, wert in diff.items():
            if wert is None:
                mp.delenv(key, raising=False)
            else:
                mp.setenv(key, wert)
        yield
    finally:
        mp.undo()
