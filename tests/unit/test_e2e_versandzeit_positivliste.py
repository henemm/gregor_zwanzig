# doc-compliance-test
"""#3672: Versandzeit-E2E laeuft in der CI (Positivliste + Filter A).

Kern-Schicht, deterministisch, ohne Netz und ohne Mock. Dateiinhalt ist hier selbst
die Zusicherung: der CI-Job `e2e` liest genau `.github/ci_e2e_specs.txt` und der
Filter A der E2E-Ratsche schliesst Specs mit fester Pause/Skip aus. Das Verhalten
(Versandzeit haelt nach Neuladen) prueft die Playwright-Spec selbst.
Spec: docs/specs/modules/fix_3672_versandzeit_ci_positivliste.md

Pfadregel #1409: Pfade relativ zu DIESER Datei, sonst pruefte der Test aus dem
Worktree die Hauptrepo-Kopie.
"""
from __future__ import annotations

import re
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
POSITIVLISTE = REPO / ".github" / "ci_e2e_specs.txt"
SPEC = REPO / "frontend" / "e2e" / "versandzeit-stundenwahl.spec.ts"
EINTRAG = "e2e/versandzeit-stundenwahl.spec.ts"
# Filter A der Positivliste (Kopf von ci_e2e_specs.txt): feste Pause oder Skip.
_FILTER_A = re.compile(r"waitForTimeout|test\.skip|test\.fixme|describe\.skip")


def test_versandzeit_spec_steht_auf_der_ci_positivliste():
    """AC-2: GIVEN die Positivliste WHEN die CI sie liest THEN laeuft die Spec mit."""
    zeilen = [z.strip() for z in POSITIVLISTE.read_text(encoding="utf-8").splitlines()]
    assert EINTRAG in zeilen, (
        f"{EINTRAG} fehlt auf der CI-Positivliste -- die Versandzeit-Faelle (#1379) "
        "laufen dann nie in der CI, nur in /e2e-verify"
    )


def test_versandzeit_spec_erfuellt_filter_a():
    """AC-1/AC-2: GIVEN der Spec-Quelltext WHEN Filter A greift THEN kein Treffer
    (keine feste Pause, kein Skip)."""
    quelltext = SPEC.read_text(encoding="utf-8")
    treffer = sorted({m.group(0) for m in _FILTER_A.finditer(quelltext)})
    assert not treffer, f"Filter A trifft die Versandzeit-Spec: {treffer}"
