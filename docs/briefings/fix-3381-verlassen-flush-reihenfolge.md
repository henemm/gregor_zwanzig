---
spec_file: docs/specs/modules/fix_3381_verlassen_flush_reihenfolge.md
spec_sha256: e224257f7971a75958d6e9e4983596845c77dea89e4c8d2ccdd92cc0bdb03ada
spec_frozen_sha256: d9d9bea2cc15ffe27f7c746c4a4ad592d739deaafb4783e5a0c1b8142c7f490c
---

# PO-Briefing: fix-3381-verlassen-flush-reihenfolge

- **Spec:** docs/specs/modules/fix_3381_verlassen_flush_reihenfolge.md
- **Issue:** #3381
- **Erstellt:** 2026-11-30

## Was gebaut wird

Eine Änderung im Reiter Wetter geht nicht mehr verloren, wenn gleich danach die Zustellung geändert und die Seite geschlossen wird.

## Definition of Done

Der bisher als offen markierte Testfall „Wetter ändern, Zustellung ändern, sofort Seite verlassen“ läuft ohne Abschwächung grün, und beide Änderungen stehen gespeichert.

## Wie geprüft wird

Automatische Tests prüfen Reihenfolge, den Normalfall ohne offenes Speichern und die Trennung zweier Nutzer; echte Browser-Abnahme ist nicht Teil der Spec.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
