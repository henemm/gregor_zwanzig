---
spec_file: docs/specs/modules/fix_2868_ampel_testluecken.md
spec_sha256: 8343d93461277e7c2ba77f2cd869bcce8020d9f9b853923bf7b553258894f11a
spec_frozen_sha256: 84b659e28ff5bf5232786c52fbd9fd7410c06a7dddf3ae3bcd522eca830a1633
---

# PO-Briefing: fix-2868-ampel-testluecken

- **Spec:** docs/specs/modules/fix_2868_ampel_testluecken.md
- **Issue:** #2868
- **Erstellt:** 2026-11-30

## Was gebaut wird

Drei Testlücken der Alarm-Ampel werden geschlossen, und Mail und Telegram schreiben „Niederschlag" statt „Niedersch".

## Definition of Done

Fünf Kriterien sind durch grüne automatische Tests belegt, Prüfungen mit absichtlich verfälschter Schwelle schlagen an, und der Prod-Deploy läuft durch.

## Wie geprüft wird

Tests prüfen Schwelle 6 °C, Dringlichkeit „gering", Stufen-Richtung und Label je Kanal; gesehen wird das Ergebnis nur über Testausgaben.

## Kritische Anmerkungen

- SMS-Kopfzeile und Betreff behalten „Niedersch" (Zeichenbudget); das Ticket nannte das Label allgemein. Im Rahmen der delegierten Formatfragen.
- Gewitter-Richtung wird sofort korrigiert statt „bei S7"; ohne sichtbare Wirkung. Neue Testdatei statt Ergänzung der genannten.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
