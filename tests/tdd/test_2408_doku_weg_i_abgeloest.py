# doc-compliance-test
"""AC-8 (Issue #2408): die frühere Spec-Entscheidung „Weg (i)“ ist als
abgelöst gekennzeichnet und ADR-0077 trägt den Nachtrag zur Richtung.

SPEC: docs/specs/modules/alert_metric_resolution.md (AC-8)

Reine Doku-Konsistenz (Ausnahme Dateiinhalt-Check); die
Verhaltensnachweise stehen in `test_2408_alarm_metrik_aufloesung.py`.
"""
from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SPEC = ROOT / "docs" / "specs" / "modules" / "alert_metric_channels.md"
ADR = ROOT / "docs" / "adr" / "0077-metrik-genaue-kanal-schicht-als-top-level-map.md"


def test_ac8_spec_markiert_weg_i_als_abgeloest():
    text = SPEC.read_text(encoding="utf-8")
    assert text.count("abgelöst durch #2408") >= 2, (
        "Zeile 90 und Implementation Details (S2) Punkt 6 müssen je als "
        "„abgelöst durch #2408“ gekennzeichnet sein"
    )


def test_ac8_adr_0077_traegt_nachtrag_zur_richtung():
    text = ADR.read_text(encoding="utf-8")
    assert "Renderer löst richtungsbewusst auf, Kanalpfad bleibt richtungsblind" in text
    assert "#2408" in text
