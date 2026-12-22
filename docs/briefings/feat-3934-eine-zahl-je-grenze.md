---
spec_file: docs/specs/fast/feat-3934-eine-zahl-je-grenze.md
spec_sha256: c753c6eede35fdbd753328bd956f2315a5d1d9fce6e41b1077da687e8c513326
spec_frozen_sha256: dcd6ac30da47996e4bae3c598973e6f4283dfccf021f40077a87192178d81314
---

# PO-Briefing: feat-3934-eine-zahl-je-grenze

- **Spec:** docs/specs/fast/feat-3934-eine-zahl-je-grenze.md
- **Issue:** #3934
- **Erstellt:** 2026-12-22

## Was gebaut wird

Vorbereitung: Alle Kanäle sollen für Nullgrad- und Schneefallgrenze dieselbe Zahl nennen; heute ändert sich nichts.

## Sichtbare Änderung

- **Heute:** Sichtbar ändert sich jetzt nichts. Hinter dem ausgeschalteten Schalter nennen Kanäle teils verschiedene Zahlen, etwa 1200 m und 2280 m in derselben Telegram-Nachricht.
- **Danach:** Nach dem späteren Einschalten gilt: Ist ein Stundenwert kritisch (mindestens gelb), zählt der kritischste, sonst der niedrigste. Beispiel Skitour auf 2400 m: 3300 m Nullgradgrenze, auch in der SMS.
- **Was wegfällt oder schlechter wird:** Die Skitouren-SMS nennt an Warntagen nicht mehr den Tiefstwert. Die Schneefallgrenze in SMS und Telegram kann aus einer Stunde vor der Gehzeit stammen.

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
