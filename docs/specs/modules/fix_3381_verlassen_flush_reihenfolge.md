---
entity_id: fix_3381_verlassen_flush_reihenfolge
type: bugfix
created: 2026-11-30
updated: 2026-11-30
status: approved
version: "1.0"
workflow: fix-3381-verlassen-flush-reihenfolge
tags: [trip-hub, wetter, zustellung, speichern, keepalive]
---

# Verlassen-Speicherung überholt laufende Schreibvorgänge nicht mehr (Issue #3381)

## Approval

- [x] Approved (Auftrag Epic #2791, Haupt-Sitzung 2026-11-30; Bug-Issue mit Fertig-Kriterium)

## Purpose

Ändert der Nutzer im Reiter Wetter etwas und gleich danach die Zustellung und schließt die Seite, während das erste Speichern noch läuft, geht die Wetter-Änderung verloren: der Verlassen-Schreibvorgang (keepalive) geht ohne Einreihung an der Warteschlange vorbei, ändert den Server-Stempel, und der zweite Wetter-Schreibvorgang bekommt 412.

## Source

- **File:** `frontend/src/lib/api.ts` (`request`), `frontend/src/lib/etagRegistry.ts`
- **Identifier:** `request`, neue Hilfsfunktion `hatOffeneSchreibvorgaenge`

> **Schicht:** reines Frontend. **Mandantentrennung:** keine neuen Datenpfade; Test mit zwei Nutzern.
> **Kanäle:** unverändert.

## Estimated Scope

- **LoC:** ca. +15 Quelle, Test angepasst. **Files:** 2 Quell-, 2 Testdateien. **Effort:** low

## Acceptance Criteria

- **AC-1:** Given ein Schreibvorgang auf einen Trip ist unterwegs oder eingereiht, When der Verlassen-Flush (keepalive) für denselben Trip losgeht, Then startet er sofort, jeder danach eingereihte Schreibvorgang derselben Trip wartet auf ihn und übernimmt den von ihm hinterlassenen Stempel, sodass kein Schreibvorgang des Nutzers 412 bekommt und alle Eingaben auf dem Server stehen.
- **AC-2:** Given kein Schreibvorgang ist offen, When der Verlassen-Flush losgeht, Then wird er unverändert sofort und ohne Warteschlange abgesetzt.
- **AC-3:** Given zwei verschiedene Nutzer mit je eigenem Trip, When beide Flüsse laufen, Then schreibt jeder nur seinen eigenen Trip.

## Scope

- **Drin:** `request` in `api.ts` (Verlassen-Flush startet sofort; spätere Schreibvorgänge derselben Trip warten auf ihn und übernehmen seinen Stempel), zwei Hilfsfunktionen in `etagRegistry.ts`, Tests.
- **Nicht drin:** Controller, Reiter, Go-API, Python-Kern, Konfliktbehandlung (412 bleibt wie bisher).

## Definition of Done

- Der als todo markierte Fall „erst wetter (Tagesfenster), dann zustellung, sofort Verlassen“ läuft ohne `todo` grün.
- Neue Tests: Barriere, fremder Trip eines zweiten Nutzers, Flush ohne offenen Vorgang, gescheiterter Flush blockiert die Kette nicht.
- Adversary VERIFIED, alle 6 CI-Checks grün.

## Test Plan

- `trip_wetter_zustellung_ein_controller.test.ts` (Fall unabgeschwächt), `trip_verlassen_flush_barriere_3381.test.ts` (4 Fälle, zwei Nutzer), Nachbartests `trip_unload_flush_bei_konflikt`, `wetter_metriken_speichern_beim_entladen`, `trip_speicherung_reicht_keepalive_durch`, `rework_3020_zustellung_ifmatch_keepalive`.
- Mutationsprobe durch `implementation-validator`.
