---
entity_id: ausnahmeliste_frontend_null_scheibe_a
type: refactor
created: 2026-12-27
updated: 2026-12-27
status: draft
workflow: ausnahmeliste-frontend-null
supersedes: []
version: "1.0"
tags: [adr-0127, ratsche, frontend, tote-code-loeschung, issue-4020, issue-3825, issue-3260]
---

# Ausnahmeliste Frontend auf null, Scheibe A: Totes löschen (#4020)

## Approval

- [ ] Approved

## Purpose

Das Frontend trägt noch Metrik-Wissen als Konstanten und Schwellen (Ausnahmeliste der Katalog-Ratsche, ADR-0127 Nr. 3/4). Ein Teil davon hat keinen Produktaufrufer mehr. Scheibe A löscht genau diesen toten Code samt seiner Tests und senkt Ausnahmeliste und Höchststand fest. Die lebenden Fundstellen folgen in Scheibe B (Katalogfelder) und Scheibe C (Darstellung/Demo), je eigener Workflow; #4020 wird erst nach Scheibe C geschlossen.

## Source

- **File:** `frontend/src/lib/utils/weatherUtils.ts`, `frontend/src/routes/_home/cockpitHelpers.ts`, `frontend/src/lib/types.ts`, `frontend/src/routes/account/+page.server.ts`, `frontend/src/lib/components/trip-detail/metricsEditor.ts`
- **Identifier:** `wmoToWIconKind`, `weatherSummary`, `ForecastDataPoint` (samt `ForecastMeta`, `ForecastResponse`), `FALLBACK_TEMPLATES`, tote Teile von `metricsEditor.ts` (siehe Implementation Details)

> **Schicht:** ausschliesslich Frontend (`frontend/src/...`, SvelteKit) plus zwei Ratsche-Dateien unter `tests/unit/`. Kein Go-, kein Python-Produktcode, kein API-Vertrag.
>
> **Querschnitt:** Kein Trip/Ortsvergleich-Pendant (es wird nur gelöscht). Keine Nutzerdaten bewegt, kein Zwei-Nutzer-Test nötig. Keine Briefing-/Alarm-Inhalte betroffen; alle vier Kanäle unberührt.

## Estimated Scope

- **LoC:** App-Code ca. -285 (reine Löschzeilen), Testcode ca. -250/+30
- **Files:** 5 App-Dateien, 2 Ratsche-Dateien, Testdateien (siehe Scope)
- **Effort:** medium; wegen der Grenze 4-5 Dateien / ±250 Zeilen App-Code in zwei Teilschritte geschnitten (A1, A2), je eigener Commit mit eigener Absenkung der Ratsche

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `tests/helpers/katalog_verarbeitung_scan.py` (`scanne_frontend`) | Testwerkzeug | liefert die Funde je Datei, Nachweis der Absenkung |
| `tests/unit/ein_katalog_ausnahmen.json` | Ausnahmeliste | `hoechststand` und Einträge werden gesenkt (nur schrumpfen) |
| `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` | Ratsche-Test | `HOECHSTSTAND` wird gesenkt |
| `GET /api/templates` | API | liefert die Vorlagen der Konto-Seite, ersetzt den Fallback |
| ADR-0127 | Architektur | Frontend bezieht Metrik-Wissen nur aus dem Katalog; Liste nur schrumpfen |

## Implementation Details

### Befund je Symbol (per Grep über `frontend/`, `tests/`, `e2e/` geprüft)

| Symbol | Datei | Produktnutzer | Entscheidung |
|---|---|---|---|
| `wmoToWIconKind` | `lib/utils/weatherUtils.ts` | keiner (nur `weatherUtils.test.ts`); `WIconKind` und `degToCardinal` bleiben, `WIconKind` wird von `WIcon.svelte`/`AlertRow.svelte` importiert | löschen |
| `weatherSummary` | `routes/_home/cockpitHelpers.ts` | keiner (nur eine Zeile in `risiko_eine_quelle_3774.test.ts`) | löschen; Import `StageWeatherResult` entfällt, falls sonst ungenutzt |
| `ForecastDataPoint` | `lib/types.ts` | keiner; einziger Verweis `ForecastResponse.data`, und `ForecastResponse`/`ForecastMeta` haben im Frontend ebenfalls keinen Nutzer | alle drei löschen; `ThunderLevel` bleibt (`thunderScaleLocalCopyGuard.test.ts` verweist darauf) |
| `FALLBACK_TEMPLATES` | `routes/account/+page.server.ts` | einziger Nutzer ist die eigene Zeile `Array.isArray(apiTemplates) ? apiTemplates : FALLBACK_TEMPLATES` | löschen; ohne API-Antwort leere Liste (die Seite zeigt dann den vorhandenen Text `konto.templates.keine`) |
| `INDICATOR_MAP`, `indicatorCapable`, `buildPresetSummary`/`PresetSummary` | `trip-detail/metricsEditor.ts` | keiner (nur `metricsEditor.test.ts`; `buildPresetSummary` hängt an `indicatorCapable`) | löschen |
| `CATEGORY_LABELS` | `metricsEditor.ts` | keiner (nur `issue_392_category_labels.test.ts`) | löschen |
| `METRIC_PRIORITY`, `PRIMARY_SLOTS`, `autoAssign`, `computeInitialBuckets`, `nachTripRang` | `metricsEditor.ts` | keiner (`computeInitialBuckets` hat nur Testnutzer, ruft `autoAssign`; `autoAssign` braucht `METRIC_PRIORITY`) | als Abhängigkeitskette löschen |

### Ausdrücklich NICHT in Scheibe A (bleibt, hat Produktnutzer oder ist nicht scanner-relevant)

- `DERIVED_METRIC_RULES` (lebendig: `ampelModell.ts`, `ampelSchreiben.ts`, `wetterZustand.ts`) und die zugehörigen `deriveMissingChildMetrics`/`moveWithDerivedChildren`: Scheibe B.
- `CATEGORY_ORDER` samt `selectTableColumns` (lebendig: `tripActiveMetricNames.ts` über `HubOverview.svelte`), `CHANNEL_COL_BUDGET` (lebendig: `ltChannels.ts`), Typen `MetricCatalog`/`MetricEntry` (`HubOverview.svelte`, `TripTabs.svelte`): Scheibe B. `CATEGORY_ORDER` bleibt damit als Fund stehen.
- Übrige, nur testgenutzte Bucket-Editor-Funktionen ohne Scanner-Fund (`buildDirtySnapshot`, `isDirty`, `countActiveInCategory`, `bucketsToColumns`, `move`, `channelOverflow`, `buildWeatherConfigMetrics`, `diffHighlight`, `buildBucketSummary`, `allCatalogIds`): kein Fund, daher keine Pflicht; ein späteres Aufräumen ist ein eigenes Issue.
- `WIcon.svelte`, `AlertRow.svelte`, `_design-system`, `corridorEditorState.ts` (Scheibe C); `DEFAULT_DAILY_SUMMARY_METRICS`, `GRUPPEN_FOLGE`, `HINWEIS_IDS` (Scheibe B).

### Erwartete Wirkung auf die Ratsche (aus `ein_katalog_ausnahmen.json`)

| Datei | Art | vorher | nachher |
|---|---|---|---|
| `lib/utils/weatherUtils.ts` | FRONTEND_SCHWELLE | 2 | 0 (Eintrag entfällt) |
| `routes/_home/cockpitHelpers.ts` | FRONTEND_SCHWELLE | 1 | 0 (Eintrag entfällt) |
| `lib/types.ts` | FRONTEND_LISTE | 1 | 0 (Eintrag entfällt) |
| `routes/account/+page.server.ts` | FRONTEND_LISTE | 7 | 0 (Eintrag entfällt) |
| `trip-detail/metricsEditor.ts` | FRONTEND_LISTE | 10 | 7 (INDICATOR_MAP, CATEGORY_LABELS, METRIC_PRIORITY weg; CATEGORY_ORDER + 6x DERIVED_METRIC_RULES bleiben) |

Summe -14: `hoechststand` und `HOECHSTSTAND` von 71 auf **57**. Die Zahl ist aus den Eintragszahlen hergeleitet; maßgeblich ist der Lauf von `scanne_frontend`/`--schreibe-ausnahmen` nach der Löschung (`hoechststand` = Summe der Einträge). Weicht er ab, gilt der Scan, und die Abweichung wird im Issue begründet.

### Teilschritte (Größengrenze)

- **A1** (4 App-Dateien, ca. -95 Zeilen): `weatherUtils.ts`, `cockpitHelpers.ts`, `types.ts`, `account/+page.server.ts` + zugehörige Tests. Absenkung 71 auf 64.
- **A2** (1 App-Datei, ca. -190 Zeilen): `metricsEditor.ts` + zugehörige Tests. Absenkung 64 auf 57.
- Beide Teilschritte laufen im selben Workflow nacheinander, je eigener Commit, je grüne Ratsche. Alle Löschzeilen zählen mit; keiner überschreitet 5 Dateien / 250 Zeilen.

### Tests, die angepasst oder gelöscht werden

- `frontend/src/lib/utils/weatherUtils.test.ts`: Tests zu `wmoToWIconKind` entfernen (Datei löschen, wenn nichts übrig bleibt; `degToCardinal` hier nicht getestet).
- `frontend/src/lib/__tests__/risiko_eine_quelle_3774.test.ts`: Zeile `cockpit.weatherSummary(null)` entfernen, übrige Aussagen bleiben.
- `frontend/src/lib/components/trip-detail/metricsEditor.test.ts`: Abschnitte zu `INDICATOR_MAP`, `indicatorCapable`, `buildPresetSummary`, `autoAssign`, `computeInitialBuckets`, `METRIC_PRIORITY` entfernen; Abschnitte zu den bleibenden Funktionen unverändert.
- `frontend/src/lib/components/trip-detail/issue_392_category_labels.test.ts`: löschen (prüft nur `CATEGORY_LABELS`).
- `frontend/src/lib/components/trip-detail/bug_2454_wirkort_verdrahtung.test.ts`: prüft `computeInitialBuckets`; löschen, sofern nach dem Entfernen kein Test übrig ist, der noch ein lebendes Verhalten belegt (sonst nur die betroffenen Fälle entfernen).
- `frontend/src/lib/i18n/__tests__/hardcode_scan.ts` und `.../weather-metrics-tab/__tests__/f5KatalogAnker.ts`: nur Kommentare verweisen auf gelöschte Symbole; Kommentare nachziehen, Verhalten unverändert.
- `frontend/src/lib/__tests__/trip_pfad_altfeld_loeschnachweis_3297.test.ts`: bleibt unverändert grün (`metricsEditor.ts` steht weiter in `ERHALTEN_3383`; der Eintrag `edit/weatherSummary.ts` ist eine andere, längst gelöschte Datei). Nach der Löschung prüfen, nicht anfassen.
- `tests/tdd/test_einstellung_gleich_mail_editor_standard.py` und `tests/fixtures/einstellung_gleich_mail/*.json`: erwähnen `computeInitialBuckets`/`autoAssign` nur in Text; prüfen, dass kein Lauf die Funktion aufruft.
- Neu (Konto-Seite): ein Test in `frontend/src/routes/account/__tests__/` mit dem Muster aus `premium_sms_link_code_load.test.ts`, siehe AC-4.
- `tests/unit/ein_katalog_ausnahmen.json`, `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`: gesenkt wie oben.

## Expected Behavior

- **Input:** Frontend-Stand von #4020 mit Ausnahmeliste 71.
- **Output:** Fünf Dateien ohne die toten Symbole; Scanner meldet in den vier Dateien `weatherUtils.ts`, `cockpitHelpers.ts`, `types.ts`, `account/+page.server.ts` 0 Funde und in `metricsEditor.ts` 7 (nur noch die lebenden Symbole); Ausnahmeliste und Höchststand 57.
- **Side effects:** Für Nutzer keine Änderung. Einzige Verhaltensänderung: Antwortet `/api/templates` nicht, zeigt die Konto-Seite statt sieben fest eingebauter Vorlagen die leere Liste mit Hinweistext (ADR-0127: kein zweiter Datenbestand im Frontend). Keine neuen Abhängigkeiten, keine Info.plist/Speicher-Schlüssel.

## Acceptance Criteria

- **AC-1:** Given die Löschung ist umgesetzt / When `scanne_frontend` über `frontend/src` läuft / Then meldet er für `weatherUtils.ts`, `cockpitHelpers.ts`, `types.ts` und `account/+page.server.ts` 0 Funde und für `metricsEditor.ts` genau die 7 Funde der lebenden Symbole (`CATEGORY_ORDER`, sechs Regeln aus `DERIVED_METRIC_RULES`).
  - Test: Scanner-Lauf je Datei; die Ratsche-Tests belegen die Zahlen.

- **AC-2:** Given Ausnahmeliste und Test-Konstante sind gesenkt / When `test_ein_katalog_eine_verarbeitung_ratsche.py` läuft / Then ist er grün, `hoechststand` in `ein_katalog_ausnahmen.json` und `HOECHSTSTAND` im Test sind gleich der Summe der Einträge (erwartet 57, vorher 71) und keine Datei hat mehr Einträge als auf `origin/main`.
  - Test: Ratsche-Test (Regeln a-e) grün; Lauf von `--schreibe-ausnahmen` ändert die Datei nicht mehr.

- **AC-3:** Given die toten Symbole sind gelöscht / When die Frontend-Tests (`node --test` der betroffenen Dateien, danach die volle Frontend-Testsuite) und `svelte-check` laufen / Then sind alle grün, und kein Test oder Produktcode importiert eines der gelöschten Symbole (`wmoToWIconKind`, `weatherSummary`, `ForecastDataPoint`, `ForecastMeta`, `ForecastResponse`, `FALLBACK_TEMPLATES`, `INDICATOR_MAP`, `indicatorCapable`, `buildPresetSummary`, `CATEGORY_LABELS`, `METRIC_PRIORITY`, `autoAssign`, `computeInitialBuckets`).
  - Test: Lauf der Frontend-Suite und von `svelte-check` (Übersetzungsfehler durch fehlende Importe würden sofort rot).

- **AC-4:** Given der Nutzer ruft die Konto-Seite auf / When `/api/templates` eine Liste von Vorlagen liefert / Then zeigt die Seite genau diese Vorlagen aus der API; When `/api/templates` einen Fehler liefert oder nicht antwortet / Then ist die Vorlagenliste leer und die Seite zeigt den Hinweis „Keine Vorlagen vorhanden" (Katalogtext `konto.templates.keine`) statt eingebauter Vorlagen.
  - Test: Server-Load-Test der Konto-Seite mit gestubbter API (Antwort mit zwei Vorlagen, Antwort 500, Netzfehler); danach auf Staging die Konto-Seite öffnen und die Vorlagenkarte mit den echten API-Vorlagen vergleichen.

- **AC-5:** Given Scheibe A ist ausgeliefert / When Trip-Hub (Wetter-Zusammenfassung, Metrik-Namen), Wetter-Reiter (Ampel mit Kind-Metriken), Layout-Reiter (Telegram-Spaltenbudget 7) und Startseite im Browser benutzt werden / Then verhalten sie sich unverändert zu vorher.
  - Test: bestehende Tests `tripActiveMetricNames*`, `ltChannels*`, `kindmetriken_ableitung_und_mitnahme`, `ac26_einstellung_gleich_ausgabe`, `f007_trip_leere_auswahl`, `issue_610_signal_removal_red`, `issue_587_*` bleiben unverändert grün; E2E-Verifikation auf Staging öffnet Trip-Detail und Konto-Seite.

## Scope

In Scheibe A (zwei Teilschritte A1/A2): `frontend/src/lib/utils/weatherUtils.ts`, `frontend/src/routes/_home/cockpitHelpers.ts`, `frontend/src/lib/types.ts`, `frontend/src/routes/account/+page.server.ts` (A1), `frontend/src/lib/components/trip-detail/metricsEditor.ts` (A2), `tests/unit/ein_katalog_ausnahmen.json`, `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` sowie die unter „Tests, die angepasst oder gelöscht werden“ genannten Tests. Nicht in Scope: Scheibe B (Katalogfelder) und Scheibe C (Darstellung/Demo).

## Definition of Done

- Scanner meldet die in AC-1 genannten Zahlen, Ratsche auf 57 gesenkt (AC-2).
- Frontend-Suite, `svelte-check`, Ratsche-Test und der neue Konto-Seiten-Test grün; Build grün.
- E2E-Verifikation auf Staging (Trip-Detail, Konto-Seite) bestanden, Deploy mit Selftest Exit 0.
- Issue #4020 bleibt offen mit Hinweis auf Scheiben B und C; Doku/Ausnahmeliste aktualisiert.

## Test Plan

- Automatisiert: Ratsche-Test (`tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`), Scanner-Lauf, betroffene und volle Frontend-Tests, `svelte-check`, neuer Server-Load-Test der Konto-Seite (API liefert / 500 / Netzfehler), jeweils vorher rot (Höchststand 57 gegen Ist 71; Load-Test ohne Fallback-Entfernung).
- Nach Push: `/e2e-verify` gegen Staging (Trip-Detail, Konto-Seite) mit zwei verschiedenen Nutzern für die Konto-Seite.

## Known Limitations

- Scheibe A senkt die Ausnahmeliste nur um 14 von 35 Frontend-Funden; `FRONTEND_LISTE`/`VERZWEIGUNG`/`SCHWELLE` erreichen erst nach Scheibe B und C null. #4020 bleibt bis dahin offen.
- Nicht scanner-relevante, nur testgenutzte Bucket-Editor-Funktionen in `metricsEditor.ts` bleiben stehen (siehe oben).
- Der Scanner konnte beim Schreiben der Spec nicht ausgeführt werden; die Fundzahlen stammen aus Eintragszahlen und Quellcode-Lesung und werden im Entwicklungslauf mit `scanne_frontend` bestätigt.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue; folgt ADR-0127 (Nr. 3/4, Liste nur schrumpfen).
- **Rationale:** Es wird nur toter Code entfernt und die Ratsche nachgezogen; keine Entscheidungsfläche ändert sich. Alternative „Scanner-Muster lockern" ist durch ADR-0127 verboten; Alternative „alles in einem Zug" sprengt die Größengrenze.

## Changelog

- 2026-12-27: Initial spec created (Scheibe A von #4020, Teilschritte A1/A2)
