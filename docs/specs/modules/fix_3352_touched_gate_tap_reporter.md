---
entity_id: fix_3352_touched_gate_tap_reporter
type: bugfix
created: 2026-11-29
updated: 2026-11-29
status: approved
workflow: fix-3352-touched-gate-tap
version: "1.0"
tags: [gate, tooling, tdd]
---

# Commit-Gate: Frontend-Testlauf fest mit TAP-Reporter

## Approval

- [x] Approved (reines Tooling, keine Produktentscheidung; Tech-Lead-Freigabe nach CLAUDE.md-Rollen)

## Purpose

`touched_tests_gate.py` wertet die Ausgabe von `node --test` als TAP aus. Ab Node 23 ist ohne TTY
der spec-Reporter Standard; die Auswertung fand dann keine Einzeltests, es blieb nur der Ersatzname
"frontend: rot". Die RED-Ausnahme aus `fix_2503_red_tests_gate` griff im Frontend nicht (#3352).

## Source

- **File:** `.claude/hooks/touched_tests_gate.py`
- **Identifier:** `_lauf_frontend`

> Schicht-Hinweis: reines Tooling, kein Produktivcode.

## Acceptance Criteria

**AC-1:** Given Phase TDD-RED und eine Node-Version mit spec-Standard-Reporter / When ein neu angelegter roter Frontend-Test committet wird / Then laesst das Gate durch und nennt den Test als neu angelegt.

**AC-2:** Given Phase TDD-RED und spec-Standard-Reporter / When ein vorher gruener Frontend-Test durch eine Quellaenderung rot wird / Then blockiert das Gate (Exit 2).

## Umsetzung

`--test-reporter=tap` fest im Aufruf. Tests stellen Node 26 per PATH-Vorsatz nach (eigener `node`,
der ohne ausdruecklichen Reporter `--test-reporter=spec` voranstellt).
