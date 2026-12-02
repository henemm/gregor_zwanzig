---
spec_file: docs/specs/fast/fix-3335-versandzeit-e2e.md
spec_sha256: 6487ccb10c5dc2e1e1f61f7ea39f912ebf9f33f4904ae751ba1d0ab06bb686c8
spec_frozen_sha256: ad40fb6d594eb43eca5f8a4eb72869d4c45236ed02978c45fe031574e4aa8128
---

# PO-Briefing: fix-3335-versandzeit-e2e

- **Spec:** docs/specs/fast/fix-3335-versandzeit-e2e.md
- **Issue:** #3335
- **Erstellt:** 2026-12-01

## Was gebaut wird

Zwei veraltete automatische Prüfungen für die Briefing-Uhrzeit prüfen wieder das heutige Zeitfeld im Reiter Zustellung.

## Definition of Done

Die umgestellten Prüfungen laufen gegen Staging grün, und eine absichtlich falsch gesetzte Erwartung macht sie nachweislich rot.

## Wie geprüft wird

Die Tests tippen Uhrzeiten ein, laden neu und vergleichen; sie prüfen nur die Oberfläche, keinen Versand einer echten Nachricht.

## Kritische Anmerkungen

- Zusatz: neuer Fall für eine Minute außerhalb des Viertelstunden-Rasters (05:50), im Ticket nicht verlangt, aber unkritisch.
- Die alte Zusicherung "24 volle Stunden zur Auswahl" entfällt bewusst; sie ist durch die freigegebene Zustellungs-Spec abgelöst.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
