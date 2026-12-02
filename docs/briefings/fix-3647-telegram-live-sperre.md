---
spec_file: docs/specs/modules/fix_3647_telegram_live_sperre.md
spec_sha256: 105a302ca7d9e6fe7f4619f5654e924cf2473b8064088af2d70ffb6917212d28
spec_frozen_sha256: cf0cf1c9f9c3e6750572101a6e3fdd4236488cd8e0b5154b1ea8976a285b05e4
---

# PO-Briefing: fix-3647-telegram-live-sperre

- **Spec:** docs/specs/modules/fix_3647_telegram_live_sperre.md
- **Issue:** #3647
- **Erstellt:** 2026-12-01

## Was gebaut wird

Ein zweiter, gleichzeitig gestarteter Telegram-Live-Nachweis bricht sofort mit Hinweis ab, statt den laufenden Nachweis zu stören.

## Definition of Done

Zweiter Start meldet „anderer Lauf aktiv“ (Exit 2), der Einzellauf auf Staging bleibt grün (Exit 0), die Anleitung nennt den neuen Fall.

## Wie geprüft wird

Automatische Tests mit echtem zweitem Prozess belegen Abbruch, Sperre während des Laufs und Freigabe danach; direkte Testaufrufe am Werkzeug vorbei bleiben ungeprüft.

## Kritische Anmerkungen

- Ursache „Überlappung“ ist plausibel belegt (ein überlappungsfreier Lauf war grün), aber keine Garantie gegen andere Ausfallgründe.
- Der abgewiesene Lauf wird nicht nachgeholt; wer gleichzeitig startet, muss selbst erneut starten.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
