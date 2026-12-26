---
entity_id: feat_3829_winner_score_entfernen
type: module
created: 2026-12-26
updated: 2026-12-26
status: draft
version: "1.0"
workflow: feat-3829-wirkungslose-felder
tags: [rueckbau, aufraeumen, epic-3260, scheibe-a]
supersedes: []
---

# Wirkungslose Reste, Scheibe A: `winner`/`score` und `comparison_scoring` entfernen

## Approval

- [ ] Approved

## Purpose

`GET /api/compare` liefert je Ort ein `score` und oben ein `winner`, die seit der Umstellung auf konfigurierte Ortsreihenfolge (#1110/#1359) nichts mehr steuern: kein Kanal, kein Renderer, kein Frontend liest sie. Diese Scheibe (Issue #3829, Teil von #3260 Schritt 6) entfernt beide Antwortfelder, die Rechenstellen in Engine und Modell sowie das tote Modul `src/services/comparison_scoring.py`. Für Nutzer ändert sich in keinem der vier Kanäle etwas Sichtbares.

## Source

- **File:** `api/routers/compare.py`, `src/services/comparison_engine.py`, `src/app/user.py`, `src/services/comparison_scoring.py`
- **Identifier:** `calculate_score`, `LocationResult.score`, `ComparisonResult.winner`, Antwortfelder `locations[].score` und `winner`

> **Schicht-Hinweis:** Hauptlast im Python-Core (`api/`, `src/services/`, `src/app/`). Frontend nur die tote Komponente `ScoreToggle.svelte` und der unbenutzte Typ `CompareRow.score`. **Go unberührt** (`"winner"` in `internal/handler/compare_preset_send_test.go` ist die Fake-Antwort einer anderen Route). **Keine Persistenz, kein Datenlauf.**

> **Querschnitts-Prüfpunkte:**
> - **Trip/Ortsvergleich-Teilung:** Es entsteht nichts Neues; entfernt wird ein Compare-eigener, toter Pfad. Keine Pendant-Frage.
> - **Mandantentrennung:** Der Endpoint ist nutzerbezogen (`user_id` aus Auth-Kontext, nie `"default"`); AC-1 prüft mit zwei verschiedenen Nutzern.
> - **Kanäle:** E-Mail (HTML/Text), Telegram, SMS und Premium-SMS bleiben zeichengleich (AC-2). Die Ortsreihenfolge ist die konfigurierte, nicht score-sortiert (`comparison_engine.py` um Zeile 522, #1359); `score` floss in keinen Kanal.

## Estimated Scope

- **LoC App-Code (ohne Modul):** ca. −55 / +5 in ca. 8 Dateien (Python 5, Frontend 3, Docstring-/Kommentar-Anpassungen je 1 Zeile).
- **Ersatzlose Löschung `src/services/comparison_scoring.py`:** −276 Zeilen, eine Datei. Sie wird separat ausgewiesen: Die Grenze (4–5 Dateien, ±250 Zeilen) dient der Prüfbarkeit, und die Löschung eines Moduls ohne Aufrufer ist trivial prüfbar (kein Verhalten zu verstehen, nur „kein Importeur mehr“ zu belegen). Begründung stammt aus der Analyse (Variante II, Entscheidung Tech Lead 2026-12-26).
- **Tests:** Anpassung/Löschung von 5 Testdateien, 1 Wächter erweitert, neue Tests für AC-1 und AC-2.
- **Effort:** medium (Risiko LOW: Beleg 0 Aufrufe, Kanalgleichheit per Golden-Test).

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `api/routers/compare.py` | MODIFY | Antwortfelder `locations[].score` (um Z. 154) und `winner` (um Z. 191–196) entfernen |
| `src/services/comparison_engine.py` | MODIFY | Import `calculate_score` (Z. 21), Aufrufe (um Z. 451, 692), `LocationResult(score=…)` (um Z. 476), Defaults `result["score"] = 0` (um Z. 558, 696), Kommentar Z. 524 entfernen/anpassen |
| `src/app/user.py` | MODIFY | `LocationResult.score` (Z. 127) und Eigenschaft `ComparisonResult.winner` (Z. 196) entfernen; alle Nutzer per Grep prüfen |
| `src/services/validator_render_service.py` | MODIFY | Konstruktion `LocationResult(score=85, …)` (um Z. 480) ohne `score` |
| `src/services/comparison_scoring.py` | DELETE | Modul (276 Z.) mit `calculate_score`, `_score_wintersport`, `_score_wandern`, `_score_allgemein` |
| `src/app/profile.py`, `src/app/ampel.py` | MODIFY | Verweis auf `calculate_score` in Docstring (Z. 18) und Kommentar (Z. 197) streichen |
| `tests/unit/ein_katalog_ausnahmen.json` | MODIFY | Eintrag `src/services/comparison_scoring.py` entfernen (Ratsche darf nur schrumpfen, P3); vorher frischen `origin/main` holen (parallel #3825/#4015) |
| `frontend/src/lib/components/molecules/ScoreToggle.svelte` | DELETE | nur exportiert, nirgends benutzt |
| `frontend/src/lib/components/molecules/index.ts` | MODIFY | Export `ScoreToggle` entfernen (samt zugehörigem Test-Abschnitt in `issue_578_molecules_organisms.test.ts`, Wächterliste `bausteine_waechter_regeln.ts` angleichen) |
| `frontend/src/lib/types.ts` | MODIFY | `CompareRow.score` (um Z. 516) entfernen |
| `docs/reference/api_contract.md` | MODIFY | Abschnitt um Z. 6140 (veraltete Beschreibung `winner`/`score`) nachziehen; falls eine OpenAPI-Beschreibung die Felder führt, ebenfalls |
| `tests/test_altfeld_namen_sperre.py` | MODIFY | `calculate_score` (und Modulname `comparison_scoring`) als gesperrte Funktions-/Modulnamen aufnehmen (nur eindeutige Namen, siehe Implementation Details) |
| `tests/tdd/test_sport_aware_scoring.py`, `tests/tdd/test_issue_366_sunny_fraction.py` | DELETE/MODIFY | prüfen nur `calculate_score`; entfallen (nicht still: je gelöschter Funktion zugeordnet). Teile, die Sonnenanteil-Daten außerhalb des Scores prüfen, bleiben |
| `tests/unit/test_2796_orte_vorlage_statt_profil.py`, `tests/refactor/test_epic_129a_1_module_structure.py`, `tests/test_success_status_guard.py` (um Z. 979) | MODIFY | Bezüge auf `calculate_score`/Modul/`score` entfernen, übrige Prüfungen bleiben |
| `tests/tdd/test_feat_3829_winner_score_entfernt.py` | CREATE | neue Tests AC-1, AC-2, AC-3 |

Die Dateiliste ist aus dem Kontextdokument übernommen und per Grep gegengeprüft; weitere Treffer in `tests/tdd/test_3818_doku_abgeloeste_regeln.py`, `test_briefings_send_endpoint.py`, `test_issue_1046_…`, `test_issue_732_…` sind in der Umsetzung zu prüfen (vermutlich nur Textstellen/Fremdbegriff `winner`) und nur anzupassen, wenn sie das Entfernte voraussetzen. `claude-code-handoff/current/jsx/molecules.jsx` ist Entwurfsmaterial und bleibt.

### Nicht in dieser Spec

- `top_ort_letzter_versand` (#4022) und `sms_threshold` (#4023): gespeicherte Felder, brauchen Code-Entfernung plus Datenlauf mit Sicherung; eigene Scheiben B1/B2 (Variante II der Analyse).
- Kein Go-Code, keine Daten-Dateien, keine Migration.
- `winner`-Namen in `sms_trip.py` (lokale Variable der Niederschlagsart) und Kommentare zu „Gewinner“ in `thunder_scale.py`/`metric_format.py` sind fachfremd und bleiben.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `docs/context/feat-3829-wirkungslose-felder.md` | Analyse | Fundstellen, Messwerte, Entscheidung Variante II |
| `feat_3277_altfelder_entfernen` | Spec | Vorbild (Code-Rückbau + Feldnamen-Wächter) |
| `feat_3260_s6c_tote_reste_sperrliste` | Spec | Abgrenzung (#3819, bereits geschlossen) |
| `tests/tdd/test_3237_golden_vier_kanaele.py` | Test | Nachweis zeichengleicher Ausgabe der vier Kanäle |
| `tests/test_altfeld_namen_sperre.py` | Wächter | hält die Namen draußen |
| `tests/unit/ein_katalog_ausnahmen.json` | Ratsche | Liste darf nur schrumpfen (P3) |
| Issues #1110, #1359 | Issues | konfigurierte Ortsreihenfolge statt Score-Sort |
| Issues #4022, #4023, #3825, #4015 | Issues | Abgrenzung / parallele Arbeit an der Ratschen-Datei |

## Implementation Details

**Schritt 1, Antwort und Modell:** `api/routers/compare.py` baut `locations[]` ohne `score` und die Antwort ohne `winner`. `LocationResult.score` und `ComparisonResult.winner` entfallen; vorher Grep über `src`, `api`, `tests`, `scripts`, `.claude/hooks` auf alle Leser (laut Analyse keiner außer dem Router). `validator_render_service.py` baut sein Beispiel-`LocationResult` ohne `score`.

**Schritt 2, Engine:** `comparison_engine.py` verliert Import, Berechnung und die Zuweisungen `result["score"]`. Der dict-Pfad (um Z. 558, 692, 696) liefert danach schlicht kein `score`-Schlüssel mehr; kein Leser fragt ihn ab (belegt durch Grep, abgesichert durch AC-3 und den Golden-Test).

**Schritt 3, Modul löschen:** `comparison_scoring.py` entfernen, danach Grep auf `comparison_scoring` und `calculate_score` im gesamten Repo ohne `docs/`-Historie: null Treffer außer dem Wächter. Ratschen-Eintrag in `ein_katalog_ausnahmen.json` nur löschen (Liste schrumpft von N auf N−1, nie wachsen).

**Schritt 4, Docstrings:** `profile.py:18` und `ampel.py:197` verweisen nicht mehr auf die gelöschte Funktion.

**Schritt 5, Frontend:** `ScoreToggle.svelte` und Export löschen, `CompareRow.score` aus `types.ts`; `npm run check` (svelte-check) und Frontend-Tests bleiben grün. Es gibt keinen Frontend-Aufrufer von `GET /api/compare` (Analyse).

**Schritt 6, Vertrag:** `api_contract.md` beschreibt die Antwort von `GET /api/compare` ohne `winner` und `score` und vermerkt die Entfernung (#3829). Falls ein OpenAPI-Schema die Felder führt, wird es mit nachgezogen.

**Schritt 7, Wächter:** `tests/test_altfeld_namen_sperre.py` erhält zusätzlich eine kleine Tabelle gesperrter Funktions-/Modulnamen (`calculate_score`, `comparison_scoring`), geprüft per AST-Import/Aufruf-Suche und Textsuche in `src`, `api`, `scripts`, `.claude/hooks`. Die generischen Wörter `score` und `winner` kommen **nicht** hinein: `winner` ist in `sms_trip.py` eine unabhängige lokale Variable, `score` ist Alltagsname; sie würden Fehltreffer erzeugen. Dass diese Felder aus der Antwort fehlen, belegt stattdessen der Verhaltenstest (AC-1). Selbstnachweis mit synthetischem Quelltext (Verstoß wird erkannt).

**Schritt 8, Tests:** `calculate_score`-Tests entfallen zusammen mit der Funktion (Zuordnung je gelöschter Funktion in der Validierung); Tests, die mehr prüfen (Modulstruktur, Orte-Vorlage, Erfolgsstatus-Wächter), werden angepasst statt gelöscht.

## Expected Behavior

- **Input:** `GET /api/compare` mit gültigem Auth-Kontext und Orten; Briefing-Erzeugung für alle vier Kanäle.
- **Output:** Antwort enthält `locations[]` ohne `score` und kein `winner`; alle übrigen Felder unverändert. Briefings in E-Mail, Telegram, SMS und Premium-SMS sind zeichengleich zum Stand vorher.
- **Side effects:** keine; es werden keine Dateien der Nutzer verändert. Externe Aufrufer des Endpunkts: 0 in Prod-nginx 12.–26.12.2026 (23 478 Gregor-Anfragen, genutzt nur `/api/compare/presets*` und `/api/compare/metrics`).

## Acceptance Criteria

- **AC-1:** Given zwei verschiedene Nutzer mit je eigenen Orten / When jeder `GET /api/compare` mit seiner Anmeldung aufruft / Then enthält die Antwort jedes Nutzers kein Feld `winner` und kein `score` an den Orten, und jede Antwort zeigt nur die Orte des eigenen Nutzers.
  - Test: Antwort per FastAPI-TestClient mit zwei Nutzer-Kontexten abfragen und die JSON-Schlüssel prüfen; Nutzerisolation (nie `"default"`) mitprüfen, ohne Mock.

- **AC-2:** Given ein Trip und ein Ortsvergleich mit fester Ortsreihenfolge / When das Briefing in E-Mail (HTML und Text), Telegram, SMS und Premium-SMS erzeugt wird / Then ist die Ausgabe jedes Kanals zeichengleich zum Stand vor dem Rückbau und die Orte stehen in der konfigurierten Reihenfolge.
  - Test: `tests/tdd/test_3237_golden_vier_kanaele.py` läuft mit unverändertem Erwartungswert grün; Ortsreihenfolge-Test mit Orten, deren frühere Scores gegen die konfigurierte Reihenfolge laufen würden.

- **AC-3:** Given das Ergebnis der Vergleichs-Engine für Orte mit vollständigen und mit fehlenden Wetterdaten / When sie berechnet wird / Then tragen weder das Ergebnisobjekt noch die Ergebnis-Dicts ein `score`, und `ComparisonResult` bietet kein `winner` mehr.
  - Test: Engine mit echten Beispieldaten aufrufen (Normal- und Fehlerpfad), Abwesenheit von `score`/`winner` prüfen; kein Mock.

- **AC-4:** Given das Repo nach dem Rückbau / When nach `src/services/comparison_scoring.py` und Importen von `calculate_score` gesucht wird / Then existiert das Modul nicht mehr, kein Produktionscode importiert oder ruft die Funktion, und der Feldnamen-Wächter hält die Namen draußen (Selbstnachweis erkennt einen synthetischen Verstoß).
  - Test: `tests/test_altfeld_namen_sperre.py` grün auf dem Repo; Selbstnachweis mit synthetischem Quelltext (`# doc-compliance-test`).

- **AC-5:** Given die Ratschenliste `tests/unit/ein_katalog_ausnahmen.json` / When der Katalog-Ratschentest läuft / Then ist der Eintrag für `comparison_scoring.py` verschwunden, die Liste ist kürzer als vorher, und kein neuer Eintrag ist hinzugekommen.
  - Test: Ratschentest für die Katalog-Ausnahmen grün; Vergleich der Liste gegen `origin/main` (nur Entfernungen).

- **AC-6:** Given das Frontend nach dem Rückbau / When es gebaut, typgeprüft und getestet wird / Then gibt es `ScoreToggle` und `CompareRow.score` nicht mehr und `svelte-check` sowie die Frontend-Tests laufen ohne Fehler.
  - Test: `svelte-check` und die betroffenen Frontend-Testdateien (`issue_578_molecules_organisms.test.ts`, Wächter der Bausteine) laufen grün.

- **AC-7:** Given der Vertrag `docs/reference/api_contract.md` / When ein Entwickler die Antwort von `GET /api/compare` nachliest / Then nennt der Vertrag weder `winner` noch `score` als Antwortfelder und vermerkt die Entfernung unter #3829.
  - Test: Vertragsprüfung per bestehendem Doku-Wächter (`# doc-compliance-test`); Verhalten selbst ist durch AC-1 belegt.

- **AC-8:** Given die Kern-Schicht der betroffenen Testdateien / When sie einzeln benannt läuft / Then ist sie grün, und jeder entfallene Test gehört zu einer gelöschten Funktion (`calculate_score` und ihre Hilfen).
  - Test: Kernlauf der angepassten Dateien (Python einzeln benannt, `go test ./internal/...` unverändert grün); Diffstatistik weist gelöschte Tests der gelöschten Funktion zu.

## Definition of Done

- AC-1 bis AC-8 durch Kern-Tests ohne Mock grün; Zwei-Nutzer-Test für `GET /api/compare` grün.
- Golden-Vier-Kanal-Test (Mail HTML/Text, Telegram, SMS, Premium-SMS) für den Ortsvergleich zeichengleich.
- Feldnamen-Wächter samt Selbstnachweis grün; Ratschenliste nur geschrumpft.
- Frontend: `svelte-check` und Frontend-Tests grün ohne `ScoreToggle` und `CompareRow.score`.
- Staging: Orte-Mail über `email_spec_validator.py` ohne SOLL-Verletzung.
- Live auf Produktion, Selftest Exit 0. Keine Änderung an Gate-Konfiguration.

## Test Plan

### Automated Tests (TDD RED)

- [ ] Test 1: GIVEN zwei Nutzer mit Orten WHEN `GET /api/compare` THEN keine Felder `winner`/`score`, nur eigene Orte (AC-1; rot vor dem Rückbau, weil beide Felder heute geliefert werden)
- [ ] Test 2: GIVEN Trip und Ortsvergleich WHEN vier Kanäle rendern THEN zeichengleich, Reihenfolge konfiguriert (AC-2)
- [ ] Test 3: GIVEN Engine mit Normal- und Fehlerdaten WHEN berechnet THEN kein `score`/`winner` (AC-3; rot vorher)
- [ ] Test 4: GIVEN Repo WHEN Wächter läuft THEN Modul weg, Namen draußen, Selbstnachweis (AC-4; rot, solange Modul existiert)
- [ ] Test 5: GIVEN Ratschenliste WHEN Ratschentest THEN Eintrag weg, Liste nur geschrumpft (AC-5)
- [ ] Test 6: GIVEN Frontend WHEN `svelte-check` und Frontend-Tests THEN grün ohne `ScoreToggle`/`score` (AC-6)
- [ ] Test 7: GIVEN Vertrag WHEN Doku-Wächter THEN ohne `winner`/`score` (AC-7)
- [ ] Test 8: GIVEN angepasste Altdateien WHEN Kernlauf THEN grün, nur Tests gelöschter Funktion entfallen (AC-8)

Test-Politik: Kern-Schicht deterministisch ohne Netz, kein Mock-Theater, echte Daten und Dateien; Dateiinhalt-Checks nur für Wächter und Vertrag (`# doc-compliance-test`). Live-Prüfung läuft in `/e2e-verify` gegen Staging (Mail-Validatoren, Selbstnachweis).

## Known Limitations

- Ein unbekannter externer Aufrufer von `GET /api/compare` verlöre `winner`/`score`. Gegenbeleg: 0 Aufrufe im Prod-nginx-Protokoll 14 Tage lang; die Route lebt weiter und ist gebremst.
- `top_ort_letzter_versand` und `sms_threshold` bleiben gespeichert, bis die Scheiben B1/B2 (#4022, #4023) mit Datenlauf umgesetzt sind.
- Parallele Änderungen an `api_contract.md`, `types.ts` (#3941) und `ein_katalog_ausnahmen.json` (#3825/#4015): vor dem Ändern frischen `origin/main` holen, Eintrag nur entfernen.

## Alternative

Variante I der Analyse: alle drei Reste in einem Zug mit einem gemeinsamen Datenlauf. Sie gälte, wenn ein ADR die Dateigrenze für reine Rückbauten aufhöbe; verworfen, weil Scheibe B die Grenze reißt und der Zwischenzustand „Code weg, Daten noch da“ entstünde. Diese Scheibe ist als einzige ohne Persistenz in sich abgeschlossen.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue
- **Rationale:** Der Rückbau vollzieht die Entscheidung #1110/#1359 (konfigurierte Reihenfolge statt Score-Sort) und den Renderer-Stand („kein Score/Winner mehr“) im restlichen Code nach. Er kippt keine frühere Entscheidung; die Wahl der Scheiben (Variante II) ist eine Umsetzungsentscheidung des Tech Leads, kein Architekturwechsel.

## Changelog

- 2026-12-26: Initial spec created (Issue #3829, Scheibe A; Teil von #3260 Schritt 6).
