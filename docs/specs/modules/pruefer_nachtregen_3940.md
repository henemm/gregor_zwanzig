---
entity_id: pruefer_nachtregen_3940
type: module
created: 2026-12-26
updated: 2026-12-26
status: approved
supersedes: []
version: "1.0"
tags: [validator, briefing-mail]
---

# Prüfer Trip-Mail: Nachtregen gegen Kachel „kein Regen“ (#3940)

## Approval

- [x] Approved (Leitstand gregor, approved 2026-12-26)

## Purpose

Die Kachel „kein Regen“/„no rain“ gilt der Gehzeit. `briefing_mail_validator.py` darf Regen nur in der Tabelle „Nacht am Ziel“ nicht als Widerspruch melden.

## Source

- **File:** `.claude/hooks/briefing_mail_validator.py`
- **Identifier:** `_column_num_sum`, `_column_values`

## Estimated Scope

1 Prüfer-Datei, 2 Testdateien, unter 30 Zeilen.

## Expected Behavior

- **Input:** Trip-Mail (full) mit Kachel „kein Regen“, DE oder EN.
- **Output:** Befund `widerspricht Tabellen-Summe` nur bei Regen in den Etappen-Stundentabellen.
- **Side effects:** keine.

## Acceptance Criteria

- **AC-1:** Given trockene Gehzeit und Regen nur in der Nachttabelle / When der Prüfer die DE-Mail prüft / Then kein Befund „widerspricht Tabellen-Summe“, Exit 0.
- **AC-2:** Given dieselbe Lage in der EN-Mail („no rain“) / When der Prüfer prüft / Then kein Befund, Exit 0.
- **AC-3:** Given Regen in der Gehzeit-Tabelle bei Kachel „kein Regen“, auch mit zusätzlichem Nachtregen / When der Prüfer prüft / Then Befund „widerspricht Tabellen-Summe“ und Exit 1.
