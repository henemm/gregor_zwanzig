"""Issue #3884: Gregor-Volllaeufe an der rechnerweiten Sperre des Plugins anmelden.

Die Sperre selbst (warten, melden, freigeben, Ausnahmen fuer ``-k``,
``--collect-only``, einzelne Testdateien, xdist-Worker und innere Laeufe) liegt
im Plugin agent-os-openspec. Ohne nutzbares Plugin (CI, alte Version, kaputtes
Register) startet der Lauf ohne Sperre.
Spec: docs/specs/modules/volllauf_sperre_3884.md
"""
from __future__ import annotations

import importlib.util
import json
from pathlib import Path

PROJEKT = "gregor_zwanzig"
_TDD = Path(__file__).resolve().parents[1] / "tdd"


def _ziel_enthaelt_tdd(config) -> bool:
    """Das Plugin haelt jeden Ordner fuer einen Volllauf. Das Mail-Gate startet
    ``tests/golden/email/`` mit 60 s Grenze und laesst danach ungeprueft durch:
    kleinere Ordner duerfen deshalb nie warten."""
    basis = Path(config.invocation_params.dir)
    ziele = [str(arg).split("::")[0] for arg in config.args] or ["."]
    return any(_TDD.is_relative_to((basis / ziel).resolve()) for ziel in ziele)


def _plugin_ordner() -> Path:
    register = Path.home() / ".claude" / "plugins" / "installed_plugins.json"
    eintraege = [
        eintrag
        for name, liste in json.loads(register.read_text())["plugins"].items()
        if name.startswith("agent-os-openspec@")
        for eintrag in liste
    ]
    eintraege.sort(key=lambda eintrag: eintrag.get("scope") != "user")
    return Path(eintraege[0]["installPath"])


def melde_volllauf_an(config) -> None:
    """Wartet, solange ein anderer Volllauf die Sperre haelt."""
    if not _ziel_enthaelt_tdd(config):
        return
    try:
        datei = _plugin_ordner() / "core" / "hooks" / "volllauf_sperre.py"
        spec = importlib.util.spec_from_file_location("volllauf_sperre", datei)
        modul = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modul)
        modul.pytest_anmelden(config, PROJEKT)
    except Exception:  # bewusst breit; KeyboardInterrupt beim Warten geht durch
        return
