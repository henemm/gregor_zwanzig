# Kontext: #3363 Abwahl der Temperatur nimmt abgeleitete Größen mit

## Problem
Reiter Wetter: „−" an Temperatur oder gefühlter Temperatur lässt Nacht-Tiefst, Tagestief, Tageshoch in Auswahl und Mail stehen. #2454 AC-2 (freigegeben) verlangt die Mitnahme. PO-Entscheidung 2026-11-30 (Issue #3363): Abwahl nimmt abgeleitete Größen mit; einzeln umgezogene bleiben; DEC-6 bleibt.

## Betroffene Stellen
- `frontend/src/lib/components/shared/wetter-tab/wetterZustand.ts`: `ohneMetrik` filterte nur die eine Kennung.
- `frontend/src/lib/components/organisms/wetter-tab/WetterTabInhalt.svelte`: einziger Aufrufer, reicht `context` durch.
- Regeln Elter→Kind: `DERIVED_METRIC_RULES` (`trip-detail/metricsEditor.ts`), spiegelt Python `loader.py::_DERIVED_METRIC_RULES`.
- Prüfstein: `p5c_ableitung_hub_orte_ausgabe.test.ts` Fall `minus_elter_nimmt_mitgelaufene_kinder_mit` (war `todo`).
- Eingefrorene Referenz `tests/fixtures/ampel_zaehler_referenz_2988.json` hält für `route|*|metrik_weg*/elter_weg*` den alten Stand.

## Python/Mail-Seite
Die Mail liest die gespeicherte Auswahl (`metrics[]` mit `enabled`); das Frontend schreibt die abgewählten Kinder als `enabled:false`, der Loader leitet dann nicht erneut ab (Fall im p5c-Test mit echter Python-Ausgabe). Keine Python-Änderung nötig.

## Orts-Vergleich
Gleicher Code, aber der Vergleich leitet keine Kinder ab (`AUSWAHL_ABLEITUNG.vergleich`); die Abwahl nimmt dort nichts mit (Tabelle statt Kontext-Weiche).

## Mac-Übernahme (2026-12-02, Sammelauftrag #3648)
- Branch `claude/3363-abgeleitete-mit-abwaehlen` per Merge auf aktuellen main gebracht, keine Konflikte (trotz #3381/#3378/#3362/#3367 im selben Editor).
- #3643 (main-roter `test`-Check) ist geschlossen; PR-CI war vor dem Merge 6/6 grün.
- Einziger Aufrufer von `ohneMetrik` bleibt `WetterTabInhalt.svelte::entfernen`.
- Offener Schritt: RED gegen main-Code erneut belegen, Adversary auf Merge-Stand, CI, Merge, Staging, Prod.

## Analysis
- **Type:** Bugfix (Root Cause am main-Stand nachgeprüft).
- **Root Cause:** main `wetterZustand.ts::ohneMetrik` filtert nur `x !== id`; die von `mitMetrik`/`AUSWAHL_ABLEITUNG.route` hinter dem Elter angehängten Kinder (`DERIVED_METRIC_RULES`) bleiben stehen und gehen als `enabled:true` in die Mail.
- **Affected Files:** `wetterZustand.ts` (MODIFY, +20), `WetterTabInhalt.svelte` (MODIFY, 1 Zeile), `p5c_ableitung_hub_orte_ausgabe.test.ts` (MODIFY, `todo` entfernt + Fälle), `tests/fixtures/ampel_zaehler_referenz_2988.json` (MODIFY, Referenz nachgezogen), Test-/Gate-Begleitdateien laut PR.
- **Scope/Risk:** niedrig; reine Zustandsfunktion, ein Aufrufer, Vergleich per Tabelle unverändert.
- **Approach:** Kinder, die lückenlos direkt hinter dem Elter stehen, gelten als mitgelaufen und gehen mit; sonst bleiben sie (DEC-6).
- **Grenzfall (bewusst):** Ein Kind, das der Nutzer einzeln genau direkt hinter den Elter zieht, ist von „mitgelaufen“ nicht unterscheidbar und geht mit. Kein Positions-Merkmal in den Daten; im Adversary prüfen, nicht im Scope.
- **Open Questions:** keine (PO-Entscheidung 30.11. im Issue).
