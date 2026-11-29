---
spec_file: docs/specs/modules/feat_3260_s1e2_orte_modus_matrix.md
spec_sha256: 78284bf99dc8edf1f8d37d78f1f3339bc959964eb307ee1d8738f7d4fda7ddec
spec_frozen_sha256: 749186409924e579a40608d3ecd9d88641aea89200f1e5763ba4ad8c0d295191
---

# PO-Briefing: feat-3260-s1e2-orte-modus-matrix

- **Spec:** docs/specs/modules/feat_3260_s1e2_orte_modus_matrix.md
- **Issue:** #3260
- **Erstellt:** 2026-11-29

## Was gebaut wird

Die Prüfung der Darstellungsmodi „Roh" und „Einfach" läuft künftig auch für die Orts-Vergleichs-Mail, nicht nur für die Trip-Mail.

## Definition of Done

Alle Prüfungen laufen grün, und eine absichtlich verfälschte Orts-Mail (Wort statt Ampelpunkt, Punkt im Roh-Modus) macht sie nachweislich rot.

## Wie geprüft wird

Echte Orts-Mails in Deutsch und Englisch werden auf Ampelpunkt, Zahl und Wortstufe geprüft; nicht abgedeckt sind alle übrigen Metriken, die ein anderer Test prüft.

## Kritische Anmerkungen

- Reine Änderungen am Orts-Mail-Code verlangen weiterhin keinen Matrix-Nachweis; Schließen braucht eine Hook-Änderung und wird als Folge-Issue geführt.
- Roter Nachweis und Matrix-Sperre bei Fehlern werden nur im Gegenprobenlauf des Prüfers beobachtet, nicht als eigener Dauertest.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
