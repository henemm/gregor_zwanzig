---
spec_file: docs/specs/modules/feat_3657_orte_hilfe_willkommen.md
spec_sha256: 9e7256a1a8dec9ea5388a07e494e4b1a2362ad15ab48628686665ad23b7e81ed
spec_frozen_sha256: 3870ac9e236e1ea2d03919f69dc44ee64876f3f3351a636a429dfe34d82eba02
---

# PO-Briefing: feat-3657-orte-hilfe-willkommen

- **Spec:** docs/specs/modules/feat_3657_orte_hilfe_willkommen.md
- **Issue:** #3657
- **Erstellt:** 2026-12-03

## Was gebaut wird

Hilfeseite und Willkommen-Text der Startseite sagen „Orte-Abo“ statt „Ortsvergleich“, auf Deutsch und Englisch.

## Definition of Done

Hilfe und Willkommen-Karte zeigen in beiden Sprachen den neuen Namen, die Testläufe sind grün, und die Änderung ist auf Produktion ausgeliefert.

## Wie geprüft wird

Tests rendern Hilfeseite und Willkommen-Karte real in beiden Sprachen und prüfen den genauen Wortlaut; andere Resttexte mit altem Namen prüfen sie nicht.

## Kritische Anmerkungen

- Das Ticket nennt „Orte“, die Spec schreibt „Orte-Abo“; das Glossar stützt das, eine ausdrückliche PO-Entscheidung dazu fehlt.
- Weitere Texte mit „Ortsvergleich“ bleiben bewusst bestehen und gehören zu Ticket #3734.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
