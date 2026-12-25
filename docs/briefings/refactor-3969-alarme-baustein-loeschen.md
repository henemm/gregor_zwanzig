---
spec_file: docs/specs/modules/rework_3969_alarme_baustein_loeschen.md
spec_sha256: 0eea4f4c92e447a64b1d0b54a1a3fc73dcce3c9e6b160bc7ca186fd078c9da56
spec_frozen_sha256: f9e7b0e1e03501d70c42dc045665777a0d36135fc3b9057df8f9f19078cc5236
---

# PO-Briefing: refactor-3969-alarme-baustein-loeschen

- **Spec:** docs/specs/modules/rework_3969_alarme_baustein_loeschen.md
- **Issue:** #3969
- **Erstellt:** 2026-12-24

## Was gebaut wird

Der nicht mehr angezeigte alte Alarme-Block wird endgültig entfernt; für Nutzer ändert sich nichts.

## Definition of Done

Anlegen und Bearbeiten von Trips und Orten funktionieren live wie vorher, in beiden Sprachen, und speichern dieselben Einstellungen.

## Wie geprüft wird

Tests prüfen Speichern, Konfliktfälle, Texte und Nutzertrennung; den tatsächlichen Alarmversand prüfen sie nicht eigens.

## Kritische Anmerkungen

- Nur beim Anlegen wird die Speicherung feldgenau mit vorher verglichen, beim Bearbeiten nicht.
- Weitere Teile, die nur der alte Block nutzte, fallen mit weg.
- Ungenutzte Speicherwege bei Orten bleiben wie gewünscht liegen und bleiben als Rest vorgemerkt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
