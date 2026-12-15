---
spec_file: docs/specs/modules/telegram_orte_nachpruefung_3869.md
spec_sha256: 05e8c5061accecb07eebe679bf2ff1ddeab8bb7bf83750ba2e2ae8998f5fd9ba
spec_frozen_sha256: abd7e6c65b1a0c33f4cbe3126f879433dedb7b23d79f2111950a2dacd9d8cbe8
---

# PO-Briefing: orte-telegram-nachpruefung-3869

- **Spec:** docs/specs/modules/telegram_orte_nachpruefung_3869.md
- **Issue:** #3869
- **Erstellt:** 2026-12-15

## Was gebaut wird

Orte-Nachrichten in Telegram zeigen alle gewählten Werte, sichtbaren Ausblick, Ampelpunkte, Legende und gebündelte Hinweise ohne fehlende Spalten.

## Definition of Done

Auf Staging zugestellte Nachrichten der sechs Prüfkonfigurationen zeigen in iPhone-Breite alle neun Befunde als behoben, belegt mit Bildern im Issue.

## Wie geprüft wird

Automatische Tests prüfen alle Kriterien an echten Nachrichten; der Handy-Eindruck wird nur nachgebildet gerendert, nicht auf einem echten iPhone.

## Kritische Anmerkungen

- Zusatz ohne Ticket: überlange Nachrichten werden als Fortsetzung geteilt; laut Nachprüfung kam das bisher nirgends vor.
- Trip-Ausblick in Telegram ändert sich mit; die Leerzeichen-Korrektur im Gewittervermerk steht nicht in der Spec.
- Spec nennt 200–250 Zeilen Code, real 434 (vom PO bis 450 erlaubt), Spec nicht nachgezogen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
