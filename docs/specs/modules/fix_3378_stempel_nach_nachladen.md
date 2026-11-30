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

## Scope

- **In Scope:** Stempel-Rücklage nach gescheitertem Nachladen im Reiter Wetter (Ortsvergleich, `nachKonfliktLaden`) und in „Nochmal speichern“ (`retryConflict`); gemeinsamer Helfer `legeStempelZurueck` samt Platzhalter in `etagRegistry.ts`.
- **Out of Scope:** Backend (Go/Python), Trip-Editor-Verhalten bei erfolgreichem Nachladen, neue Oberflächentexte.

## Estimated Scope

- **LoC:** ca. +20 Quelle, 1 Test. **Effort:** low

## Acceptance Criteria

- **AC-1:** Given Speichern im Vergleich ergibt 412 und das Nachladen liefert 200 mit ETag, aber der Rumpf bricht ab, When der Nutzer weiter eingibt, Then trifft die Eingabe erneut auf 412, der Konflikt bleibt gemeldet und die fremde Ampel bleibt erhalten.
- **AC-2:** Given „Nochmal speichern“ scheitert beim Nachladen (`retryConflict`) mit demselben Abbruch, Then gilt ebenfalls wieder der Stempel von vor dem GET (oder der Platzhalter, wenn es keinen gab).

## Definition of Done

- [x] AC-1 und AC-2 durch Tests belegt, die am Stand von `origin/main` rot und mit der Änderung grün sind.
- [x] Bestehende Tests der 412-Auflösung (#2988) und des Konflikt-Retry bleiben grün.
- [x] Adversary mit Mutations-Gegenprobe: VERIFIED.
- [ ] 6 CI-Checks grün; Staging-Abnahme durch die Mac-Sitzung (Cloud-Grenze).

## Test Plan

- `vergleich_412_aufloesung_2988.test.ts`, Fall `massstab_nachladen_bricht_im_rumpf_ab_3378` (AC-1): GET liefert 200 mit ETag, Rumpf bricht ab; die nächste Eingabe muss 412 treffen, Konflikt und fremde Ampel bleiben.
- `saveStatusConflictRetry.test.ts`, Fall `retryConflict: 200 mit ETag, Rumpf bricht ab` (AC-2): Stempel nach dem Abbruch gleich dem von vor dem GET, nächster Speichervorgang ergibt 412.
- Lauf: `node --import ./test-lib-loader.mjs --experimental-strip-types --experimental-test-module-mocks --test <beide Dateien>`.
