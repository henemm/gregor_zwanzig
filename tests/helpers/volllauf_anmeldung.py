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
_OOM_WERT = Path("/proc/self/oom_score_adj")
_OOM_VOLLLAUF = 800  # Dienste 0, Claude-Sitzungen 200, Obergrenze 1000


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


def bei_speichermangel_zuerst_beenden(datei: Path = _OOM_WERT) -> None:
    """#3984: Der Kernel beendet zuerst Prozesse mit hohem Wert, also den Volllauf
    vor den Diensten (0). Kindprozesse erben ihn. Ohne ``/proc`` (macOS) oder ohne
    Schreibrecht bleibt alles wie es ist."""
    try:
        if int(datei.read_text()) < _OOM_VOLLLAUF:
            datei.write_text(str(_OOM_VOLLLAUF))
    except (OSError, ValueError):
        return


def melde_volllauf_an(config) -> None:
    """Wartet, solange ein anderer Volllauf die Sperre haelt."""
    if not _ziel_enthaelt_tdd(config):
        return
    bei_speichermangel_zuerst_beenden()
    try:
        datei = _plugin_ordner() / "core" / "hooks" / "volllauf_sperre.py"
        spec = importlib.util.spec_from_file_location("volllauf_sperre", datei)
        modul = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modul)
        modul.pytest_anmelden(config, PROJEKT)
    except Exception:  # bewusst breit; KeyboardInterrupt beim Warten geht durch
        return
