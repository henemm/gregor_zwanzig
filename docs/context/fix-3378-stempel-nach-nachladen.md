# Kontext: fix-3378-stempel-nach-nachladen

Bug #3378 (Epic #2791, Reiter Wetter, Ortsvergleich): Nach 412 lädt der Reiter den Vergleich neu. Bricht die GET-Antwort im Rumpf ab (200 mit ETag), bleibt der frische Stempel in der ETag-Registry; die nächste Eingabe geht mit 200 durch und überschreibt die fremde Ampel.

## Analysis

### Type
Bug (reines Frontend)

### Affected Files (with changes)
| File | Change Type | Description |
|------|-------------|-------------|
| frontend/src/lib/etagRegistry.ts | MODIFY | `legeStempelZurueck` + Platzhalter-Konstante |
| frontend/src/lib/components/shared/wetter-tab/wetterTabSpeicherung.ts | MODIFY | `nachKonfliktLaden`: Stempel auch bei fehlgeschlagenem GET/Rumpf zurücklegen |
| frontend/src/lib/stores/saveStatusStore.svelte.ts | MODIFY | `retryConflict`: gleiche Rücklage im Fehlerpfad |
| frontend/src/lib/components/shared/wetter-tab/__tests__/vergleich_412_aufloesung_2988.test.ts | MODIFY | Fall Rumpf-Abbruch |
| frontend/src/lib/stores/__tests__/saveStatusConflictRetry.test.ts | MODIFY | Fall Rumpf-Abbruch im retryConflict |

### Root Cause
Der GET setzt den Stempel schon beim Eintreffen der Header (`send`); ein Abbruch im Rumpf lief in den `catch`-Pfad, der den Stempel von vor dem GET nicht zurücklegte.

### Scope Assessment
5 Dateien, ca. +20 Quelle, Effort low. Mandantentrennung: keine neuen Datenpfade.
