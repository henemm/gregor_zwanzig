# doc-compliance-test
"""Rueckbau-Waechter #3829: Ausnahmeliste, Frontend-Reste, Vertrag.

Spec: docs/specs/modules/feat_3829_winner_score_entfernen.md (AC-5, AC-6, AC-7).

Werkzeug-Klasse (CLAUDE.md-Ausnahme ``# doc-compliance-test``): liest Dateien
als DATEN. Das Verhalten belegen ``test_feat_3829_winner_score_entfernt.py``
(AC-1..AC-3) und der Namens-Waechter ``tests/test_altfeld_namen_sperre.py`` (AC-4).
Frontend-Build, ``svelte-check`` und Frontend-Tests laufen zusaetzlich in der CI.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

WURZEL = Path(__file__).resolve().parents[2]
AUSNAHMEN = WURZEL / "tests" / "unit" / "ein_katalog_ausnahmen.json"
FRONTEND = WURZEL / "frontend" / "src" / "lib"
VERTRAG = WURZEL / "docs" / "reference" / "api_contract.md"

#: Zahl der Eintraege auf origin/main beim Start von #3829 (59); die Liste
#: darf nur schrumpfen (Ratsche P3), dieser Rueckbau entfernt genau einen.
EINTRAEGE_VORHER = 59


# AC-5 -----------------------------------------------------------------------

def test_ac5_ausnahme_fuer_comparison_scoring_ist_entfernt():
    eintraege = json.loads(AUSNAHMEN.read_text(encoding="utf-8"))["eintraege"]
    assert "src/services/comparison_scoring.py" not in eintraege, (
        "Ausnahme fuer das geloeschte Modul steht noch in der Ratschenliste (#3829)"
    )
    assert len(eintraege) <= EINTRAEGE_VORHER - 1, (
        f"Ratschenliste muss schrumpfen: {len(eintraege)} Eintraege, erwartet <= "
        f"{EINTRAEGE_VORHER - 1}"
    )


# AC-6 -----------------------------------------------------------------------

def test_ac6_score_toggle_ist_entfernt():
    komponente = FRONTEND / "components" / "molecules" / "ScoreToggle.svelte"
    assert not komponente.exists(), "ScoreToggle.svelte ist unbenutzt und muss entfallen"
    index = (FRONTEND / "components" / "molecules" / "index.ts").read_text(encoding="utf-8")
    assert "ScoreToggle" not in index, "molecules/index.ts exportiert noch ScoreToggle"


def test_ac6_compare_row_ohne_score():
    typen = (FRONTEND / "types.ts").read_text(encoding="utf-8")
    block = re.search(r"export interface CompareRow \{(.*?)\n\}", typen, re.S)
    assert block, "interface CompareRow nicht gefunden"
    assert not re.search(r"^\s*score\??\s*:", block.group(1), re.M), (
        "CompareRow.score ist unbenutzt und muss entfallen (#3829)"
    )
    assert re.search(r"^\s*location_id\s*:", block.group(1), re.M), "CompareRow zerlegt?"


# AC-7 -----------------------------------------------------------------------

def test_ac7_vertrag_vermerkt_entfernung_unter_3829():
    text = VERTRAG.read_text(encoding="utf-8")
    absaetze = [a for a in re.split(r"\n\s*\n|\n- ", text) if "#3829" in a]
    assert absaetze, "api_contract.md vermerkt die Entfernung unter #3829 nicht"
    assert any("GET /api/compare" in a and "winner" in a and "score" in a for a in absaetze), (
        "Der #3829-Vermerk muss `GET /api/compare` und die entfallenen Felder "
        "`winner`/`score` nennen"
    )


def test_ac7_vertrag_behauptet_kein_fortbestehen_von_winner_score():
    text = VERTRAG.read_text(encoding="utf-8")
    assert "`.winner`/`.score` bleiben im Modell" not in text, (
        "api_contract.md behauptet noch, `.winner`/`.score` blieben im Modell (veraltet seit #3829)"
    )
