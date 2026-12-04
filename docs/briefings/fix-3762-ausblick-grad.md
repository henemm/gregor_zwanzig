---
spec_file: docs/specs/modules/fix_3762_ausblick_einheit_ohne_leerzeichen.md
spec_sha256: 8f510a945b3f7ee5101b9a12a1daef0f40a6405b137a97ad34ef09375bd144c8
spec_frozen_sha256: 8de372b47bac1d2a4d65708b4790ff342d22a6f9a0b528530aa2dde76877fcc3
---

# PO-Briefing: fix-3762-ausblick-grad

- **Spec:** docs/specs/modules/fix_3762_ausblick_einheit_ohne_leerzeichen.md
- **Issue:** #3762
- **Erstellt:** 2026-12-04

## Was gebaut wird

Im 3-Tages-Ausblick steht Grad und Prozent direkt an der Zahl (250°, 60%), nie mit Leerzeichen oder „-0“.

## Definition of Done

Alle sieben Kriterien sind per Test belegt, echt zugestellte Staging-Mails und Telegram-Nachrichten zeigen die neue Schreibweise, Produktion ist ausgeliefert.

## Wie geprüft wird

Tests rendern echte Mails und Telegram-Nachrichten in Deutsch und Englisch; sie belegen nicht die Optik der HTML-Trip-Mail.

## Kritische Anmerkungen

- Die HTML-Trip-Mail steht im Umfang, aber kein Kriterium nennt sie ausdrücklich; Nur-Text und Kompakt sind geprüft.
- Zusätzlich zum Ticket wird auch die Orte-Mail angepasst (Kanal-Parität, kleine Mehrarbeit).

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
