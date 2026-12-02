---
spec_file: docs/specs/modules/fix_3672_versandzeit_ci_positivliste.md
spec_sha256: 1b39404eb9060a3bab28172fabe532e7540b87fdd927b3d1231b90b41b804be0
spec_frozen_sha256: d467987b42f6aba52a1110fb1e3abbd0b253aa399efd2a3a7d5e1d56dd3f5df4
---

# PO-Briefing: fix-3672-versandzeit-ci

- **Spec:** docs/specs/modules/fix_3672_versandzeit_ci_positivliste.md
- **Issue:** #3672
- **Erstellt:** 2026-12-02

## Was gebaut wird

Der Versandzeit-Test läuft künftig bei jedem Pull Request automatisch mit, ohne feste Wartepause.

## Definition of Done

Der Pull Request besteht alle sechs Prüfungen, die vier Versandzeit-Fälle laufen darin mit, und Issue #3672 ist nach dem Deploy geschlossen.

## Wie geprüft wird

Ein Test belegt Listeneintrag und Pausenfreiheit, ein dreifacher Lokallauf die Stabilität; die Zielzahl im Gesamtlauf bestätigt erst die CI.

## Kritische Anmerkungen

- Ein instabiler Fall würde die Prüfung für alle künftigen Pull Requests rot färben; Stabilität nur lokal dreimal belegt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
