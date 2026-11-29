---
entity_id: fix_2951_vorzustand_neue_testdateien
type: bugfix
created: 2026-11-29
updated: 2026-11-29
status: approved
workflow: fix-2951-vorzustand-neue-dateien
version: "1.0"
tags: [gate, tooling, tdd]
---

# Commit-Gate: neue Testdateien im Vorzustandslauf

## Approval

- [x] Approved (reines Tooling, Tech-Lead-Freigabe nach CLAUDE.md-Rollen)

## Purpose

Der Vorzustandslauf von `touched_tests_gate.py` bekam auch Testdateien, die im letzten Commit noch
nicht existierten. pytest brach mit Exit 4 ab, das Gate wertete das als "Vorzustand unbekannt" und
liess eine mitcommittete Regression in einer bestehenden Testdatei durch (#2951).

## Source

- **File:** `.claude/hooks/touched_tests_gate.py`
- **Identifier:** `_vorzustand_messen`

> Schicht-Hinweis: reines Tooling, kein Produktivcode.

## Acceptance Criteria

**AC-1:** Given eine neue gruene Testdatei und eine Regression in einer bestehenden Testdatei derselben Schicht / When beides gemeinsam committet wird / Then blockiert das Gate mit Exit 2 und meldet keinen unbekannten Vorzustand.

**AC-2:** Given ein neues Modul, dessen einzige Testdatei neu und rot ist / When committet wird / Then laesst das Gate in Phase TDD-RED durch und blockiert in jeder anderen Phase, ohne "Vorzustand unbekannt".

## Umsetzung

Im Abzug nur vorhandene Ziele an den Laeufer geben; existiert keines, ist der Vorzustand leer
(alles neu angelegt). Bekannte Grenze: eine umbenannte Testdatei gilt unter neuem Namen als neu
angelegt (nur in Phase TDD-RED relevant).
