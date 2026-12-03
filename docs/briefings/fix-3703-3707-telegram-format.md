---
spec_file: docs/specs/modules/fix_3703_3707_telegram_format.md
spec_sha256: ac8e9275eac90ea4078809afc1082f75f081f9c7dc7799e896c8263951114688
spec_frozen_sha256: caf58a3a9c287b77d804811d7859b58393e8e51ddf48805934ef5296d4cae4a4
---

# PO-Briefing: fix-3703-3707-telegram-format

- **Spec:** docs/specs/modules/fix_3703_3707_telegram_format.md
- **Issue:** #3703, #3707
- **Erstellt:** 2026-12-03

## Was gebaut wird

Englische Telegram-Nachrichten zeigen Hinweise auf Englisch; Temperaturen zeigen 0°C statt -0°C, Windrichtung 131° ohne Leerzeichen.

## Definition of Done

Ein englisches Konto sieht beide Hinweise auf Englisch, und weder Telegram noch E-Mail zeigen „-0“ oder „131 °“, auch auf Produktion.

## Wie geprüft wird

Tests rendern echte Nachrichten für englische und deutsche Konten und prüfen Hinweistexte und Zahlenform; die Prüfung mit echter Staging-Mail folgt im Live-Lauf.

## Kritische Anmerkungen

- Zahlenänderung gilt auch für E-Mail und Befehlsantworten, nicht nur Telegram; begründet mit Kanal-Gleichheit, vom Ticket gedeckt („andere Stellen prüfen“).
- Zusätzlich wird der Ausblick-Hinweis auf Englisch korrigiert; im Ticket nicht genannt, gleiche Ursache.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
