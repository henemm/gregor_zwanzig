# Adversary Dialog — qa-gate-summenzeile-3863
Spec: docs/specs/fast/qa-gate-summenzeile-3863.md
Datum: 2026-12-14 14:51

## Checkliste
- [x] **AC-1:** Given der in `openspec.yaml` konfigurierte `qa_gate.test_command` samt Projekt-`addopts`, When er gegen eine kleine grüne Testdatei läuft, Then endet die Ausgabe mit einer pytest-Summenzeile der Form `N passed … in …s`. — PROVEN
- [x] **AC-2:** Given ein `test_command`, der wie bisher ein zusätzliches `-q` trägt, When derselbe Regressionstest läuft, Then schlägt er fehl (die Summenzeile fehlt), sodass ein erneutes Doppel-`-q` nicht unbemerkt bleibt. — PROVEN
- [x] **AC-3:** Given der echte grüne Offline-Volllauf über `qa_gate.py --run` in diesem Workflow, When das Gate die Ausgabe auswertet, Then lautet das Urteil VERIFIED ohne `override-ambiguous`, und Netzsperre sowie Ausschluss von `tests/red/` sind im Befehl unverändert enthalten. — statischer Teil PROVEN; Lauf-Teil über `qa_gate.py --run` (Schritt 8d, test-run-output.txt)

## Dialog

### Runde 1
**Adversary:** Liest der Test wirklich den Befehl, den das Gate ausführt, und prüft er dieselbe Summenzeilen-Form?
**Implementierer:** Ja. Der Test lädt die echte `openspec.yaml` per `yaml.safe_load`, zerlegt `qa_gate.test_command` per `shlex` und führt die Flags nach `pytest` mit `sys.executable -m pytest` im Repo-Root aus (Projekt-`addopts` aktiv).
Code reference: tests/tdd/test_qa_gate_command_summary_line.py:36
Code reference: tests/tdd/test_qa_gate_command_summary_line.py:43
Die Summenzeilen-Regex ist wörtlich die des Gates (`line_re`), zusätzlich wird `N passed … in Xs` verlangt.
Code reference: tests/tdd/test_qa_gate_command_summary_line.py:25
Code reference: /home/hem/.claude/plugins/cache/henemm-private/agent-os-openspec/4.48.50/core/hooks/qa_gate.py:164
Lauf: `uv run pytest tests/tdd/test_qa_gate_command_summary_line.py` ⇒ `2 passed, 2 warnings in 3.10s`. RED gegen alten Befehl: `1 failed, 1 passed` (AC-1 rot, Artefakt red-targeted.txt).
AC-3 statisch: `git diff openspec.yaml` zeigt nur das entfernte ` -q`; Netzsperre, `--ignore=tests/red/`, `-n 2 --dist loadgroup`, `timeout: 3000` unverändert; `pyproject.toml` ohne Diff; `qa_gate.py` (Plugin) unverändert.
Code reference: openspec.yaml:291

Mutations-Gegenprobe (String-Ersetzung, Sicherung im Scratchpad, Wiederherstellung per diff geprüft):
| Nr. | Mutation | Ergebnis |
|---|---|---|
| a | ` -q` wieder in `openspec.yaml` | `test_ac1` ROT (gefangen) |
| b | Gegenprobe ohne angehängtes `-q` | `test_ac2` ROT (gefangen) |
| c | `-rfE` → `-rfEX` | grün (erwartet; Test liest die Config) |
| d | `_PASSED_IN_RE`-Prüfung entfernt | grün (F-LOW1) |
| e | `-n 2 --dist loadgroup`, `--loopback-own-ports` entfernt | grün (F-MED1) |
| f | `--disable-socket` → unbekanntes Flag | `test_ac1` ROT (nur über Argparse-Fehler) |

### Runde 2
**Adversary:** Wer bewacht „unverändert enthalten“ aus AC-3? F-MED1 (MEDIUM, nicht blockierend): Netzsperre/`tests/red/`-Ausschluss/`-n 2` werden vom Test nur übernommen, nicht gezielt geprüft. F-LOW1 (LOW): `_PASSED_IN_RE` ist redundant zum Exit-Code-Assert. Dateiname weicht von der Spec ab (Testnamen-Gate verbietet Issue-Nummern) — funktional irrelevant.
**Implementierer:** F-MED1 liegt außerhalb von AC-1/AC-2 und der Spec-Scope-Grenze (keine Lockerung, keine Zusatzprüfung verlangt); die Befehlsform wird im Repo bereits durch den bestehenden `broad_test_run_gate` erzwungen, und der Lauf-Teil von AC-3 wird durch den echten `qa_gate.py --run` belegt. F-LOW1: kein Handlungsbedarf. Dateiname: Abweichung wird im Issue dokumentiert.
Code reference: tests/tdd/test_qa_gate_command_summary_line.py:57

## Herkunft der Vorbedingungen

Datenbasis des Regressionstests ist `tests/test_claude_md_budget.py` (existierende, netzfreie Testdatei, 28 Tests). Der geprüfte Befehl stammt live aus `openspec.yaml`, nicht aus einer Fixture.

## Verdict

VERDICT: VERIFIED — AC-1 und AC-2 belegt, Mutationen a, b, f gefangen, Gate-Regex identisch, nur `-q` geändert. Nicht blockierend: F-MED1, F-LOW1. Lauf-Teil von AC-3 über `qa_gate.py --run`.

## Geprüfte Dateien

- sha256:abc9e463b3195c5f728e59acae9fd638e1c1d104d47a310b8efe293ce49c0ba4  /home/hem/.claude/plugins/cache/henemm-private/agent-os-openspec/4.48.50/core/hooks/qa_gate.py
- sha256:299ee66d788a5f41df743e539ca04f3f45d37d75c711deefa6bbf9d124aa7175  openspec.yaml
- sha256:8d030ad4e7b2322ff69ebc4e2cf676e3fc300d19961ba17e4c4a379e858fed1d  tests/tdd/test_qa_gate_command_summary_line.py

## Prüfbasis

- base: 3c6ad49687b66bb30ea034621630a4f912106e1e
- blob:c4769147c645a3d85c86455c889bfedd243429e1  openspec.yaml
- blob:21188482fece5087aa82db769ac46a0af68dcd1f  tests/tdd/test_qa_gate_command_summary_line.py
- fp:dcce1c7f1b82b535b270fcd4566e6563e1af462591fb893f9563e0b31e1cfda1  openspec.yaml
- fp:79f35554a1b41a7058c85565b6ff62450b9131af6c4c212a279e0bad314848ce  tests/tdd/test_qa_gate_command_summary_line.py
