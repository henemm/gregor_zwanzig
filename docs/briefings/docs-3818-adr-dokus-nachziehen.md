---
spec_file: docs/specs/modules/feat_3260_s6b_adr_dokus_nachziehen.md
spec_sha256: 08c12acec5857ba5d8bcf83cbff996855c7fd713583106dc81e22624e96ef8c6
spec_frozen_sha256: e82dbb0d3749f7f4fbc6dc33958f01f468884a5e8aec5736725b0331d76dc3ec
---

# PO-Briefing: docs-3818-adr-dokus-nachziehen

- **Spec:** docs/specs/modules/feat_3260_s6b_adr_dokus_nachziehen.md
- **Issue:** #3818
- **Erstellt:** 2026-12-05

## Was gebaut wird

Veraltete Entscheidungs-Status und Nachschlage-Dokumente werden auf den heutigen Stand gebracht; ein Wächter verhindert, dass abgelöste Regeln wieder als gültig dastehen.

## Definition of Done

Fünf Entscheidungsdokumente tragen den richtigen Status, die Nachschlage-Dokumente nennen keine abgelöste Regel mehr als gültig, und alle Doku-Prüfungen laufen grün.

## Wie geprüft wird

Ein Textwächter prüft Status und das Fehlen alter Kernsätze; er findet nur Stichproben, nicht jede denkbare Altformulierung.

## Kritische Anmerkungen

- Wächter prüft je Dokument nur ausgewählte Kernsätze; "keine Doku beschreibt Abgelöstes" ist daher nicht vollständig bewiesen.
- Zusätzlich zum Ticket wird ADR 0125 (Wolken als Zahl) nachgezogen; folgt deiner früheren Entscheidung.
- Produkttext zur "Vorschau" (#3826) und Code-Altlasten der Prüfwerkzeuge (#3825) bleiben bewusst offen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
