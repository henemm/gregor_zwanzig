---
spec_file: docs/specs/fast/feat-3934-eine-zahl-je-grenze.md
spec_sha256: 77ba60c837db4d4b05e1d72df150cd9a221f0159b327eea255fa16e492f3bd3c
spec_frozen_sha256: 57a8a6fe90798b1bc927bf142d66d312920ce3bcd14932f1608475e7b462aae8
---

# PO-Briefing: feat-3934-eine-zahl-je-grenze

- **Spec:** docs/specs/fast/feat-3934-eine-zahl-je-grenze.md
- **Issue:** #3934
- **Erstellt:** 2026-12-22

## Was gebaut wird

Vorbereitung: Alle Kanäle sollen für Nullgrad- und Schneefallgrenze dieselbe Zahl nennen; heute ändert sich nichts.

## Sichtbare Änderung

- **Heute:** Sichtbar ändert sich jetzt nichts. Hinter dem ausgeschalteten Schalter nennen Kanäle teils verschiedene Zahlen, etwa 1200 m und 2280 m in derselben Telegram-Nachricht.
- **Danach:** Nach dem späteren Einschalten gilt überall eine Zahl. Ist ein Stundenwert kritisch (mindestens gelb), zählt der kritischste, sonst der niedrigste. Beispiel Skitour auf 2400 m: überall 3300 m Nullgradgrenze, auch in der SMS.
- **Was wegfällt oder schlechter wird:** Die Skitouren-SMS nennt an Warntagen nicht mehr den Tiefstwert. Bei der Schneefallgrenze zeigen SMS und Telegram-Fußzeile nicht mehr den Wert der Gehzeit; die Zahl kann von einer Stunde davor stammen.

## Definition of Done

Heutige Nachrichten bleiben unverändert; testweise eingeschaltet, nennen Telegram, SMS und Orte-Mail je Grenze dieselbe Zahl.

## Wie geprüft wird

Automatische Tests vergleichen die Zahlen je Kanal; auf dem Testsystem wird nur der ausgeschaltete Zustand geprüft.

## Kritische Anmerkungen

- Ohne Stundenwerte zeigt die SMS keine Nullgradgrenze, die Telegram-Fußzeile aber möglicherweise schon.
- Mail-Kurzanzeige und „Auf einen Blick“ zeigen weiter Spannen; die gemeinsame Zahl ist nur ein Ende.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
