"""Trefferregel der "kein Deutsch in der englischen Ausgabe"-Waechter (#3869).

Bruchstuecke deutscher Katalogtexte, die zugleich im englischen Katalog stehen, sind
kein Nachweis fuer Deutsch: "Wind" ist auch ein englisches Wort, "Temperatur" steckt
in "Temperature". Alles andere trifft weiter als Teilzeichenkette.
"""
from __future__ import annotations

import json
import re
from pathlib import Path


def englische_texte(katalog: Path, *bereiche: str) -> str:
    """Alle englischen Texte (nicht die Schluessel) der Katalogbereiche und die
    englischen Namen der Wettergroessen."""
    from app.metric_catalog import _METRICS

    return "\n".join([m.label("en") for m in _METRICS] + [text for b in bereiche for text in json.loads(
        (katalog / "en" / f"{b}.json").read_text(encoding="utf-8")).values()])


def deutsch_im_text(fragment: str, text: str, englischer_katalog: str) -> bool:
    """Traegt ``text`` das deutsche ``fragment``? ``englischer_katalog``: alle
    englischen Katalogtexte (ein Text). Steht das Fragment dort als ganzes Wort, ist
    es auch Englisch; steht es dort nur als Wortteil, zaehlt es nur als ganzes Wort."""
    if fragment not in text:
        return False
    if fragment not in englischer_katalog:
        return True
    ganz = re.compile(rf"(?<!\w){re.escape(fragment)}(?!\w)")
    return not ganz.search(englischer_katalog) and bool(ganz.search(text))
