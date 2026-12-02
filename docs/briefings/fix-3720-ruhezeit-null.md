---
spec_file: docs/specs/modules/fix_3720_ruhezeit_mindestwert.md
spec_sha256: a80286af98594c91cb6b8187b04c72cb61de49b48a9b8554c0744adfb00f1934
spec_frozen_sha256: 8b3ffabba2a46471161cb96354899caf3d5eb6f67eca35b7fa11d6185775dd61
---

# PO-Briefing: fix-3720-ruhezeit-null

- **Spec:** docs/specs/modules/fix_3720_ruhezeit_mindestwert.md
- **Issue:** #3720
- **Erstellt:** 2026-12-02

## Was gebaut wird

Die Radar-Mail nennt immer die wirklich geltende Ruhezeit, und neue Ruhezeiten unter 15 Minuten lassen sich nicht mehr einstellen.

## Definition of Done

Auf Staging und Produktion nennt eine echte Radar-Mail für Trip und Ortsvergleich die richtige Dauer, und eine Ruhezeit von 14 wird abgelehnt.

## Wie geprüft wird

Automatische Tests prüfen Mailtext, Eingabegrenze und Drosselung; eine echt zugestellte Staging-Mail wird vom Prüfer abgeglichen. Bestandsdaten werden nicht migriert.

## Kritische Anmerkungen

- Bestehende Ruhezeiten unter 15 (bei dir 10 und 12) bleiben gültig, wie entschieden; bei Ruhezeit 0 entfällt der Mailsatz ganz.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
