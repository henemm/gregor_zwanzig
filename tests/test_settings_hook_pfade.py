"""#2940: Jeder in .claude/settings.json verdrahtete Projekt-Hook muss existieren.

Ein Eintrag mit `if [ -f … ]`-Existenzpruefung laeuft sonst still ins Leere und
taeuscht ein aktives Gate vor.
"""
# doc-compliance-test
import json
import re
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[1]


def _befehle(knoten):
    if isinstance(knoten, dict):
        for k, v in knoten.items():
            if k == "command" and isinstance(v, str):
                yield v
            else:
                yield from _befehle(v)
    elif isinstance(knoten, list):
        for v in knoten:
            yield from _befehle(v)


def test_alle_verdrahteten_projekt_hooks_existieren():
    settings = json.loads((WURZEL / ".claude" / "settings.json").read_text())
    pfade = set()
    for befehl in _befehle(settings.get("hooks", {})):
        pfade |= set(re.findall(r"\.claude/hooks/[\w./-]+\.(?:py|sh)", befehl))
    assert pfade, "keine Projekt-Hooks gefunden — Muster veraltet?"
    fehlend = sorted(p for p in pfade if not (WURZEL / p).is_file())
    assert not fehlend, f"tote Hook-Eintraege in .claude/settings.json: {fehlend}"
