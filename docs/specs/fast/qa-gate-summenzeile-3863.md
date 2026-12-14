# Mini-Spec: qa-gate-summenzeile-3863

Issue #3863. Ein grüner Offline-Volllauf über `qa_gate.py --run` endet heute immer mit
AMBIGUOUS („Exit 0, Ausgabe nicht auswertbar“), weil im Artefakt die pytest-Summenzeile fehlt.

## Ursache (belegt)
`pyproject.toml` setzt in `addopts` bereits `-q`; `openspec.yaml` `qa_gate.test_command`
(seit c73d3590a, #3840) hängt ein zweites `-q` an ⇒ Verbosität −2. pytest 9.2.0
`_pytest/terminal.py:1284–1286` (`summary_stats`: `if self.verbosity < -1: return`) gibt dann
keine Summenzeile aus. Nachgestellt mit `tests/test_claude_md_budget.py` und denselben Flags:
mit zusätzlichem `-q` keine Summenzeile, ohne `28 passed, 6 warnings in 0.96s`.
Hooks, Echtbaum-Wächter und Socket-Flags sind unbeteiligt; das Plugin ist nicht betroffen.

## Scope

Zwei Dateien: `openspec.yaml` (eine Zeile) und ein neuer Regressionstest. Kein App-Code.

## Was ändert sich
- `openspec.yaml`: im `qa_gate.test_command` entfällt das zusätzliche `-q`
  (Verbosität −1 aus `addopts` bleibt, Fortschrittspunkte und `-rfE` unverändert).
- Neu: `tests/tdd/test_issue_3863_qa_gate_summenzeile.py` führt den konfigurierten
  `test_command` (ohne `nice`/`uv run`, mit `sys.executable -m pytest`, Projekt-`addopts` aktiv)
  gegen eine kleine benannte Testdatei aus und verlangt eine Summenzeile, die das Gate
  auswerten kann (`N passed … in …s`).

## Was darf sich nicht ändern
- Gate-Auswertung (`qa_gate.py`) bleibt unverändert; keine Lockerung, kein neuer Override.
- Netzsperre (`--disable-socket …`), `--ignore=tests/red/`, `-n 2 --dist loadgroup`, Timeout bleiben.
- `addopts` (Marker-Filter `not email and not live and not staging`) bleibt unverändert.

## Acceptance Criteria
- **AC-1:** Given der in `openspec.yaml` konfigurierte `qa_gate.test_command` samt Projekt-`addopts`, When er gegen eine kleine grüne Testdatei läuft, Then endet die Ausgabe mit einer pytest-Summenzeile der Form `N passed … in …s`.
- **AC-2:** Given ein `test_command`, der wie bisher ein zusätzliches `-q` trägt, When derselbe Regressionstest läuft, Then schlägt er fehl (die Summenzeile fehlt), sodass ein erneutes Doppel-`-q` nicht unbemerkt bleibt.
- **AC-3:** Given der echte grüne Offline-Volllauf über `qa_gate.py --run` in diesem Workflow, When das Gate die Ausgabe auswertet, Then lautet das Urteil VERIFIED ohne `override-ambiguous`, und Netzsperre sowie Ausschluss von `tests/red/` sind im Befehl unverändert enthalten.

## Test Plan
- RED: `tests/tdd/test_issue_3863_qa_gate_summenzeile.py` mit dem heutigen Befehl (Doppel-`-q`) rot.
- GREEN: nach der Config-Änderung grün; Gegenprobe AC-2 als zweiter Testfall mit absichtlich angehängtem `-q`.
- Abschluss: `qa_gate.py --run` (echter Volllauf) ⇒ VERIFIED ohne Override (AC-3).

## Definition of Done
- Regressionstest grün, Gegenprobe rot wie erwartet.
- `qa_gate.py --run` im Workflow ergibt VERIFIED ohne `override-ambiguous`.
- Issue #3863 mit Ursache und Ergebnis kommentiert, per PR ausgeliefert, CI grün.
