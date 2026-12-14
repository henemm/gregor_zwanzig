---
spec_file: docs/specs/modules/macos_offline_volllauf.md
spec_sha256: e1ea7210c306c82fb5588ce407b1ad02169bb9892c72a65a2ec3be4469e576c9
spec_frozen_sha256: 1dfff88fed6508258eb5f91ab097661dfb3de59303b41c5fb7caa6f0ad65b6e9
---

# PO-Briefing: fix-3856-macos-volllauf

- **Spec:** docs/specs/modules/macos_offline_volllauf.md
- **Issue:** #3856
- **Erstellt:** 2026-12-13

## Was gebaut wird

Der komplette lokale Testlauf auf dem iMac wird grün, damit dort keine Freigabe per override mehr nötig ist.

## Definition of Done

Ein Testlauf auf dem iMac endet ohne Fehlschläge und besteht die Prüfphase ohne override; die Linux-Prüfungen bleiben grün mit gleicher Zahl übersprungener Tests.

## Wie geprüft wird

Die Tests laufen auf Linux und auf dem iMac; nicht nachgewiesen wird, ob künftig neue, bisher verdeckte macOS-Fehler auftauchen.

## Kritische Anmerkungen

- Auf dem Mac werden drei Gruppen übersprungen statt geprüft; der echte Pfad bleibt nur in der Linux-Prüfung abgesichert.
- Der iMac-Nachweis ist nur in einer eigenen iMac-Sitzung möglich, nicht vorab auf dem Server.
- Eine Zeile im Auslieferungsskript wird mitgeändert, über die Tests hinaus; Wirkung auf Linux laut Spec identisch.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
