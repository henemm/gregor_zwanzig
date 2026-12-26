---
spec_file: docs/specs/fast/fix-3917-stundenabfrage-abend.md
spec_sha256: 356b14f6717f0dcbbea5857a596a64856ddfd7d0c3e9bad5cb930762b6ad2baf
spec_frozen_sha256: 861aebad244d9a7152ef01c0e8b7697a7a07997d7c460502a639e3c7b0043c4a
---

# PO-Briefing: fix-3917-stundenabfrage-abend

- **Spec:** docs/specs/fast/fix-3917-stundenabfrage-abend.md
- **Issue:** #3917
- **Erstellt:** 2026-12-25

## Was gebaut wird

Die Stundenabfrage per Befehl zeigt auch Abendstunden nach Modellende, und fehlende Gewitterwerte erscheinen als „?“ statt als Entwarnung.

## Definition of Done

Die Stundenabfrage „morgen“ zeigt ein Gewitter um 22 Uhr, unbekannte Gewitterwerte als „?“, gemessenes „kein Gewitter“ weiter als „—“.

## Wie geprüft wird

Automatische Tests belegen alle drei Kriterien; das echte Wettermodell-Ende wird nur durch die Abfrage auf Staging nachgewiesen.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
