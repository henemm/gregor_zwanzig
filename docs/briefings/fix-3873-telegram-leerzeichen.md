---
spec_file: docs/specs/modules/fix_3873_telegram_ausblick_leerzeichen.md
spec_sha256: 4844e01def4867bb1b74e59c7bf35f4a8d42f4718dc1ab795c1c94d10b874c39
spec_frozen_sha256: 5c2d66fc215f99823a2de5d6a54e6bc61bffe77b13d1afa51d86c59eaf7d2de8
---

# PO-Briefing: fix-3873-telegram-leerzeichen

- **Spec:** docs/specs/modules/fix_3873_telegram_ausblick_leerzeichen.md
- **Issue:** #3873
- **Erstellt:** 2026-12-16

## Was gebaut wird

Im festen 3-Tages-Ausblick der Trip-Telegram-Nachricht steht ein Leerzeichen vor der Klammer: „4 Uhr (mittel · 7 Uhr)“.

## Definition of Done

Eine echte Trip-Nachricht in Telegram zeigt auf Staging und Produktion überall „Uhrzeit (Spitzenwert)“, während SMS, Premium-SMS, Kurzform und Mail unverändert bleiben.

## Wie geprüft wird

Tests bauen die echte Trip-Nachricht in Deutsch und Englisch, prüfen die Zeilenlänge und vergleichen die übrigen Kanäle Zeichen für Zeichen; zusätzlich Telegram-Sendung auf Staging.

## Kritische Anmerkungen

- Zusatz: Das Leerzeichen gilt auch für Regen und Wind, nicht nur Gewitter; sonst stünden zwei Schreibweisen in einer Zeile.
- Zeilen können durch das Leerzeichen eine Zelle früher umbrechen; Höchstbreite 56 Zeichen bleibt laut Test gewahrt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
