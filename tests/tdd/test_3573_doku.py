"""#3573 AC-10/AC-11: Verlegung des Telegram-Parsers und Doku-Angleich.

SPEC: docs/specs/modules/feat_3573_kanal_pruefung_s3_telegram_trip.md (AC-10, AC-11)

# doc-compliance-test (Struktur und Doku-Konformitaet, kein Verhaltensnachweis)
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _lies(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_ac10_orakel_importiert_den_telegram_parser_aus_dem_hook():
    # doc-compliance-test
    from tests.helpers import einstellung_auslieferung_orakel as orakel

    quelle = _lies("tests/helpers/einstellung_auslieferung_orakel.py")
    assert not re.search(r"^def parse_telegram_rich\b", quelle, re.M), (
        "parse_telegram_rich muss im Hook leben, nicht im Orakel")
    assert orakel.parse_telegram_rich.__module__ == "_kanal_parser", (
        orakel.parse_telegram_rich.__module__)


def test_ac10_parser_stellt_telegram_register_und_parser_bereit():
    # doc-compliance-test
    from tests.helpers.einstellung_auslieferung_orakel import _kanal_parser as p

    for name in ("parse_telegram_rich", "TELEGRAM_KUERZEL", "TELEGRAM_ZWEI_FORMEN",
                 "TELEGRAM_STANDARD_EINFACH", "telegram_tabelle"):
        assert hasattr(p, name), name


def test_ac11_mail_validators_beschreibt_die_telegram_pruefung():
    # doc-compliance-test
    text = _lies("docs/reference/mail_validators.md")
    assert "--kanal telegram" in text
    assert "_telegram_pruefung.py" in text
    assert "3573" in text


def test_ac11_e2e_verify_nennt_telegram_trip_nicht_mehr_als_luecke_und_live_lauf_offen():
    # doc-compliance-test
    text = _lies(".claude/commands/e2e-verify.md")
    assert "--kanal telegram" in text or "staging_kanal_pruefen.py" in text
    for zeile in text.splitlines():
        if "Nicht abgedeckt" in zeile:
            assert not re.search(r"Telegram.*Trip|Trip.*Telegram", zeile), zeile
    assert "#3573" in text
