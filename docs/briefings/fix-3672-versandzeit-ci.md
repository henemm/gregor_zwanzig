---
spec_file: docs/specs/modules/fix_3672_versandzeit_ci_positivliste.md
spec_sha256: 8fc824d9f7cab1da30f71898f7b5f7d80a60846931a40439ad08d62fb361e0be
spec_frozen_sha256: db96b6fbd67fb0c2827b20899ae74e31aeb02da5b144e72ec8189d28271298be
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
