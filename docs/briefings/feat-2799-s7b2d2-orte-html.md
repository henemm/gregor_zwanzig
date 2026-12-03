---
spec_file: docs/specs/modules/feat_2799_s7b2d2_orte_html.md
spec_sha256: aa71e85a260e9ee29c676cc7d6f90ee6042fc4550b650ef4c3a52ab0f467d2d7
spec_frozen_sha256: 8ed0b4dc222a9e03becdf29b52794aa93a7928fac9c95d00dd1b5c67bb883590
---

# PO-Briefing: feat-2799-s7b2d2-orte-html

- **Spec:** docs/specs/modules/feat_2799_s7b2d2_orte_html.md
- **Issue:** #2799
- **Erstellt:** 2026-12-03

## Was gebaut wird

Die Orts-Vergleich-Mail zeigt Nullgrad- und Schneefallgrenze je Ort relativ zur Ortshöhe, farbig bewertet.

## Definition of Done

Bei aktivierten Metriken zeigt die Übersicht etwa „+250 m über Ortshöhe (2050 m)“ getönt; ohne Aktivierung bleibt die Mail unverändert.

## Wie geprüft wird

Tests rendern echte Mails in Deutsch und Englisch und prüfen Text, Farbe und Orte ohne Höhe; Nutzer sehen es erst nach späterer Aktivierung.

## Kritische Anmerkungen

- Für Nutzer unsichtbar bis zur späteren Aktivierung; die echte Zustellung wird bis dahin nur im Altzustand geprüft.
- Aktiv zeigt die Übersicht den schärfsten Stundenwert statt des Tageswerts, wie schon bei den anderen Kanälen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
