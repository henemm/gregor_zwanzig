# doc-compliance-test
"""#3368 AC-5: die PO-Entscheidung (Vorlage uebernehmen/Zuruecksetzen uebernimmt die Folge der Vorlage)
steht als ADR-Nachtrag und in beiden betroffenen Spec-Zeilen -- keine stille Abloesung."""
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]


def _text(rel: str) -> str:
    return (REPO / rel).read_text(encoding="utf-8")


def test_adr_0109_traegt_nachtrag_3368():
    adr = _text("docs/adr/0109-reiterstruktur-wetter-zustellung.md")
    assert "Nachtrag 2026-11-30 (Issue #3368" in adr
    assert "2026-12-01" in adr and "Zurücksetzen" in adr
    assert "Nachtrag 2026-11-30" in _text("docs/adr/README.md")


def test_spec_zeilen_verweisen_auf_den_nachtrag():
    assert "#3368" in _text("docs/specs/modules/feat_2794_s3a_teil3_wetter.md")
    assert "#3368" in _text("docs/specs/modules/feat_3047_einstellung_gleich_mail_pruefkatalog.md")
