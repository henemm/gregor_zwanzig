---
spec_file: docs/specs/modules/rework_3741_wertebereiche_speicherung_entfernen.md
spec_sha256: 745fcc96aee4feadcba83a8aeb60f88856a6f87396dc59514f800b9c0920ec9d
spec_frozen_sha256: d4d95438f26ad8824e40bffb8455236f314f1df5abc9a365857db2b405ca139c
---

# PO-Briefing: wertebereiche-speicherung-entfernen

- **Spec:** docs/specs/modules/rework_3741_wertebereiche_speicherung_entfernen.md
- **Issue:** #3741
- **Erstellt:** 2026-12-25

## Was gebaut wird

Ein ungenutzter alter Speicherweg für Wertebereiche im Orte-Vergleich wird samt Tests entfernt; Nutzer merken nichts.

## Definition of Done

Wertebereiche speichern im Orte-Vergleich wie bisher, auch beim Reiterwechsel, und der alte Speicherweg samt Tests ist verschwunden.

## Wie geprüft wird

Ein neuer Löschnachweis und bestehende Tests belegen die Entfernung; Sichtbares prüft nur ein manueller Staging-Durchgang.

## Kritische Anmerkungen

- Umfang größer als üblich (rund 23 Dateien); Spec begründet: reine Löschung nicht teilbar.
- Bei umgebauten Tests entscheidet der Entwickler je Fall über Wegfall; Nachweis nur im Commit.
- Ungenutzte Prüfstand-Hilfen haben keinen eigenen Test, nur Lint und Build.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
