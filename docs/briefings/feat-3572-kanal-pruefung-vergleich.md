---
spec_file: docs/specs/modules/feat_3572_kanal_pruefung_vergleich.md
spec_sha256: d6aaf761a11f7e5b6973a8d66110e00c6bc3b2ccaa2f320ad6005bc428043dc5
spec_frozen_sha256: 31bb6807aff3e8b55f545d90eb4b159400b1a1f6ccae07c0c4b39cb4dfa6a813
---

# PO-Briefing: feat-3572-kanal-pruefung-vergleich

- **Spec:** docs/specs/modules/feat_3572_kanal_pruefung_vergleich.md
- **Issue:** #3572
- **Erstellt:** 2026-11-30

## Was gebaut wird

Die automatische Prüfung der SMS und Premium-SMS umfasst künftig auch den Orts-Vergleich, nicht nur den Trip.

## Definition of Done

Der Prüflauf gegen Staging für Trip und Orts-Vergleich endet fehlerfrei, räumt seine Testdaten weg, und jede Regel ist durch Tests belegt.

## Wie geprüft wird

Fest vorgegebene Beispieltexte belegen jede Regel einzeln; amtliche Warnungen sind nur so belegt, der Live-Lauf kann sie selten nachweisen.

## Kritische Anmerkungen

- Zusatz zum Ticket: Orts-SMS zeigt Wolken künftig einfach statt roh, wie die Trip-SMS. Folgt früheren Entscheidungen, ändert aber sichtbare Nachrichten.
- Warn-Regeln erscheinen im Live-Lauf meist als "nicht vorgekommen", nicht als bestanden.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
