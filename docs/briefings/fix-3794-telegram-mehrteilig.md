---
spec_file: docs/specs/modules/fix_3794_telegram_radar_mehrteilig.md
spec_sha256: 8ec01b74e25b0ca25038242cab76838c2156dd8c62e1ac88b373cc08dcb14f71
spec_frozen_sha256: bd3a89b297f03a95f1906c287c19ecd42d5ad04af3350f49195b88f5c43ecde1
---

# PO-Briefing: fix-3794-telegram-mehrteilig

- **Spec:** docs/specs/modules/fix_3794_telegram_radar_mehrteilig.md
- **Issue:** #3794
- **Erstellt:** 2026-12-04

## Was gebaut wird

Radar-Alarme mit vielen Orten kommen in Telegram vollständig, auf nummerierte Nachrichten verteilt, statt still gekürzt zu werden.

## Definition of Done

Bei 60 und 200 Orten erhält der Empfänger jeden Ort genau einmal in nummerierten Telegram-Nachrichten; kleine Alarme sehen unverändert aus.

## Wie geprüft wird

Automatische Tests prüfen Länge, Vollständigkeit, Reihenfolge, Teilausfall und Vorschau; eine echte Zustellung aufs Handy wird nicht geprüft.

## Kritische Anmerkungen

- Ursprungsanfrage nur über das Kontext-Dokument gelesen, nicht im Original-Ticket.
- Andere lange Telegram-Nachrichten (Ortsvergleich-Briefing, amtliche Warnungen) werden weiter still gekürzt, bewusst ausgeklammert.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
