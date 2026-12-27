---
spec_file: docs/specs/fast/kurzfassung-wortfunktionen-4080.md
spec_sha256: 4b0192430a482fced51ab59dcc4413daf1e5d97c72bb439661655f0080563c19
spec_frozen_sha256: 6e0e5c5d2e9b8acc5554efe02aad3a051fffdcb4beca7b3f5c1963fa1ca1bae6
---

# PO-Briefing: fix-4080-compact-summary-metric-format

- **Spec:** docs/specs/fast/kurzfassung-wortfunktionen-4080.md
- **Issue:** #4080
- **Erstellt:** 2026-12-27

## Was gebaut wird

Die Wettersätze der Kurzfassung (Wolken, Regen, Wind, Gewitter) werden intern verlegt; Mail, SMS und Telegram lesen sich unverändert.

## Definition of Done

Die Prüfung der Ausnahmeliste ist grün mit dem gesenkten Höchststand, und Mail sowie Telegram zeigen auf Staging dieselben Sätze wie vorher.

## Wie geprüft wird

Ein Vergleichstest prüft Deutsch und Englisch zeichengleich gegen die alten Sätze; ob Texte gut klingen, prüft er nicht.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
