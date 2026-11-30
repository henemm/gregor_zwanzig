---
spec_file: docs/specs/modules/feat_3574_kanal_pruefung_s4_telegram_orte.md
spec_sha256: 9dc33d1cf3df85fbcd621799659d908e9167ef0655edceadc1bcbf915e8060d1
spec_frozen_sha256: 5f9d8295923d6a047e17c01132a40bb98e38caf28692f6166396ede4070a2563
---

# PO-Briefing: feat-3574-telegram-orte

- **Spec:** docs/specs/modules/feat_3574_kanal_pruefung_s4_telegram_orte.md
- **Issue:** #3574
- **Erstellt:** 2026-11-30

## Was gebaut wird

Eine automatische Prüfung des echt versendeten Telegram-Orts-Vergleichs: Plätze, Reihenfolge, Ausblick und Sprache stimmen mit den Einstellungen überein.

## Definition of Done

Alle zwölf Kriterien sind durch grüne Tests belegt, und der Live-Lauf gegen Staging besteht in Deutsch und Englisch.

## Wie geprüft wird

Tests verfälschen gültige Nachrichten gezielt und müssen jeden Fehler melden; echte Wetterwerte und Ausblick-Zeilen werden nicht geprüft.

## Kritische Anmerkungen

- Live-Lauf gegen Staging steht noch aus; bis dahin ist nur die Kern-Schicht nachgewiesen.
- Zusätzlich zur Anfrage wird der Kurzstil (160 Zeichen) auf Aufbau geprüft, live aber nicht ausgelöst.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
