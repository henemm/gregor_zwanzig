"""Wächter #3314: Auto-Modus löst die Pflicht-Freigabe jeder Spec ab (ADR-0135).

KEIN Verhaltensnachweis im Produktsinn (CLAUDE.md-Ausnahme ``# doc-compliance-test``):
geprüft wird, dass die Regelstellen dieselbe Freigaberegel nennen. Vorher verlangten
ADR-0099 Punkt 1, CLAUDE.md, ``docs/reference/workflow_und_agenten.md`` und
``.claude/commands/README.md`` die PO-Freigabe jeder Spec ohne Ausnahme, obwohl der
PO am 2026-11-24 den Auto-Modus (grüne Briefing-Ampel gibt frei) eingeschaltet hat.

Regel-Budget: Prüfdatum 2027-03-03 — kein nachweisbarer Fang → Rückbau.
"""

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
ADR_DIR = REPO / "docs" / "adr"
CLAUDE_MD = REPO / "CLAUDE.md"
WORKFLOW_REF = REPO / "docs" / "reference" / "workflow_und_agenten.md"
COMMANDS_README = REPO / ".claude" / "commands" / "README.md"
ADR_0099 = ADR_DIR / "0099-autonomer-deploy-ohne-freigabe-halt.md"

REGELSTELLEN = [CLAUDE_MD, WORKFLOW_REF, COMMANDS_README]


def _text(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def _adr_0135() -> Path:
    treffer = sorted(ADR_DIR.glob("0135-*.md"))
    assert treffer, "ADR-0135 (Auto-Modus-Freigabe) fehlt in docs/adr/"
    return treffer[0]


def test_ac4_adr_0135_existiert_und_steht_im_index():  # doc-compliance-test
    datei = _adr_0135()
    index = _text(ADR_DIR / "README.md")
    assert f"]({datei.name})" in index, "ADR-0135 steht nicht im Index docs/adr/README.md"


def test_ac4_adr_0099_ist_teilweise_durch_0135_abgeloest():  # doc-compliance-test
    status = next(z for z in _text(ADR_0099).splitlines() if z.startswith("- **Status:**"))
    assert "Teilweise abgelöst durch" in status and "0135" in status, status


def test_ac1_ac6_adr_0135_beschreibt_ampel_modus_und_geltungsbereich():  # doc-compliance-test
    text = _text(_adr_0135())
    assert "auto-approve" in text, "ADR-0135 nennt den Freigabeweg workflow.py auto-approve nicht"
    assert re.search(r"grün", text, re.I) and "Ampel" in text, "grüne Ampel als Bedingung fehlt"
    assert "manual" in text, "Modus manual (PO gibt frei) fehlt"
    assert "#3761" in text, "Geltungsbereich Cloud/Folge-Issue #3761 fehlt"


def test_ac3_regelstellen_nennen_die_auto_ausnahme():  # doc-compliance-test
    for pfad in REGELSTELLEN:
        text = _text(pfad)
        assert "ADR-0135" in text, f"{pfad.relative_to(REPO)} verweist nicht auf ADR-0135"
        assert "Ampel" in text, f"{pfad.relative_to(REPO)} nennt die Ampel-Bedingung nicht"


def test_ac2_po_freigabe_bleibt_fuer_manual_und_rote_ampel():  # doc-compliance-test
    for pfad in REGELSTELLEN:
        assert "approved" in _text(pfad), (
            f"{pfad.relative_to(REPO)} nennt die PO-Freigabe (`approved`) nicht mehr"
        )
