---
spec_file: docs/specs/modules/feat_2799_s7b2e_ausblick.md
spec_sha256: 05dacf8064235549a88b4361c822390b9e93acf18a292f1ceafd8ef435156b88
spec_frozen_sha256: e1709ca3a420523eebba70b0770094eabab99c646159a7c2b6b229bfbf77d5b3
---

# PO-Briefing: feat-2799-s7b2e-ausblick

- **Spec:** docs/specs/modules/feat_2799_s7b2e_ausblick.md
- **Issue:** #2799
- **Erstellt:** 2026-12-04

## Was gebaut wird

Im Mehrtages-Ausblick werden Nullgrad- und Schneefallgrenze je Etappe relativ zu deren höchster Stelle angezeigt und gefärbt.

## Definition of Done

Zwei Etappen mit gleichem Messwert zeigen unterschiedliche Texte und Farben; solange nicht aktiviert, bleibt jede Mail unverändert.

## Wie geprüft wird

Tests erzeugen echte Ausblicke in allen vier Kanälen, Deutsch und Englisch, und vergleichen unaktiviert Byte für Byte; im Live-Betrieb sichtbar erst nach Aktivierung.

## Kritische Anmerkungen

- Für Nutzer unsichtbar bis zum Folgeteil (Aktivierung); Dokumentations-Nachtrag ebenfalls erst dort.
- Lange Zellen wie „+250 m über höchster Stelle (2650 m)“ können in der schmalen Tabelle umbrechen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
