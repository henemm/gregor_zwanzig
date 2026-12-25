---
spec_file: docs/specs/fast/fix-3907-orte-mail-ein-ort.md
spec_sha256: cd1af859a750730db422491a466d5d95a712c3daa05dbb023576dbdd9e788600
spec_frozen_sha256: 2638092fb7fd7b2d3db8038ff7b1085b710c58064ab8efb4e9eb59389638c14c
---

# PO-Briefing: fix-3907-orte-mail-ein-ort

- **Spec:** docs/specs/fast/fix-3907-orte-mail-ein-ort.md
- **Issue:** #3907
- **Erstellt:** 2026-12-25

## Was gebaut wird

Die Übersicht der Orte-Mail zeigt am Handy bei einem Ort die Werte ohne Schieben, bei mehreren Orten mindestens den ersten Ort.

## Definition of Done

Zugestellte Staging-Mails mit einem und mit drei Orten sind als Handybild in 393 pt im Issue belegt, mit sichtbaren Werten.

## Wie geprüft wird

Tests prüfen Breite und Hinweis für 1 bis 4 Orte sowie die Sichtbarkeit im Handy-Rendering; der Staging-Nachweis folgt nach dem Deploy.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
