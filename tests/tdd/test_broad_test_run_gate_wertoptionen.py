"""#2856: Drift-Test -- die Wert-Optionen des Breitlauf-Gates stammen aus dem
echten pytest-Parser (Kern, installierte Plugins, Projekt-conftest).

Fehlt dem Gate eine Option, die einen Wert nimmt, gilt ihr Wert
(``--neue-option x.py``) als benannte Testdatei -- der ganze Baum liefe frei.
"""
from __future__ import annotations

import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / ".claude" / "hooks"))
gate = pytest.importorskip("broad_test_run_gate", exc_type=ImportError)

_SCHALTER_AKTIONEN = ("store_true", "store_false", "count", "store_const", "append_const")


def _optionen(pytestconfig):
    parser = pytestconfig._parser
    for gruppe in [*parser._groups, parser._anonymous]:
        yield from gruppe.options


def test_gate_kennt_jede_wert_option_des_parsers(pytestconfig):
    aus_parser: set[str] = set()
    for option in _optionen(pytestconfig):
        attrs = option.attrs()
        if attrs.get("action", "store") in ("store", "append") and attrs.get("nargs") != 0:
            aus_parser |= set(option.names())
    assert "--junitxml" in aus_parser and "-k" in aus_parser, "Parser-Auslese kaputt"
    fehlend = sorted(aus_parser - gate._VALUE_OPTIONS)
    assert not fehlend, (
        f"Wert-Optionen fehlen in broad_test_run_gate._VALUE_OPTIONS: {fehlend}")


def test_gate_fuehrt_keine_schalter_als_wert_option(pytestconfig):
    """Gegenrichtung: ein Schalter in der Liste verschluckte eine echte Testdatei."""
    schalter: set[str] = set()
    for option in _optionen(pytestconfig):
        if option.attrs().get("action") in _SCHALTER_AKTIONEN:
            schalter |= set(option.names())
    falsch = sorted(gate._VALUE_OPTIONS & schalter)
    assert not falsch, f"Schalter in _VALUE_OPTIONS: {falsch}"
