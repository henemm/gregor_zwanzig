---
spec_file: docs/specs/modules/feat_3260_s1d2_validator_ampelfarbe.md
spec_sha256: 3d2fd0a4791fcabb641bd75d768d85d1325ac267c278feed7997e1431ea81dea
spec_frozen_sha256: 5524daf21b58f8acfca1d5df5fb25c33e2c17c5e96bdef62e4f4766c3d779bc0
---

# PO-Briefing: feat-3260-s1d2-validator-ampelfarbe

- **Spec:** docs/specs/modules/feat_3260_s1d2_validator_ampelfarbe.md
- **Issue:** #3260
- **Erstellt:** 2026-11-28

## Was gebaut wird

Der Mail-Prüfer meldet bei Orts-Vergleichs-Mails einen Fehler, wenn ein Ampelpunkt eine falsche Farbe zeigt.

## Definition of Done

Eine Staging-Mail mit absichtlich falscher Punktfarbe fällt durch, eine korrekte besteht, jeweils in Deutsch und Englisch.

## Wie geprüft wird

Tests verfälschen Punktfarben in echt erzeugten Mails und erwarten einen Fehler; Ausblick und Trip-Nachttabelle bleiben ungeprüft.

## Kritische Anmerkungen

- Ausblick und Nachttabelle, im Ticket genannt, fehlen bewusst (Folgescheibe); Farbfehler dort bleiben vorerst unentdeckt.
- Einfach-Mails ohne Vergleichswerte gelten künftig als Befund; bisher grüne Staging-Läufe können rot werden.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
