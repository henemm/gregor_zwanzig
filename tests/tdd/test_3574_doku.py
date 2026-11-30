"""#3574 AC-10/AC-12: Verlegung des Orte-Telegram-Parsers und Doku-Angleich.

SPEC: docs/specs/modules/feat_3574_kanal_pruefung_s4_telegram_orte.md (AC-10, AC-12)

# doc-compliance-test (Struktur und Doku-Konformitaet, kein Verhaltensnachweis)
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _lies(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_ac10_orakel_importiert_den_orte_telegram_parser_aus_dem_hook():
    # doc-compliance-test
    from tests.helpers import einstellung_auslieferung_orakel as orakel

    quelle = _lies("tests/helpers/einstellung_auslieferung_orakel.py")
    assert not re.search(r"^def compare_telegram_erwartung\b", quelle, re.M), (
        "compare_telegram_erwartung muss im Hook leben, nicht im Orakel")
    assert "split(\" · \")" not in quelle, "der Zellen-Parser muss im Hook leben"
    assert orakel.compare_telegram_erwartung.__module__ == "_kanal_parser", (
        orakel.compare_telegram_erwartung.__module__)


def test_ac10_parser_stellt_orte_telegram_bausteine_bereit():
    # doc-compliance-test
    from tests.helpers.einstellung_auslieferung_orakel import _kanal_parser as p

    for name in ("parse_compare_telegram", "compare_telegram_erwartung", "telegram_ortsbloecke",
                 "telegram_zellen", "COMPARE_TELEGRAM_ZELLEN_JE_ORT"):
        assert hasattr(p, name), name
    assert p.COMPARE_TELEGRAM_ZELLEN_JE_ORT == 7


def test_ac10_kein_hook_importiert_tests():
    # doc-compliance-test
    for datei in ("_telegram_pruefung_orte.py", "_kanal_parser.py", "kanal_validator.py"):
        quelle = _lies(f".claude/hooks/{datei}")
        assert not re.search(r"^\s*(from|import) tests\b", quelle, re.M), datei


def test_ac12_mail_validators_beschreibt_die_orte_telegram_pruefung():
    # doc-compliance-test
    text = _lies("docs/reference/mail_validators.md")
    assert "--kanal telegram --kontext vergleich" in text
    assert "_telegram_pruefung_orte.py" in text
    assert "3574" in text
    assert "endet mit Exit 2\n  bis S4" not in text


def test_ac12_e2e_verify_nennt_telegram_orte_nicht_mehr_als_luecke_und_live_lauf_offen():
    # doc-compliance-test
    text = _lies(".claude/commands/e2e-verify.md")
    assert "--kontext vergleich" in text and "#3574" in text
    for zeile in text.splitlines():
        if "Nicht abgedeckt" in zeile:
            assert "3574" not in zeile and "Telegram" not in zeile, zeile
    assert "offen (Server)" in text
