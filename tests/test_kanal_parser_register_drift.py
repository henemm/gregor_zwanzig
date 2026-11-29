"""Drift-Waechter: das von Hand gepflegte SMS-Kuerzel-Register des
Kanal-Pruefers (``.claude/hooks/_kanal_parser.py``) gegen das Produkt
(``app.metric_catalog``), Issue #3571.

Der Pruefer darf das Register nicht aus dem Produkt importieren (ADR-0127
"Ein Katalog", Fund-Art VALIDATOR_IMPORT); damit seine Handtabelle nicht
unbemerkt vom Produkt abweicht, vergleicht dieser Test beide -- echte
Objekte, ohne Mock. Weicht ein Kuerzel, eine Groesse oder eine fachliche
Reihenfolge ab, ist der Test rot: dann ist entweder das Produkt (bewusst) geaendert und der
Pruefer nachzuziehen, oder der Pruefer falsch.
"""
from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
if str(REPO / "src") not in sys.path:
    sys.path.insert(0, str(REPO / "src"))

from app.metric_catalog import (  # noqa: E402
    SMS_FORMAT_MODE_METRIC_IDS, SMS_MULTI_SYMBOLS_BY_METRIC, SMS_SYMBOL_BY_METRIC,
)

PARSER = REPO / ".claude" / "hooks" / "_kanal_parser.py"


def _parser():
    spec = importlib.util.spec_from_file_location("_kanal_parser_drift", PARSER)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_einzel_kuerzel_gleich_produkt_inklusive_reihenfolge():
    """Ein-Kuerzel-Register: gleiche Groessen, gleiche Kuerzel, gleiche
    Reihenfolge (die Reihenfolge entscheidet den ersten Treffer beim Parsen)."""
    hand = _parser().SMS_KUERZEL_EINZELN
    assert list(hand.items()) == list(SMS_SYMBOL_BY_METRIC.items()), (
        f"Pruefer-Register weicht vom Produkt ab:\n hand    {hand}\n produkt {SMS_SYMBOL_BY_METRIC}")


def test_mehrfach_kuerzel_gleich_produkt_inklusive_kuerzel_reihenfolge_je_eintrag():
    """Mehr-Kuerzel-Register: gleiche Groessen, gleiche Kuerzel, gleiche
    Kuerzel-Reihenfolge JE Eintrag (z. B. thunder ('TH:', 'TH+:')). Die
    Schluessel-Reihenfolge des Dicts ist fachlich bedeutungslos und wird
    bewusst nicht verglichen (sie kippt, wenn ein anderer Test per
    monkeypatch.delitem einen Eintrag entfernt und wieder anhaengt)."""
    hand = _parser().SMS_KUERZEL_MEHRFACH
    produkt = {k: tuple(v) for k, v in SMS_MULTI_SYMBOLS_BY_METRIC.items()}
    assert dict(hand) == produkt, (
        "Pruefer-Mehrfachregister weicht vom Produkt ab (Groessen, Kuerzel oder "
        f"Kuerzel-Reihenfolge je Eintrag):\n hand    {hand}\n produkt {produkt}")


def test_einfachform_groessen_gleich_produkt():
    hand = _parser().SMS_EINFACHFORM_IDS
    assert set(hand) == set(SMS_FORMAT_MODE_METRIC_IDS), (
        f"Einfachform-Groessen weichen ab: hand {sorted(hand)}, "
        f"produkt {sorted(SMS_FORMAT_MODE_METRIC_IDS)}")


def test_parser_importiert_kein_produkt():
    """Ohne diesen Strukturwaechter koennte man die Handtabelle wieder durch
    einen Import ersetzen und die Drift-Tests oben waeren trivial gruen.
    # doc-compliance-test (Strukturwaechter, kein Verhaltensnachweis)"""
    from tests.helpers.katalog_verarbeitung_scan import scanne_validatoren
    funde = scanne_validatoren([PARSER], REPO)
    assert funde == [], f"_kanal_parser.py importiert Metrik-Wissen aus dem Produkt: {funde}"
