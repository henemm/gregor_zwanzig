---
spec_file: docs/specs/modules/fix_3367_leere_anzeige_erstes_speichern.md
spec_sha256: 4be73827a1a1b4556b212b0e237189a19d2160c3c9f3e97833e756d3bdd330ca
spec_frozen_sha256: e7f85686b6fe3e52c9f6c5eb3c55d2203e3764ba4f7533ca6627851f029f40c7
---

# PO-Briefing: fix-3367-leere-anzeige

- **Spec:** docs/specs/modules/fix_3367_leere_anzeige_erstes_speichern.md
- **Issue:** #3367
- **Erstellt:** 2026-11-30

## Was gebaut wird

Das erste Speichern der Tabelle „Was steht wo“ ändert bei einem Trip ohne eigene Anzeige-Einstellung nicht mehr die Briefing-Größen.

## Definition of Done

Ein Trip mit leerer Anzeige-Einstellung zeigt vor und nach dem ersten Speichern dieselben Größen; andere Trips und Orts-Vergleiche bleiben unverändert.

## Wie geprüft wird

Automatische Tests belegen Speichern, Auslesen und die Trennung zweier Nutzer; ob solche Trips im Bestand vorkommen, ist nicht gemessen.

## Kritische Anmerkungen

- Wie viele Bestands-Trips den leeren Zustand tragen, ist laut Issue nicht gemessen; der Fix schadet anderen Trips nicht.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
