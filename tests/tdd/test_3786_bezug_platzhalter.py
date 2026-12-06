"""#3786 (Nebenbefund aus #3766): ``_bezug_aus_pille`` im Briefing-Mail-Validator
holt die Katalogvorlagen ``geteilt.bezug.ueber_hoechste`` / ``unter_hoechste``
ohne Warnzeilen „i18n placeholder“ und liefert unveraendert (relativ, absolut).

Echter Aufruf des Hook-Moduls, kein Mock. Die Dedupe-Menge des Katalogs wird
vor jedem Test geleert, sonst unterdrueckt eine fruehere Meldung im selben
Prozess die Warnung und der Test waere nicht aussagekraeftig.
"""
from __future__ import annotations

import importlib.util
import logging
import sys
import uuid
from pathlib import Path

import pytest

from i18n import catalog

REPO_ROOT = Path(__file__).resolve().parents[2]
VALIDATOR = REPO_ROOT / ".claude" / "hooks" / "briefing_mail_validator.py"
MINUS = "−"

PILLEN = {
    "de": "+250 m über höchster Stelle (2650 m)",
    "en": "+250 m above highest point (2650 m)",
}


def _validator():
    if str(VALIDATOR.parent) not in sys.path:
        sys.path.insert(0, str(VALIDATOR.parent))
    spec = importlib.util.spec_from_file_location(f"bmv_3786_{uuid.uuid4().hex[:6]}",
                                                  str(VALIDATOR))
    mod = importlib.util.module_from_spec(spec)
    assert spec.loader is not None
    spec.loader.exec_module(mod)
    return mod


def _unter(lang: str, vorzeichen: str) -> str:
    if lang == "de":
        return f"{vorzeichen}250 m unter höchster Stelle (2650 m)"
    return f"{vorzeichen}250 m below highest point (2650 m)"


@pytest.fixture
def frische_meldeliste():
    kat = catalog.get_catalog()
    kat._gemeldet.clear()
    yield kat
    kat._gemeldet.clear()


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac1_keine_platzhalter_warnung(lang, frische_meldeliste, caplog):
    """AC-1: keine Log-Warnung „i18n placeholder“ beim Lesen der Pille."""
    mod = _validator()
    frische_meldeliste._gemeldet.clear()
    caplog.clear()
    with caplog.at_level(logging.WARNING):
        mod._bezug_aus_pille(PILLEN[lang], lang)
        mod._bezug_aus_pille(_unter(lang, "-"), lang)
        mod._bezug_aus_pille("Wind 40 km/h", lang)
        mod.pruefe_bezug_pille(PILLEN[lang], [2400], lang)
    treffer = [r.getMessage() for r in caplog.records if "i18n placeholder" in r.getMessage()]
    assert treffer == [], treffer
    assert not any("placeholder" in z for z in frische_meldeliste._gemeldet), \
        frische_meldeliste._gemeldet


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac2_erkennung_unveraendert(lang):
    """AC-2: Vorzeichen +, ASCII -, U+2212 -> (rel, abs); fremde Pille -> None."""
    mod = _validator()
    assert mod._bezug_aus_pille(PILLEN[lang], lang) == (250, 2650)
    assert mod._bezug_aus_pille(f"0°: {PILLEN[lang]} · 10:00", lang) == (250, 2650)
    assert mod._bezug_aus_pille(_unter(lang, "-"), lang) == (-250, 2650)
    assert mod._bezug_aus_pille(_unter(lang, MINUS), lang) == (-250, 2650)
    assert mod._bezug_aus_pille("Wind 40 km/h", lang) is None
    assert mod._bezug_aus_pille("2650 m", lang) is None


@pytest.mark.parametrize("lang", ["de", "en"])
def test_ac3_bezugspruefung(lang):
    """AC-3: Bezug passt (±1 m) -> None; passt nicht -> SOLL-Meldung."""
    mod = _validator()
    assert mod.pruefe_bezug_pille(PILLEN[lang], [2400], lang) is None
    assert mod.pruefe_bezug_pille(PILLEN[lang], [2401], lang) is None
    assert mod.pruefe_bezug_pille(_unter(lang, MINUS), [2900], lang) is None
    befund = mod.pruefe_bezug_pille(PILLEN[lang], [2402, 2650], lang)
    assert befund and befund.startswith("SOLL:"), befund
    assert mod.pruefe_bezug_pille("Wind 40 km/h", [2400], lang) is None
