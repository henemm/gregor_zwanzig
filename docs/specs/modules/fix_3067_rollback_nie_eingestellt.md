---
entity_id: fix_3067_rollback_nie_eingestellt
type: bugfix
created: 2026-11-30
updated: 2026-11-30
status: approved
version: "1.0"
workflow: fix-3067-rollback-nie-eingestellt
tags: [orte-vergleich, wertebereiche, rollback, "3047", "3067"]
---

# Orte-Vergleich: gescheitertes Speichern macht „nie eingestellt“ nicht zur Vollauswahl

## Approval

- [x] Approved (Bugfix ohne Produktentscheidung, Tech Lead)

## Purpose

Bei Altbestand (Orte-Vergleich ohne gespeicherte `active_metrics`) hält der Editor die Metrik-Auswahl als `null` = „nie eingestellt“ (#3061). Scheitert das Speichern einer Wertebereiche-Änderung, setzt `rollbackCorridorSnapshot` die Auswahl auf die bereits zur Vollliste aufgelöste Kopie zurück. Der Ausblick im Editor zeigt dann alle Größen, die Mail weiter die sieben festen Spalten (Editor ≠ Mail, #3047 AC-13/AC-21), bis der Nutzer neu lädt. Die Korrektur stellt beim Rollback den ursprünglichen Rohwert (`null`) wieder her. Reiner Frontend-Fix, keine Auswirkung auf Mandantentrennung, Kanäle oder gespeicherte Daten.

## Source

- **File:** `frontend/src/lib/components/shared/wetter-tab/wertebereicheVergleichSpeicherung.ts`
- **Identifier:** `corridorSnapshotAus` / `rollbackCorridorSnapshot`

## Scope

- **Enthalten:** der Schnappschuss merkt zusätzlich den Rohwert der Metrik-Auswahl; der Rollback stellt diesen Rohwert wieder her. Die zu sendende Nutzlast und der Änderungsvergleich bleiben unverändert (materialisierte Liste).
- **Nicht enthalten:** Trip-Editor, Go-API, Python-Core, Mail-Renderer.

## Acceptance Criteria

- **AC-1:** Given ein Orte-Vergleich ohne gespeicherte Metrik-Auswahl (Editor-Zustand `null`), When der Nutzer einen Wertebereich ändert und das Speichern scheitert, Then ist die Metrik-Auswahl im Editor danach weiterhin „nie eingestellt“ (`null`) und nicht die Vollliste.
- **AC-2:** Given ein Orte-Vergleich mit gespeicherter Metrik-Auswahl, When das Speichern einer Wertebereiche-Änderung scheitert, Then ist die Auswahl danach exakt die vorherige Liste (unverändert zum Stand vor dem Speichern).
- **AC-3:** Given ein Orte-Vergleich ohne gespeicherte Metrik-Auswahl, When das Speichern gelingt, Then wird die bisherige Nutzlast unverändert gesendet und der Editor-Zustand nicht zusätzlich verändert.

## Test Plan

- `frontend/src/lib/components/shared/wetter-tab/__tests__/wertebereiche_vergleich_rollback_nie_eingestellt_3067.test.ts` (AC-1 und AC-3; war vor dem Fix rot, AC-1).
- AC-2: bestehende Rollback-Tests (`compare_hub_orte_idealwerte_persistenz.test.ts`, `hub_idealwerte_fehlschlag_erreicht_speichertakt.test.ts`) plus ergänzte Fälle in der neuen Testdatei (u. a. In-place-Änderung nach Schnappschuss; Mutations-Gegenprobe: 4 Verfälschungen, alle gefangen).

## Estimated Scope

- **LoC:** ca. +6 Quelltext, +60 Tests
- **Files:** 1 Quelldatei, 1 Testdatei
