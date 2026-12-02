---
spec_file: docs/specs/modules/fix_3381_verlassen_flush_reihenfolge.md
spec_sha256: a60d66b453d188611d81a1d9a7ceadd5ed8e32a454be2bf711b8bee1ac1a95d2
spec_frozen_sha256: 27825e8f07c5dfb1e4c02f9295bcaa8ca75e3a573978d1a88e81521c7ced390d
---

# PO-Briefing: fix-3381-verlassen-flush-reihenfolge

- **Spec:** docs/specs/modules/fix_3381_verlassen_flush_reihenfolge.md
- **Issue:** #3381
- **Erstellt:** 2026-11-30

## Was gebaut wird

Eine Änderung im Reiter Wetter geht nicht mehr verloren, wenn danach die Zustellung geändert und die Seite sofort geschlossen wird.

## Definition of Done

Der bisher als offen markierte Testfall „Wetter ändern, Zustellung ändern, Seite verlassen“ läuft ohne Abschwächung grün, und beide Änderungen stehen gespeichert.

## Wie geprüft wird

Automatische Tests prüfen die Reihenfolge der Speichervorgänge, den Normalfall und die Trennung zweier Nutzer; eine Browser-Abnahme ist nicht vorgesehen.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
