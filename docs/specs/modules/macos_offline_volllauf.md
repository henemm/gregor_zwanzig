---
entity_id: macos_offline_volllauf
type: bugfix
created: 2026-12-13
updated: 2026-12-13
status: draft
workflow: fix-3856-macos-volllauf
supersedes: []
version: "1.0"
tags: [tests, macos, qa-gate, ci]
---

# Lokaler Offline-Volllauf auf macOS (iMac) ohne override grün

## Approval

- [ ] Approved

## Purpose

Der lokale Offline-Volllauf (`qa_gate.py --run`, Phase 6b) soll auf dem iMac (macOS) ohne getipptes `override` grün enden. Heute sind dort 26 Tests rot (25 umgebungsabhängig, 1 Zeit-Flake), auch auf unverändertem main; die Ursachen liegen in sieben Gruppen A bis G und werden in Tests bzw. einer Zeile Shellskript behoben. Die Linux-CI bleibt unverändert Pflicht.

## Source

- **File:** `tests/tdd/` (neun Testdateien, siehe Scope) und `scripts/ci_prod_gate.sh`
- **Identifier:** Testfunktionen je Gruppe A bis G; Array-Expansion `scope_args` in `scripts/ci_prod_gate.sh` (Zeilen 49-54)

Schicht: reiner Test-/Skript-Scope. Kein Frontend, keine Go-API, kein Python-Core (`src/`, `api/`). Kein Trip/Compare-Pendant, keine Nutzerdaten, keine Kanalinhalte betroffen.

## Estimated Scope

- **LoC:** ca. 40-70 (Testcode zählt nicht gegen das App-Code-Limit; App-Code: 1 Zeile Shell)
- **Files:** 9 Testdateien + 1 Shellskript (10)
- **Effort:** medium

## Scope

- **In Scope:** die neun Testdateien der Gruppen A bis G und die Array-Expansion in `scripts/ci_prod_gate.sh`.
- **Out of Scope:** Code unter `src/`/`api/`/`internal/`, Plugin-Bug henemm/agent-os-openspec#885, Basislinien-Gate (Variante 3), neue macOS-Rote (Folge-Issue).

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `pytest_socket` (`SocketConnectBlockedError`) | Bibliothek | Gruppe F: Ausnahme, die der Loopback-Wächter der lokalen Offline-Form wirft und die kein `OSError` ist |
| `.claude/hooks/qa_gate.py` | Plugin-Gate | Wertet pytest-Summary aus: `failed>0` rot, `skipped` erlaubt solange `passed>0` (Z. 239-262); macht begründete `skipif` gate-wirksam |
| `.claude/hooks/prod_selftest.py` (Z. 983-994) | Modul | Gruppe A: echter `sudo -n find`, nur Gegenstand der Testweiche, nicht geändert |
| `.claude/hooks/staging_gate.py` | Modul | Gruppe E: Scope-Ableitung aus HEAD~1..HEAD, nicht geändert |
| `tests/_loopback_port_guard.py` | Testhilfe | Gruppe F/C2: Quelle der `SocketConnectBlockedError`, nicht geändert |
| `.github/workflows/ci.yml` (Z. 72-80) | CI | Referenz: CI-Form nutzt `$TDD_EXCLUDES` statt `--loopback-own-ports`; muss unverändert grün bleiben |

## Implementation Details

Variante 1 (gewählt): alle Gruppen reparieren. Kein Code in `src/`. Bedingungen jedes `skipif` binden an `darwin` bzw. fehlende Linux-Eigenschaft und sind auf Linux-CI immer falsch.

| Gruppe | Datei | Maßnahme | Linux |
|---|---|---|---|
| A sudo | `tests/tdd/test_prod_selftest_1708c_dead_trips_guard.py` (3 Tests) | `skipif(sys.platform == "darwin" und `sudo -n true` scheitert)` mit Begründung; Test prüft weiter den echten Prod-Pfad | unverändert, Skip greift nie |
| B1 GNU date | `tests/tdd/test_gestern_zone_hilfe.py::test_ac3…` (5) | Plattformweiche im Test (Z. 22-29): Linux `date --date=@ts`, Darwin `date -r ts`; bleibt unabhängiger Prozess mit `TZ=` | unverändert |
| B2 bash 3.2 | `scripts/ci_prod_gate.sh` (löst `tests/test_ci_prod_gate.py` 5 und `tests/test_e2e_nachweis_transport.py` 3) | `"${scope_args[@]}"` ersetzt durch `${scope_args[@]+"${scope_args[@]}"}` (eine Zeile, bash 4/5 identisch) | identisch |
| C1 /proc | `tests/tdd/test_prod_send_release.py::test_f005_open_locked_rechecks_inode…` | `skipif(not os.path.isdir("/proc/self/fd"))` | unverändert |
| C2 AF_UNIX | `tests/tdd/test_loopback_port_guard_offline_lauf.py::test_fixloop8_unix_socket…` | Pfad-Test: kurzer Socket-Pfad (`tempfile.mkdtemp(dir="/tmp")`); Abstract-Namespace-Test: `skipif(nicht Linux)`; äußere Zusicherung "2 passed" plattformabhängig (Darwin "1 passed, 1 skipped") | "2 passed" wie bisher |
| D Symlink | `tests/tdd/test_telegram_origin_guard.py::test_checkout_root…` | Erwartung als `Path(...).resolve()` vergleichen; Marker `# gz-main-path` erhalten; Produktcode `src/app/origin_guard.py` unverändert | identisch |
| E Checkout-Stand | `tests/tdd/test_staging_gate.py` (4 `--write-verdict`-Tests) | `--scope backend` explizit mitgeben, damit das Ergebnis nicht vom HEAD des echten Checkouts abhängt (berührt der letzte Commit das Frontend, verlangt das Browser-Gate Zugangsdaten, Exit 1) | entkoppelt vom echten HEAD |
| F Loopback-Wächter | `tests/tdd/test_core_mail_egress_deny.py::test_ac6…` | fängt zusätzlich `SocketConnectBlockedError` (Import aus `pytest_socket`); Zusicherung "kein EgressBlockedError" bleibt | lokal Linux jetzt grün |
| G Zeit-Flake | `tests/tdd/test_radar_parallel_fetch.py::test_ac12…` | Verzögerung 0,5 s auf 1,0 s, Schwelle 0,6 bleibt | ca. +0,5 s Laufzeit |

**Vorprüfung Gruppe E (durchgeführt):** `grep` in `tests/tdd/test_staging_gate.py` zeigt, dass die Scope-Auto-Ableitung dort separat abgedeckt ist: `_detect_committed_scope()` hat eine eigene Klasse (`test_scope_detection_returns_valid_string`, Z. 483 ff.), und alle `--check`-Tests nutzen bereits explizit `--scope=backend` bzw. `--scope=docs-only` (Z. 270 ff.). Zusätzlich decken eigene Dateien die Ableitung ab: `test_staging_gate_scope_basis.py`, `test_staging_gate_ancestor_scope.py`, `test_issue_1084_gate_scope_cache.py`, `test_issue_1096_gate_scope_selfpoison.py`, `test_fix_1428_preflight_scope_base.py`, `test_issue_1121_git_diff_returncode.py`, `test_issue_784_staging_gate_worktree_head.py`. Die vier `--write-verdict`-Tests haben die Ableitung nicht zum Gegenstand; das explizite `--scope backend` verliert keine Abdeckung. Bei der Umsetzung ist vor dem Ändern nochmals zu bestätigen, dass `--write-verdict` den Parameter `--scope` akzeptiert; andernfalls Test-Repo mit festem HEAD (`_run_gate_in`) nutzen.

Reihenfolge: (1) F, G, E, D (Linux lokal belegbar), (2) B2 Skript, (3) A, B1, C1, C2 (Plattformweichen, Linux: 0 neue Skips), (4) Volllauf auf dem iMac in eigener Sitzung (ein `ssh imac '…pytest…'`-Volllauf ist durch `broad_test_run_gate.py:127` gesperrt), Ausgabe unter `docs/artifacts/fix-3856-macos-volllauf/`.

Out of Scope: Plugin-Bug henemm/agent-os-openspec#885 (`config_loader` liest im Worktree evtl. `openspec.yaml` des Haupt-Checkouts); Basislinien-Gate gegen main (Variante 3, verworfen); neu auftauchende, bisher maskierte macOS-Rote werden als Folge-Issue geführt, nicht in diesen Scope gezogen.

## Expected Behavior

- **Input:** Offline-Volllauf (`qa_gate.py --run`) auf dem iMac bzw. lokaler Offline-Form auf Linux mit `--loopback-own-ports`; Linux-CI mit `$TDD_EXCLUDES`.
- **Output:** 0 failed; auf macOS höchstens begründete skips (Gruppen A, C1, C2-Abstract-Socket); Linux-CI mit derselben skipped-Zahl wie main.
- **Side effects:** Keine. Kein App-Code, keine neuen Abhängigkeiten, keine Berechtigungen, keine AppStorage-/Datenschlüssel. Einzige Prod-nahe Datei ist `scripts/ci_prod_gate.sh` (nur Array-Expansion).

## Acceptance Criteria

- **AC-1:** Given der iMac ohne passwortloses sudo / When die drei Tests aus `test_prod_selftest_1708c_dead_trips_guard.py` laufen / Then sind sie auf macOS mit Begründung übersprungen statt rot, und auf Linux (sudo mit NOPASSWD) werden sie unverändert ausgeführt und bestehen
  - Test: Lauf der Datei auf Linux zeigt 3 passed, 0 skipped; Lauf auf dem iMac zeigt 0 failed.
- **AC-2:** Given macOS mit BSD-`date` / When `test_gestern_zone_hilfe.py::test_ac3…` (5 Tests) einen Zeitstempel in einer Fremdzone formatiert / Then läuft der Test auf Darwin mit `date -r` und auf Linux weiter mit `date --date=@`, und alle 5 bestehen auf beiden Plattformen
  - Test: Lauf der Datei auf Linux und auf dem iMac mit je 0 failed.
- **AC-3:** Given ein leeres `scope_args`-Array unter bash 3.2 mit `set -u` / When `scripts/ci_prod_gate.sh` ohne Scope-Angabe aufgerufen wird / Then bricht es nicht mit "unbound variable" ab, und unter bash 4/5 auf Linux ist Ablauf und Exit-Code identisch zu vorher
  - Test: `tests/test_ci_prod_gate.py` (5) und `tests/test_e2e_nachweis_transport.py` (3) sind auf dem iMac und auf Linux grün.
- **AC-4:** Given eine Plattform ohne `/proc/self/fd` (macOS) / When `test_f005_open_locked_rechecks_inode…` läuft / Then wird der Test mit Begründung übersprungen, und auf Linux wird er ausgeführt und besteht
  - Test: Linux-Lauf zeigt passed, iMac-Lauf zeigt skipped statt failed.
- **AC-5:** Given macOS mit Socket-Pfadlimit von 104 Byte und ohne Abstract-Namespace / When `test_fixloop8_unix_socket…` läuft / Then besteht der Pfad-Test mit kurzem Socket-Pfad unter `/tmp`, der Abstract-Namespace-Test wird auf macOS übersprungen, und auf Linux laufen weiterhin beide Tests mit "2 passed"
  - Test: Linux-Lauf liefert "2 passed"; iMac-Lauf liefert "1 passed, 1 skipped" und 0 failed.
- **AC-6:** Given `/home` ist auf macOS ein Symlink nach `/System/Volumes/Data/home` / When `test_checkout_root…` in `test_telegram_origin_guard.py` den Checkout-Pfad vergleicht / Then vergleicht der Test gegen den aufgelösten Pfad und besteht auf macOS wie auf Linux, ohne dass `src/app/origin_guard.py` geändert wird
  - Test: Lauf auf Linux und auf dem iMac mit 0 failed; `git diff` enthält keine Änderung unter `src/`.
- **AC-7:** Given ein echter Checkout, dessen letzter Commit das Frontend berührt / When die vier `--write-verdict`-Tests in `test_staging_gate.py` laufen / Then sind sie unabhängig vom HEAD des Checkouts grün, weil sie `--scope backend` explizit setzen, und die Scope-Ableitung bleibt durch die bestehenden Scope-Tests (`test_scope_detection_returns_valid_string`, `test_staging_gate_scope_basis.py` u. a.) abgedeckt
  - Test: Lauf der Datei auf einem Stand mit Frontend-Commit als HEAD und auf Stand mit Backend-Commit, jeweils 0 failed.
- **AC-8:** Given die lokale Offline-Form mit `--loopback-own-ports` / When `test_core_mail_egress_deny.py::test_ac6…` einen blockierten Verbindungsversuch auslöst / Then fängt der Test auch `SocketConnectBlockedError` ab und besteht, ohne die Zusicherung "kein EgressBlockedError" zu lockern
  - Test: Lauf der Datei lokal auf Linux mit `--loopback-own-ports` und in der CI-Form mit je 0 failed.
- **AC-9:** Given ein iMac unter hoher Last (Load ca. 17) / When `test_radar_parallel_fetch.py::test_ac12…` die Parallelität über die Wandzeit prüft / Then besteht der Test mit 1,0 s Verzögerung gegen die unveränderte Schwelle 0,6 und bleibt dabei ein Nachweis, dass parallel statt seriell abgerufen wird
  - Test: Lauf unter künstlicher Last und einzeln jeweils grün; serielle Abrufvariante (Mutation per String-Ersetzung) lässt den Test rot werden.
- **AC-10:** Given die Änderung an den Tests und `scripts/ci_prod_gate.sh` / When die Linux-CI (alle 6 Checks) läuft / Then sind alle Checks grün und die Zahl der skipped Tests ist gleich der des aktuellen main, weil keine Plattformbedingung auf Linux greift
  - Test: Vergleich der pytest-Summary des CI-Jobs `test` im PR mit der von main: gleiche skipped-Zahl, 0 failed.
- **AC-11:** Given der Linux-Server mit lokaler Offline-Form (`--loopback-own-ports`) / When die neun betroffenen Testdateien gemeinsam laufen / Then ist das Ergebnis 0 failed
  - Test: pytest über die neun Dateien (plus die beiden Skript-Testdateien), Ausgabe mit "0 failed".
- **AC-12:** Given eine Sitzung auf dem iMac mit dem Stand dieses Branches / When der Volllauf über `qa_gate.py --run` (Befehl aus `openspec.yaml` `qa_gate.test_command`) ausgeführt wird / Then endet er mit 0 failed, Phase 6b besteht ohne getipptes `override`, und die Ausgabe liegt unter `docs/artifacts/fix-3856-macos-volllauf/`
  - Test: Artefakt `docs/artifacts/fix-3856-macos-volllauf/test-run-output.txt` zeigt die pytest-Summary mit 0 failed und Commit passend zum Stand; Gate-Ereignis ohne override.

## Test Plan

- Linux lokal (Offline-Form mit `--loopback-own-ports`): die neun Testdateien plus `tests/test_ci_prod_gate.py` und `tests/test_e2e_nachweis_transport.py` gezielt, 0 failed (AC-1 bis AC-9, AC-11).
- RED-Nachweis vor dem Fix: Gruppe F (`test_ac6`) ist lokal auf Linux rot; Gruppe B2 per `bash --posix`-freiem Lauf eines leeren Arrays unter `set -u` mit bash 3.2-Semantik bzw. auf dem iMac; Gruppe E auf einem Stand mit Frontend-Commit als HEAD.
- Mutations-Gegenprobe: G seriell statt parallel → rot; F Zusicherung „kein EgressBlockedError" entfernt/verfälscht → rot; skipif-Bedingungen auf Linux erzwungen wahr → skipped-Zahl steigt (AC-10 fängt das).
- Linux-CI: alle 6 Checks grün, skipped-Zahl gleich main (AC-10).
- iMac: Volllauf `qa_gate.py --run` in einer Sitzung auf dem iMac, Ausgabe nach `docs/artifacts/fix-3856-macos-volllauf/` (AC-12).

## Definition of Done

- AC-1 bis AC-12 erfüllt und belegt; Linux-CI grün mit unveränderter skipped-Zahl.
- iMac-Volllauf 0 failed, Phase 6b ohne `override`; Artefakt committet.
- Issue #3856 mit Ergebnis kommentiert; neue macOS-Rote (falls vorhanden) als Folge-Issue angelegt und eingeordnet.

## Known Limitations

- Der macOS-Nachweis (AC-12) ist nur in einer Sitzung auf dem iMac erbringbar, weil ein Volllauf per `ssh` durch `broad_test_run_gate.py:127` gesperrt ist.
- Weitere bisher maskierte macOS-Rote sind möglich; sie werden als Folge-Issue geführt, nicht in diesem Ticket behoben.
- Skips auf macOS (Gruppen A, C1, C2-Abstract) verringern dort die Abdeckung; der echte Pfad bleibt in der Linux-CI geprüft.
- Plugin-Bug henemm/agent-os-openspec#885 (Worktree liest evtl. `openspec.yaml` des Haupt-Checkouts) bleibt offen und ist nicht Teil dieses Tickets.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Reine Test-Reparatur plus eine Zeile Shell ohne Entscheidungsfläche aus `docs/adr/`. Verworfene Alternativen: Variante 2 (nur echte Defekte reparieren, Rest per skipif; mehr Skips) und Variante 3 (Gate gegen main-Basislinie im Plugin; verschiebt das Problem und kollidiert mit #885). Die Entscheidung würde kippen, wenn der iMac-Lauf nach der Reparatur wiederholt neue plattformgebundene Rote zeigt; dann Basislinien-Gate als Folge-Ticket im Plugin.

## Changelog

- 2026-12-13: Initial spec created (Issue #3856, Variante 1)
