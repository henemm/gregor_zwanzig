---
spec_file: docs/specs/modules/telegram_orte_nachpruefung_3869.md
spec_sha256: 67f5d7d5f2af763a0dee111e6f12514b03cb39ffdf6872080d69165ea58f403b
spec_frozen_sha256: c400e1ad58356907eaf09763327493c790beadb2117d14b8870b6104e529cde5
---

# PO-Briefing: orte-telegram-nachpruefung-3869

- **Spec:** docs/specs/modules/telegram_orte_nachpruefung_3869.md
- **Issue:** #3869
- **Erstellt:** 2026-12-15

## Was gebaut wird

Orte-Nachrichten in Telegram zeigen alle gewählten Werte, sichtbaren Ausblick, Ampelpunkte, Legende und gebündelte Hinweise statt versteckter oder fehlender Spalten.

## Definition of Done

Auf Staging zugestellte Nachrichten der sechs Prüfkonfigurationen zeigen in iPhone-Breite jeden der neun Befunde als behoben, belegt mit Bildern im Issue.

## Wie geprüft wird

Automatische Tests decken alle Kriterien der Nachricht ab; der Handy-Eindruck ist nur nachgebildet und per Bild nachgewiesen, nicht auf echtem iPhone.

## Kritische Anmerkungen

- Zusatz: überlange Nachrichten werden in eine Fortsetzungsnachricht geteilt; im Ticket nicht verlangt, kein Befund dazu.
- Der Trip-Ausblick in Telegram mit Auswahl ändert sich mit (Ampelpunkte, Einheiten, gebündelte Hinweise).
- Mail, SMS und Kurzform bleiben unverändert; „stark“ und „sehr stark“ teilen einen Punkt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
