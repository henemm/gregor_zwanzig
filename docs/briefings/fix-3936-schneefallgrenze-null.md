---
spec_file: docs/specs/fast/fix-3936-schneefallgrenze-null.md
spec_sha256: 5c85060ae233c8e3028a305bef746a537579ab57e2ec10676cffbd2e738349b8
spec_frozen_sha256: da21c088ba6eb7e56b96f6e039bcf819b7ebb39d847bfa85e8e9cf300804c2f0
---

# PO-Briefing: fix-3936-schneefallgrenze-null

- **Spec:** docs/specs/fast/fix-3936-schneefallgrenze-null.md
- **Issue:** #3936
- **Erstellt:** 2026-12-23

## Was gebaut wird

Eine fehlende Schneefallgrenze erscheint nicht mehr als null Meter und verdeckt im Ausblick keine kritische Stunde.

## Definition of Done

Im Beispiel zeigt der Ausblick 1500 m orange, ganz ohne Werte „–“, beide Testmails bestehen die Prüfung und die Korrektur ist live.

## Wie geprüft wird

Automatische Tests mit gestellten Wetterdaten belegen die Kriterien; auf dem Testserver ist keine echte Schneefallgrenze zu sehen.

## Kritische Anmerkungen

- Taucht eine Schneefallgrenze neu auf, kommt kein Änderungsalarm; getestet wird nur ihr Verschwinden.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
