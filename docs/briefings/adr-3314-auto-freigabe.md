---
spec_file: docs/specs/modules/adr_3314_auto_freigabe.md
spec_sha256: 2c83615be0c3ed76d442b5e46e50b12d3d385b8b9cc5ef14a3bbde085660f3ff
spec_frozen_sha256: 387869d56fbf0f4ee8980bb58fc7d1a479588ae21966ae4924b466336a706cd2
---

# PO-Briefing: adr-3314-auto-freigabe

- **Spec:** docs/specs/modules/adr_3314_auto_freigabe.md
- **Issue:** #3314
- **Erstellt:** 2026-12-03

## Was gebaut wird

Die Projektregeln erlauben offiziell, dass Specs bei grüner Ampel ohne deine Freigabe weiterlaufen.

## Definition of Done

Eine neue Architektur-Entscheidung existiert, die vier widersprüchlichen Regelstellen nennen die Auto-Ausnahme, und alle Prüfungen laufen grün durch.

## Wie geprüft wird

Automatische Tests prüfen den Regeltext und die Verzeichnis-Konsistenz; ob das Plugin tatsächlich automatisch freigibt, prüfen sie nicht.

## Kritische Anmerkungen

- Cloud-Sitzungen und andere Rechner bleiben vorerst bei manueller Freigabe; Angleichung ist als Folge-Issue #3761 ausgelagert.
- Zusätzlich eingebaut: ein Wächtertest für die Regeltexte, den niemand verlangt hat; unkritisch.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
