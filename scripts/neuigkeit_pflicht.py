#!/usr/bin/env python3
"""Pflichtpruefung „Was ist neu“ im Pull Request (#4149, Epic #4120, PWA-27).

Beruehrt ein PR nutzersichtbaren Code, braucht er einen NEUEN Eintrag im Katalog
`neuigkeiten` oder im PR-Text den Vermerk `Neuigkeit: keine – <Grund>`.
Bis HART_AB nur Hinweis (Exit 0), danach harter Fehler (Exit 1).

Aufruf (CI, nur Pull Request): python3 scripts/neuigkeit_pflicht.py <basis-sha> <pr-text-datei>
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from datetime import date

HART_AB = date(2027, 1, 4)  # eine Woche nach Einfuehrung (PO 2026-12-28)
KATALOG = "frontend/src/lib/i18n/messages/{lang}/neuigkeiten.json"

_TEST = re.compile(r"(/__tests__/|\.test\.[jt]s$|\.spec\.[jt]s$|\.d\.ts$)")
_SICHTBAR = (
    re.compile(r"^frontend/src/"),
    re.compile(r"^src/output/(renderers|channels)/"),
    re.compile(r"^src/i18n/messages/(de|en)/(mail|sms|telegram)\.json$"),
)
_KATALOG_SELBST = re.compile(r"^frontend/src/lib/i18n/messages/(de|en)/neuigkeiten\.json$")
_VERMERK = re.compile(r"^\s*Neuigkeit:\s*keine\s*[–—-]\s*\S", re.MULTILINE)
_SATZ = re.compile(r"^neuigkeiten\.(\d+)\.satz$")


def ist_nutzersichtbar(pfad: str) -> bool:
    if _TEST.search(pfad) or _KATALOG_SELBST.match(pfad):
        return False
    return any(r.search(pfad) for r in _SICHTBAR)


def neue_nummern(alt: dict, neu: dict) -> list[int]:
    def nummern(k: dict) -> set[int]:
        return {int(m.group(1)) for key in k if (m := _SATZ.match(key))}

    return sorted(nummern(neu) - nummern(alt))


def pruefe(dateien: list[str], neue: list[int], pr_text: str) -> list[str]:
    if not any(ist_nutzersichtbar(d) for d in dateien):
        return []
    if neue or _VERMERK.search(pr_text or ""):
        return []
    return [
        "Dieser PR ändert Sichtbares für Nutzer, aber „Was ist neu“ fehlt. Trag entweder "
        "einen neuen Eintrag (nächste freie Nummer, DE und EN, mit .satz/.datum/.kanaele) in "
        "frontend/src/lib/i18n/messages/{de,en}/neuigkeiten.json ein oder schreib in den "
        "PR-Text die Zeile `Neuigkeit: keine – <Grund>`."
    ]


def _git(*args: str) -> str:
    return subprocess.run(["git", *args], check=True, capture_output=True, text=True).stdout


def _katalog(ref: str, lang: str) -> dict:
    try:
        return json.loads(_git("show", f"{ref}:{KATALOG.format(lang=lang)}"))
    except subprocess.CalledProcessError:
        return {}


def main(argv: list[str]) -> int:
    basis, text_datei = argv[1], argv[2]
    dateien = _git("diff", "--name-only", f"{basis}...HEAD").split()
    neue = neue_nummern(_katalog(basis, "de"), _katalog("HEAD", "de"))
    meldungen = pruefe(dateien, neue, open(text_datei, encoding="utf-8").read())
    hart = date.today() >= HART_AB
    for m in meldungen:
        print(f"::{'error' if hart else 'warning'} title=Was ist neu::{m}")
    return 1 if (meldungen and hart) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
