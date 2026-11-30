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
