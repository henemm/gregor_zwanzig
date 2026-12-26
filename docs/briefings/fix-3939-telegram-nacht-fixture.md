---
spec_file: docs/specs/bugfix/telegram_live_fixture_ortstag.md
spec_sha256: fedc30de8fa7f9598121fe8ba8244e1504078359dd4c2a4885576bb9e24518e3
spec_frozen_sha256: 721dea1bbfe2221ac92ae360bcbacc4d14fd7515bf1fd369d9379c424e0a8736
---

# PO-Briefing: fix-3939-telegram-nacht-fixture

- **Spec:** docs/specs/bugfix/telegram_live_fixture_ortstag.md
- **Issue:** #3939
- **Erstellt:** 2026-12-26

## Was gebaut wird

Der nächtliche Telegram-Testlauf nimmt den Kalendertag am Reiseziel statt den Tag des Testrechners und wird zwischen 00:00 und 03:30 UTC nicht mehr fälschlich rot.

## Definition of Done

Ein Telegram-Testlauf im Nachtfenster zwischen 00:00 und 03:30 UTC liefert für alle sieben Befehle Inhalte, auch „morgen“, ohne „noch keine Wetterdaten“.

## Wie geprüft wird

Ein Test mit gestellter Uhr 01:30 UTC beweist den Fix vorab; der echte Nachtlauf auf Staging folgt erst nach Auslieferung.

## Kritische Anmerkungen

- Der Nachweis im Nachtfenster ist erst nach dem Deploy möglich; das Ticket bleibt bis dahin offen.
- Zusatz zur Anfrage: Eine weitere Prüfung mit 12:00 UTC sichert gegen Rückschritte; harmlos, nur Testcode.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
