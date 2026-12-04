"""#3766 (Nachlauf #2799 S7b2d2, F001): ``bezug_aus_zelle`` im Validator-Soll
holt die Katalogvorlagen ``geteilt.bezug.*_ortshoehe`` ohne Warnzeilen
„i18n placeholder“ und liefert unveraendert (relativ, absolut).

Echter Aufruf des Hook-Moduls, kein Mock. Die Dedupe-Menge des Katalogs wird
vor jedem Test geleert, sonst unterdrueckt eine fruehere Meldung im selben
Prozess die Warnung und der Test waere nicht aussagekraeftig.
"""
from __future__ import annotations

import importlib.util
import logging
import sys
from pathlib import Path

import pytest

from i18n import catalog, t

REPO_ROOT = Path(__file__).resolve().parents[2]
SOLL = REPO_ROOT / ".claude" / "hooks" / "_soll_aus_konfiguration.py"


def _soll_modul():
    if str(SOLL.parent) not in sys.path:
        sys.path.insert(0, str(SOLL.parent))
    spec = importlib.util.spec_from_file_location("_soll_3766", SOLL)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _zellen(lang: str) -> list[tuple[str, tuple[int, int] | None]]:
    """Testzellen aus dem echten Katalogtext (Treffer ueber/unter, fremde Zelle)."""
    return [
        (t("geteilt.bezug.ueber_ortshoehe", lang, rel="+250", abs="2050"), (250, 2050)),
        (t("geteilt.bezug.unter_ortshoehe", lang, rel="-50", abs="1750"), (-50, 1750)),
        (t("geteilt.bezug.unter_ortshoehe", lang, rel="−50", abs="1750"), (-50, 1750)),
        ("2050 m", None),
        (t("geteilt.bezug.keine_hoehe", lang), None),
    ]


@pytest.fixture
def frische_meldeliste():
    kat = catalog.get_catalog()
    kat._gemeldet.clear()
    yield kat
    kat._gemeldet.clear()


@pytest.mark.parametrize("lang", ["de", "en"])
def test_bezug_aus_zelle_ohne_platzhalter_warnung(lang, frische_meldeliste, caplog):
    """AC-1: keine Log-Warnung „i18n placeholder“ beim Auswerten der Zellen."""
    mod = _soll_modul()
    zellen = _zellen(lang)
    frische_meldeliste._gemeldet.clear()
    caplog.clear()
    with caplog.at_level(logging.WARNING):
        for text, _erwartet in zellen:
            mod.bezug_aus_zelle(text, lang)
    treffer = [r.getMessage() for r in caplog.records if "i18n placeholder" in r.getMessage()]
    assert treffer == [], treffer
    assert not any("placeholder" in z for z in frische_meldeliste._gemeldet), \
        frische_meldeliste._gemeldet


@pytest.mark.parametrize("lang", ["de", "en"])
def test_bezug_aus_zelle_werte_unveraendert(lang):
    """AC-2: dieselben (relativ, absolut)-Werte wie vorher, fremde Zelle -> None."""
    mod = _soll_modul()
    for text, erwartet in _zellen(lang):
        assert mod.bezug_aus_zelle(text, lang) == erwartet, text
        assert mod.bezug_aus_zelle(f"  {text}  ", lang) == erwartet, text
