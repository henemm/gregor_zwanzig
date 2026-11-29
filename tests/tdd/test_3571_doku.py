"""#3571 AC-12: Doku-Angleich der Kurzkanal-Pruefung.

SPEC: docs/specs/modules/feat_3571_kanal_pruefung_s1.md (AC-12)

# doc-compliance-test (Doku-Konformitaet, kein Verhaltensnachweis)
"""
from __future__ import annotations

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def _lies(rel: str) -> str:
    return (ROOT / rel).read_text(encoding="utf-8")


def test_ac12_mail_validators_beschreibt_kurzkanal_pruefung():
    # doc-compliance-test
    text = _lies("docs/reference/mail_validators.md")
    assert "kanal_validator.py" in text
    assert "staging_kanal_pruefen.py" in text
    assert "_kanal_validation.yaml" in text


def test_ac12_e2e_verify_nennt_sms_und_premium_trip_nicht_mehr_als_luecke():
    # doc-compliance-test
    text = _lies(".claude/commands/e2e-verify.md")
    assert "staging_kanal_pruefen.py" in text
    for zeile in text.splitlines():
        if "Nicht abgedeckt" in zeile:
            assert not re.search(r"\bSMS\b.*Premium-SMS.*Telegram", zeile), zeile


def test_ac12_3047_spec_ac23_nennt_premium_grenze_153():
    # doc-compliance-test
    text = _lies("docs/specs/modules/feat_3047_einstellung_gleich_mail_pruefkatalog.md")
    ac23 = [z for z in text.splitlines() if z.lstrip("- *").startswith("AC-23")
            or "**AC-23" in z]
    assert ac23, "AC-23 nicht gefunden"
    assert any("153" in z for z in ac23), ac23
