"""Issue #3862: Zeitgrenzen der Tests je Plattform.

Auf macOS (iMac-Volllauf) laufen dieselben Tests messbar langsamer als auf
Linux/CI; die globale ``timeout`` aus ``pyproject.toml`` und eigene
``@pytest.mark.timeout(N)``-Marker werden dort verdreifacht. Linux/CI behalten
ihre Pruefschaerfe unveraendert. Spec: docs/specs/modules/macos_test_zeitgrenzen.md
"""
from __future__ import annotations

import os

import pytest

DARWIN_FAKTOR = 3


def skaliere_timeout(sekunden, plattform):
    """darwin: Faktor 3; sonst unveraendert. 0/None (ausgeschaltet) bleiben."""
    if not sekunden or plattform != "darwin":
        return sekunden
    return sekunden * DARWIN_FAKTOR


def wende_plattform_timeouts_an(items, global_timeout, plattform):
    """Stellt auf darwin jedem Item einen skalierten ``timeout``-Marker voran.

    Grundwert ist der naechstliegende eigene Marker (``args[0]`` oder
    ``kwargs["timeout"]``), sonst ``global_timeout``; uebrige args/kwargs
    (z. B. ``method``) werden durchgereicht. Ausgeschaltete Grenzen bleiben aus."""
    if plattform != "darwin":
        return
    for item in items:
        marker = item.get_closest_marker("timeout")
        kwargs = dict(marker.kwargs) if marker else {}
        rest = tuple(marker.args[1:]) if marker else ()
        if marker and marker.args:
            wert = marker.args[0]
        elif "timeout" in kwargs:
            wert = kwargs["timeout"]
        else:
            wert = global_timeout
        kwargs.pop("timeout", None)
        if not wert:
            continue
        skaliert = skaliere_timeout(wert, plattform)
        item.add_marker(
            pytest.mark.timeout(skaliert, *rest, **kwargs), append=False
        )


def _als_zahl(roh):
    """Leer/None -> None, sonst float."""
    if roh is None or str(roh).strip() == "":
        return None
    return float(roh)


def ermittle_grundwert(config):
    """Globale Grenze in pytest-timeouts Vorrangfolge (``get_env_settings``):
    ``--timeout``, dann ``PYTEST_TIMEOUT``, dann ini ``timeout``."""
    wert = _als_zahl(config.getoption("timeout", None))
    if wert is None:
        wert = _als_zahl(os.environ.get("PYTEST_TIMEOUT"))
    if wert is None:
        wert = _als_zahl(config.getini("timeout"))
    return wert


def wende_auf_config_an(config, items, plattform):
    """Einstieg fuer den Collection-Hook; ausserhalb von darwin wirkungslos."""
    if plattform != "darwin":
        return
    wende_plattform_timeouts_an(items, ermittle_grundwert(config), plattform)
