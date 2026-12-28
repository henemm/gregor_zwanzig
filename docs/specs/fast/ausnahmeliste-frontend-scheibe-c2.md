---
entity_id: ausnahmeliste_frontend_scheibe_c2
type: refactor
created: 2026-12-28
updated: 2026-12-28
status: draft
workflow: ausnahmeliste-frontend-scheibe-c2
supersedes: []
version: "1.0"
tags: [adr-0127, ratsche, frontend, katalog, issue-4020, issue-3825, issue-3260]
---

# Ausnahmeliste Frontend, Scheibe C2: toter Route-Korridor-Baustein aus `corridorEditorState.ts` (#4020)

## Approval

- [ ] Approved

## Purpose

Nach Scheibe C1 stehen 4 Funde auf der Ausnahmeliste des Frontends (ADR-0127 Nr. 3), alle in `corridorEditorState.ts`: die fest verdrahtete Trip-Zeilenliste `ROUTE_METRIC_DEFS` samt Textzuordnung `ROUTE_ZEILEN_TEXT`, der Filter `FRONTEND_EXCLUDED_CATALOG_IDS` und die Verzweigung `thunder_level` in der Alt-Umschlüsselung. Eine Prüfung der Aufrufer zeigt: dieser ganze Route-Teil wird im Produktivcode von nichts mehr benutzt (der alte Korridor-Editor ist seit #2794 entfernt; die Wertebereiche kommen heute aus dem Reiter Wetter über die API). Er lebt nur noch in seinen eigenen Tests. C2 löscht ihn samt Tests und Texten; danach ist die Ausnahmeliste leer (0) und der Höchststand 0. Für Nutzer ändert sich nichts.

## Source

- **File:** `frontend/src/lib/components/shared/wetter-tab/corridorEditorState.ts`, `frontend/src/lib/components/shared/wetter-tab/compareMetricCatalogLoader.ts`
- **Identifier:** `ROUTE_ZEILEN_TEXT`, `zeilenLabel`, `zeilenHinweis`, `routeDef`, `ROUTE_METRIC_DEFS`, `ROUTE_METRIC_DEF_BY_ID`, `ROUTE_CTX_DEFAULTS`, `FRONTEND_EXCLUDED_CATALOG_IDS`, `ROUTE_CORRIDOR_CATALOG_IDS`, `percentBoundToOrdinal`, `migrateLegacyThunderCorridors`, `buildRoutePool`, `addRow`, `buildRoutePrefillRows`, `RouteMetricDef`; im Lader `buildRouteMetricDefsFromCatalog`, `loadRouteExtraMetricDefs`

> **Schicht:** nur Frontend (SvelteKit), Textkataloge und Ratsche-Dateien. Kein Go-, kein Python-Produktcode, kein Datenmodell, keine API-Änderung. Die generierte Datei `alertMetricMapping.generated.json` bleibt (Go bindet sie weiter ein); nur der Frontend-Leser entfällt.
>
> **Querschnitt:** Trip/Ortsvergleich: der Ortsvergleichs-Teil der Datei (`buildComparePool`, `addCompareRow`, `buildComparePrefillRows`, `_COMPARE_DEFAULTS`, Profil-Vorbelegung, Hilfsfunktionen zum Ziehen) bleibt unberührt. Mandantentrennung: keine Nutzerdaten. Kanäle: unberührt. Gespeicherte Korridore bleiben unverändert (nur gelöscht wird Code, der sie nirgends mehr liest).

## Estimated Scope

- **LoC:** App-Code ca. -330/+0 (reines Löschen, ca. 270 Zeilen `corridorEditorState.ts`, ca. 50 im Lader, 10 Textschlüssel je Sprache); Testcode ca. -700 (ganze Route-Testdateien entfallen, Reste angepasst)
- **Files:** 2 Quelldateien, 2 Textkataloge (`de/layout.json`, `en/layout.json`), 2 Ratsche-Dateien; Tests: ca. 8 Testdateien (3 gelöscht oder auf den Vergleichs-Teil gekürzt)
- **Effort:** medium; reines Löschen toter Pfade, kein neues Verhalten. Die App-Code-Grenze „±250 Zeilen“ wird durch Löschen überschritten; sie zielt auf Hinzugefügtes, Hinzufügungen sind null.

## Scope

In C2: der Route-Teil wie unter Identifier, die zugehörigen Texte `layout.korridor_zeile.*` und `layout.korridor_hinweis.*`, ihre Tests, der Gleichlauf-Teil für `ROUTE_CORRIDOR_CATALOG_IDS` in `tests/tdd/test_alert_metric_mapping_parity.py` (Python-Quelle ↔ generierte Datei ↔ Go bleibt bewacht, nur die Prüfung des TS-Nachbaus entfällt), Ratsche 4 → 0. Nicht in Scope: der Ortsvergleichs-Teil von `corridorEditorState.ts`, jede sichtbare Änderung.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `tests/helpers/katalog_verarbeitung_scan.py` | Ratsche | Scanner (nur lesen) |
| `tests/unit/ein_katalog_ausnahmen.json`, `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` | Ratsche | Höchststand 4 → 0; `FRONTEND_LISTE` und `FRONTEND_VERZWEIGUNG` kommen in `OHNE_BESTAND` |
| ADR-0127 Nr. 3 | Architektur | Frontend bezieht Metrik-Wissen über die API |

## Implementation Details

- **Beleg der Totheit (vor dem Löschen erneut prüfen):** Außerhalb von Tests und der Datei selbst importiert nur `compareMetricCatalogLoader.ts` Wertnamen aus `corridorEditorState.ts` (`_COMPARE_DEFAULTS`, `ROUTE_CORRIDOR_CATALOG_IDS`); `loadRouteExtraMetricDefs` und `buildRouteMetricDefsFromCatalog` haben keinen Aufrufer. Alle Svelte-Dateien importieren nur die Typen `IdealRange` und `CompareMetricDef`. Der Entwickler führt die Suche vor dem Löschen aus und bricht ab, wenn ein Produktivaufrufer auftaucht.
- **Löschen in `corridorEditorState.ts`:** alle Namen unter Identifier, dazu der Import von `alertMetricMapping.generated.json` und `Corridor`/`WeatherConfigMetric`, falls danach ungenutzt. `TRIP_SUM_METRICS_WITHOUT_MARK`, `supportsMark`, `countEffectiveMarks`, `removeRow`, `patchRow`, `validateCorridorRows`, `buildCorridorSavePayload` und `CorridorRowState` bleiben, solange sie keine gelöschten Namen brauchen (sie haben eigene Tests und keinen Fund). `ROUTE_CTX_DEFAULTS` entfällt mit `addRow` (nur dessen Vorgabewert); `addRow` hat keinen Produktivaufrufer.
- **Lader:** `buildRouteMetricDefsFromCatalog`, `loadRouteExtraMetricDefs`, `_ROUTE_COVERED_METRIC_IDS` und die nun ungenutzten Importe entfallen; der Rest des Laders und der Vergleichs-Katalog bleiben.
- **Texte:** die zehn Schlüssel `layout.korridor_zeile.*`/`layout.korridor_hinweis.*` in `de/layout.json` und `en/layout.json` entfallen, ebenso ihre Anker in den Sprachtests (`f8KatalogAnker.ts`, `f8Pruefstand.ts`, `deutsch_unveraendert.test.ts`, `layout_korridor_sprache.test.ts`, soweit sie nur diese Zeilen prüfen).
- **Tests:** Dateien, die ausschließlich den Route-Teil prüfen (`routeCorridorPoolCatalogExpansion.test.ts`, Route-Abschnitte in `corridorEditorState.test.ts`, `weatherMetricsTabCorridorCoupling.test.ts`, `corridorMarkSupport.test.ts`), werden gelöscht oder auf den bleibenden Teil gekürzt. In `tests/tdd/test_alert_metric_mapping_parity.py` entfallen nur die Tests, die `corridorEditorState.ts` lesen; die Python↔Generierte-Datei↔Go-Tests bleiben.
- **Ratsche:** `ein_katalog_ausnahmen.json` per `scanne_frontend --schreibe-ausnahmen` neu erzeugen (leer), `hoechststand` und `HOECHSTSTAND` auf 0, `OHNE_BESTAND` um `FRONTEND_LISTE` und `FRONTEND_VERZWEIGUNG` erweitern, Kommentarzeile `#4020 C2: -4`. Die Gegenproben der Frontend-Arten (Datei mit Liste/Verzweigung im temporären Verzeichnis) bleiben und belegen die Wirksamkeit.

## Expected Behavior

- **Input:** Frontend-Stand nach C1 (Ausnahmeliste 4, nur `corridorEditorState.ts`).
- **Output:** Der Frontend-Scan findet nichts mehr; Ausnahmeliste leer, Höchststand 0.
- **Side effects:** Für Nutzer keine sichtbare Änderung, kein anderer Speicherschlüssel, keine neuen Abhängigkeiten. Gespeicherte Trip- und Vergleichs-Korridore werden von keinem gelöschten Code gelesen oder verändert.

## Acceptance Criteria

- **AC-1:** Given der Frontend-Quelltext / When nach den gelöschten Namen (`ROUTE_METRIC_DEFS`, `ROUTE_ZEILEN_TEXT`, `buildRoutePool`, `addRow`, `ROUTE_CORRIDOR_CATALOG_IDS`, `loadRouteExtraMetricDefs` u. a.) gesucht wird / Then findet sich kein Treffer mehr in App-Code, Tests oder Textkatalogen, und `svelte-check` sowie die gesamte Frontend-Testsuite sind grün.
  - Test: Suche in `frontend/src` leer (Beleg im Issue), `svelte-check`, `npm test` (alle Frontend-Tests).

- **AC-2:** Given der Ortsvergleichs-Teil der Datei / When seine bestehenden Tests laufen (`buildComparePool`, `addCompareRow`, `buildComparePrefillRows`, `buildCompareCorridorSavePayload`, Ziehen/Klemmen, `supportsMark`, `validateCorridorRows`) / Then sind sie unverändert grün, und der Metrik-Katalog des Vergleichs lädt wie zuvor (`loadCompareMetricCatalog`).
  - Test: bestehende Tests `corridorEditorState.test.ts` (verbleibender Teil), `compareMetricCatalogLoader`-Tests; Sichtprüfung des Ortsvergleichs auf Staging nach dem Deploy (Reiter Wetter mit Wertebereichen lädt und speichert).

- **AC-3:** Given die Textkataloge / When die Sprachtests laufen / Then fehlen die zehn Schlüssel `layout.korridor_*` in Deutsch und Englisch, und kein Test oder Quelltext verweist noch auf sie.
  - Test: `deutsch_unveraendert.test.ts` und Katalog-Gleichlauf-Tests grün.

- **AC-4:** Given die Datei `alertMetricMapping.generated.json` / When die Gleichlauf-Prüfung `tests/tdd/test_alert_metric_mapping_parity.py` läuft / Then bleiben Python-Quelle, generierte Datei und Go-Einbindung bewacht und grün; nur die Prüfungen des gelöschten TS-Nachbaus entfallen.
  - Test: `tests/tdd/test_alert_metric_mapping_parity.py` grün, Go-Test zur Einbindung unverändert grün.

- **AC-5:** Given die Ratsche „ein Katalog, eine Verarbeitung“ / When sie gegen das Frontend läuft / Then meldet sie 0 Funde, Ausnahmeliste und Höchststand stehen auf 0, und ein zusätzlicher Fund (neue Datei mit Metrik-Liste oder `kind === 'wind'`) macht den Test rot.
  - Test: `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` (Zahl 0; Gegenproben für `FRONTEND_LISTE`/`FRONTEND_VERZWEIGUNG` im temporären Verzeichnis bleiben grün; Mutation: ein neues `kind === 'wind'` in einer Svelte-Datei lässt ihn scheitern).

## Test Plan

- Zuerst rot (TDD): Ratsche-Zahl 0 und die Such-Tests für AC-1/AC-3 (kein Treffer) sind vor dem Löschen rot, danach grün. Reine Löschung: kein neues Verhalten, daher kein neuer Verhaltenstest; die Wirksamkeit belegen die bleibenden Tests des Vergleichs-Teils (AC-2).
- Betroffene Tests: wie unter Implementation Details; vor dem Löschen je Datei prüfen, dass der Rest nichts Gelöschtes mehr braucht.
- Nach dem Deploy: `/e2e-verify` gegen Staging, Sichtprüfung Ortsvergleich-Editor (Reiter Wetter) und Trip-Editor (Reiter Wetter).

## Definition of Done

- [ ] Alle ACs belegt, Ausnahmeliste und Höchststand 0, `svelte-check` und Frontend-Tests grün
- [ ] CI (6 Checks) grün, gemergt, Staging-Prüfung und Selftest bestanden
- [ ] #4020 mit Beleg geschlossen (Frontend-Ausnahmeliste leer)
