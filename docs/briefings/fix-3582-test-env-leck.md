---
spec_file: docs/specs/modules/env_sammel_waechter_3582.md
spec_sha256: 1d33bfbc19d5bed44433a4498e0226e64ca8ef832d4d2d0dc0772daded7e1961
spec_frozen_sha256: 513ea411d5140ab4b9233b15daa75ad0c69ef603a6fc3dcdf54f3f3dc1f3c091
---

# PO-Briefing: fix-3582-test-env-leck

- **Spec:** docs/specs/modules/env_sammel_waechter_3582.md
- **Issue:** #3582
- **Erstellt:** 2026-12-01

## Was gebaut wird

Der komplette Offline-Testlauf wird stabil, weil Testdateien einander keine Einstellungen mehr weitergeben und zwei langsame Tests mehr Zeit bekommen.

## Definition of Done

Der komplette Offline-Testlauf ist grün, die vier bisher wackelnden Tests bestehen reproduzierbar, und alle sechs Prüfungen der Auslieferung sind grün.

## Wie geprüft wird

Echte Testläufe mit Sondermodulen belegen die Isolation samt Gegenprobe ohne Schutz; das ursprüngliche Server-Leck selbst ist auf diesem Rechner nur nachgestellt.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
