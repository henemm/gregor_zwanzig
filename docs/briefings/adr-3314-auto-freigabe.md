---
spec_file: docs/specs/modules/adr_3314_auto_freigabe.md
spec_sha256: b0b06544b9ec783e8a15ec1701d84ca4298cd17ce69f9858132417cfd1979e8d
spec_frozen_sha256: 13a3e87e7574b31de8b6074d3b84c46b89655108fc7cc3eb320f1db33c2bad11
---

# PO-Briefing: adr-3314-auto-freigabe

- **Spec:** docs/specs/modules/adr_3314_auto_freigabe.md
- **Issue:** #3314
- **Erstellt:** 2026-12-03

## Was gebaut wird

Im Auto-Modus gelten Specs mit grüner Ampel als freigegeben; Regeltexte und ein neues Architektur-Dokument werden angeglichen.

## Definition of Done

Das neue Architektur-Dokument steht im Index, alle vier Regelstellen nennen die Auto-Ausnahme, und alle Prüfungen sowie CI-Checks sind grün.

## Wie geprüft wird

Ein Texttest weist nach, dass die Regeltexte einheitlich sind; ob das Werkzeug tatsächlich automatisch freigibt, wird nicht getestet.

## Kritische Anmerkungen

- Auto-Freigabe wirkt nur auf Ihrem Mac; Cloud-Sitzungen verlangen weiter Ihre Freigabe, Angleichung läuft separat in Ticket 3761.
- Geprüft wird nur Dokumenttext, nicht das Laufzeitverhalten des Plugins.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
