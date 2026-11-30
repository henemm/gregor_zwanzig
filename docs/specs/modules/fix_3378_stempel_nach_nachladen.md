---
entity_id: fix_3378_stempel_nach_nachladen
type: bugfix
created: 2026-11-30
updated: 2026-11-30
status: approved
version: "1.0"
workflow: fix-3378-stempel-nach-nachladen
tags: [orts-vergleich, wetter, 412, etag]
---

# Gescheitertes Nachladen nach 412 lässt den alten Stempel gelten (Issue #3378)

## Approval

- [x] Approved (Auftrag Epic #2791, Haupt-Sitzung 2026-11-30; Bug-Issue mit Erwartung)

## Purpose

Nach 412 lädt der Reiter Wetter den Ortsvergleich neu. Bricht die Antwort im Rumpf ab (200 mit ETag), legte `send` den frischen Stempel schon in die Registry; die nächste Eingabe ging mit 200 durch und überschrieb die fremde Ampel. Nach gescheitertem Nachladen gilt wieder der Stempel von vor dem GET.

## Source

- **File:** `frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts` (`nachKonfliktLaden`), `frontend/src/lib/stores/saveStatusStore.svelte.ts` (`retryConflict`), `frontend/src/lib/etagRegistry.ts` (`legeStempelZurueck`)

> **Schicht:** reines Frontend. **Mandantentrennung:** keine neuen Datenpfade. **Kanäle:** unverändert.

## Estimated Scope

- **LoC:** ca. +20 Quelle, 1 Test. **Effort:** low

## Acceptance Criteria

- **AC-1:** Given Speichern im Vergleich ergibt 412 und das Nachladen liefert 200 mit ETag, aber der Rumpf bricht ab, When der Nutzer weiter eingibt, Then trifft die Eingabe erneut auf 412, der Konflikt bleibt gemeldet und die fremde Ampel bleibt erhalten.
- **AC-2:** Given „Nochmal speichern“ scheitert beim Nachladen (`retryConflict`) mit demselben Abbruch, Then gilt ebenfalls wieder der Stempel von vor dem GET (oder der Platzhalter, wenn es keinen gab).
