#!/usr/bin/env python3
"""Freigabe-Vermerk für Golden-Dateien (Issue #1996, Audit B-08).

Golden-Tests sichern nur „Ausgabe bleibt byte-gleich", nicht „Inhalt ist richtig".
Damit eine Regenerierung nicht still eine ungeprüfte Baseline einfriert, trägt
jede Golden-Datei unter ``tests/golden/`` einen Eintrag im Manifest
``tests/golden/FREIGABE.json``: SHA-256 des Inhalts, Freigabe-Art, Datum, Beleg.

Freigabe-Arten (Regel: ``docs/reference/gates_und_ratschen.md`` → „Golden-Freigabe"):

- ``fachlich``  — nutzersichtbare Inhaltsänderung; der PO hat eine gerenderte
                  Vorschauseite gesehen und freigegeben (Beleg = Issue/PR mit Freigabe).
- ``technisch`` — keine fachlich sichtbare Änderung (z. B. Whitespace, Reihenfolge
                  interner Attribute, Umbenennung); Claude hat nach der Checkliste
                  geprüft (Beleg = Issue/PR mit Checklisten-Vermerk).
- ``bestand``   — Stand bei Einführung des Rituals (2026-11-29), nie nachträglich
                  fachlich abgenommen. Darf nicht neu vergeben werden.

Aufruf (nach einer absichtlichen Regenerierung)::

    uv run python3 tests/golden/freigabe.py --pruefen
    uv run python3 tests/golden/freigabe.py --art technisch --beleg '#1234' [PFAD ...]

Ohne PFAD werden alle Dateien vermerkt, deren Inhalt vom Manifest abweicht oder
die neu sind; Einträge gelöschter Dateien fallen weg. Der Wächter
``tests/test_golden_freigabe.py`` wird rot, sobald eine Golden-Datei ohne
passenden Vermerk im Repo liegt.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

GOLDEN_DIR = Path(__file__).resolve().parent
MANIFEST = GOLDEN_DIR / "FREIGABE.json"
ARTEN = ("fachlich", "technisch", "bestand")
NEU_VERGEBBAR = ("fachlich", "technisch")
BELEG_RE = re.compile(r"^#\d{2,}$")
DATUM_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def golden_dateien() -> list[str]:
    """Alle Golden-Datendateien (keine Python-Module, kein Manifest), relativ, sortiert."""
    out = []
    for p in GOLDEN_DIR.rglob("*"):
        if not p.is_file() or "__pycache__" in p.parts:
            continue
        if p.suffix == ".py" or p == MANIFEST:
            continue
        out.append(p.relative_to(GOLDEN_DIR).as_posix())
    return sorted(out)


def sha256(rel: str) -> str:
    return hashlib.sha256((GOLDEN_DIR / rel).read_bytes()).hexdigest()


def lade() -> dict:
    if not MANIFEST.exists():
        return {"dateien": {}}
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def schreibe(manifest: dict) -> None:
    manifest["dateien"] = dict(sorted(manifest["dateien"].items()))
    MANIFEST.write_text(
        json.dumps(manifest, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )


def abweichungen(manifest: dict) -> tuple[list[str], list[str], list[str]]:
    """(ohne Vermerk, Inhalt geändert, Vermerk ohne Datei)."""
    eintraege = manifest.get("dateien", {})
    dateien = golden_dateien()
    neu = [d for d in dateien if d not in eintraege]
    geaendert = [d for d in dateien if d in eintraege and eintraege[d].get("sha256") != sha256(d)]
    verwaist = sorted(set(eintraege) - set(dateien))
    return neu, geaendert, verwaist


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pruefen", action="store_true", help="nur Abweichungen auflisten")
    ap.add_argument("--art", choices=NEU_VERGEBBAR)
    ap.add_argument("--beleg", help="Issue/PR mit Freigabe bzw. Checklisten-Vermerk, z. B. '#1234'")
    ap.add_argument("--notiz", default="", help="optional: was sich geändert hat")
    ap.add_argument("pfade", nargs="*", help="relativ zu tests/golden/; leer = alle Abweichungen")
    args = ap.parse_args(argv)

    manifest = lade()
    neu, geaendert, verwaist = abweichungen(manifest)
    if args.pruefen:
        for titel, liste in (("ohne Vermerk", neu), ("Inhalt geändert", geaendert), ("Vermerk ohne Datei", verwaist)):
            for d in liste:
                print(f"{titel}: {d}")
        return 1 if (neu or geaendert or verwaist) else 0

    if not args.art or not args.beleg or not BELEG_RE.match(args.beleg):
        ap.error("--art (fachlich|technisch) und --beleg '#NNNN' sind Pflicht")

    ziel = args.pfade or (neu + geaendert)
    unbekannt = [p for p in ziel if p not in golden_dateien()]
    if unbekannt:
        ap.error(f"keine Golden-Datei: {unbekannt}")
    heute = date.today().isoformat()
    for rel in ziel:
        eintrag = {"sha256": sha256(rel), "art": args.art, "datum": heute, "beleg": args.beleg}
        if args.notiz:
            eintrag["notiz"] = args.notiz
        manifest["dateien"][rel] = eintrag
    if not args.pfade:
        for rel in verwaist:
            del manifest["dateien"][rel]
    schreibe(manifest)
    print(f"{len(ziel)} Vermerk(e) als '{args.art}' ({args.beleg}) geschrieben, {0 if args.pfade else len(verwaist)} entfernt.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
