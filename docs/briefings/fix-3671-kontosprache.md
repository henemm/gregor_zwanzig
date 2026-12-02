---
spec_file: docs/specs/modules/fix_3671_kontosprache.md
spec_sha256: 13741e4e74c01185206b2531a143094e700ae3dc3e74a3d580c1834a29c6c959
spec_frozen_sha256: 128820dc46f669d8de486176bade7809c9e1ecfb0c53609804f25c808846f052
---

# PO-Briefing: fix-3671-kontosprache

- **Spec:** docs/specs/modules/fix_3671_kontosprache.md
- **Issue:** #3671
- **Erstellt:** 2026-12-02

## Was gebaut wird

Vor jedem Staging-Testlauf wird die Sprache des Testkontos automatisch auf die Laufsprache gestellt, damit Prüfungen nicht fälschlich rot werden.

## Definition of Done

Die bisher roten Staging-Prüfungen zu Laden und Zeilen laufen grün, auch wenn das Testkonto vorher auf Englisch stand.

## Wie geprüft wird

Automatiktests belegen die Spracheinstellung und deren Fehlermeldungen; der Staging-Nachweis und die Aufräum-Korrektur werden nur einmalig nach dem Merge bestätigt.

## Kritische Anmerkungen

- Die Korrektur des Folgefehlers „Route is already handled" hat nur einen einmaligen Staging-Nachweis, keinen dauerhaften Test.
- Deutsche Prüfungen bleiben im englischen Lauf rot; zweisprachiger Umbau bewusst ausgeschlossen (eine der beiden Ticket-Optionen).
- Parallele Läufe auf demselben Konto können die Sprache weiterhin gegenseitig umschalten.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
