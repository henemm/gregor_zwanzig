---
spec_file: docs/specs/fast/alarm-vorschau-ampelfelder.md
spec_sha256: b30935a093691ca08c4fb0c7f7fefa99782b47c9385808477b0ee58c4cd9163c
spec_frozen_sha256: 6daf26a15d0fd028df72674518bc3dccbad5f78b01a600142b6b530f0a10b086
---

# PO-Briefing: alarm-vorschau-ampelfelder

- **Spec:** docs/specs/fast/alarm-vorschau-ampelfelder.md
- **Issue:** #2875
- **Erstellt:** 2026-12-25

## Was gebaut wird

Die Alarm-Vorschau zeigt künftig denselben Ampel-Farbwechsel-Text wie der echte Versand, etwa „von gelb auf orange“.

## Sichtbare Änderung

- **Heute:** Die Vorschau zeigt immer den alten Änderungstext, nie den Farbwechsel.
- **Danach:** Mit Farbangaben zeigt sie „von gelb auf orange verschärft“ und im SMS-Kürzel :Y>O.
- **Was wegfällt oder schlechter wird:** Nichts. Ohne Farbangaben bleibt die Vorschau unverändert.

## Definition of Done

Die Vorschau-Routen liefern bei Farbangaben denselben Text wie der Versand, auf Staging nachgeprüft, und Issue #2875 ist geschlossen.

## Wie geprüft wird

Automatische Tests vergleichen die Vorschau mit dem Versand-Text für Trip, Route und Vergleich; ein Bedienfeld wird nicht getestet.

## Kritische Anmerkungen

- Zusatz: Ungültige Farbangaben werden mit Fehler 422 abgewiesen; das verlangte das Ticket nicht. Betrifft nur das Prüfwerkzeug.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
