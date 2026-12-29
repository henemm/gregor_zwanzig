"""PWA-13 (#4130): Die Karte lädt Kacheln von OpenTopoMap — bewusst eingetragene Ausnahme.

Der Test misst mit dem PWA-Prüfskript (gleicher Weg wie der Standard): PWA-13 muss als
Ausnahme geführt werden, und die Ausnahme trägt Grund, Datum und Beleg. Kommt eine weitere
fremde Adresse in die Oberfläche, bleibt der Befund bei `fehlt` und der Test wird rot,
weil das Skript dann nicht mehr nur die eingetragene Ausnahme meldet.

Ausführung: uv run pytest tests/test_pwa13_kartenkacheln_ausnahme.py -v
"""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _pruefung() -> str:
    r = subprocess.run([sys.executable, str(ROOT / "docs/pwa_pruefen.py"), str(ROOT)],
                       capture_output=True, text=True, timeout=120)
    return r.stdout


def test_pwa13_ist_eingetragene_ausnahme():
    zeile = next(z for z in _pruefung().splitlines() if z.startswith("PWA-13"))
    assert "Ausnahme" in zeile, zeile


def test_ausnahme_hat_alle_pflichtfelder_und_kartenbezug():
    daten = json.loads((ROOT / "docs/pwa-standard.json").read_text(encoding="utf-8"))
    eintrag = next(a for a in daten["ausnahmen"] if a["kennung"] == "PWA-13")
    assert all(eintrag.get(f) for f in ("kennung", "grund", "seit", "beleg"))
    assert "Karte" in eintrag["grund"]
