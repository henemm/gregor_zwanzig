---
entity_id: ausnahmeliste_frontend_scheibe_b2
type: refactor
created: 2026-12-27
updated: 2026-12-27
status: implemented
workflow: ausnahmeliste-frontend-scheibe-b2
supersedes: []
version: "1.0"
tags: [adr-0127, ratsche, frontend, katalog, issue-4020, issue-3825, issue-3260]
---

# Ausnahmeliste Frontend, Scheibe B2: Ableitungsregeln der Kind-Metriken aus der API (#4020)

## Approval

- [ ] Approved

## Purpose

`DERIVED_METRIC_RULES` in `metricsEditor.ts` ist eine Frontend-Kopie der Katalog-Tabelle `metric_catalog.ABGELEITETE_GROESSEN` (sechs Kind→Elter-Paare, z. B. Nacht-Tiefstwert → Temperatur). Sie verursacht 6 der 17 Funde der Ausnahmeliste (ADR-0127 Nr. 3: Frontend bezieht Metrik-Wissen ausschließlich über die API). Scheibe B2 lässt `GET /api/metrics` die Beziehung je Kind-Metrik liefern, das Frontend liest sie von dort, und die Konstante entfällt samt zwei toten Ableitungsfunktionen. Ausnahmeliste und Höchststand sinken von 17 auf 11; der Rest ist Scheibe C. #4020 bleibt bis nach Scheibe C offen.

## Source

- **File:** `frontend/src/lib/components/trip-detail/metricsEditor.ts`, `frontend/src/lib/components/shared/wetter-tab/ampelModell.ts`, `.../ampelSchreiben.ts`, `.../wetterZustand.ts`, `api/routers/config.py`, `src/app/metric_catalog.py`
- **Identifier:** `DERIVED_METRIC_RULES` (Leser `mitAbgeleiteten`, `auswahlMitAbgeleiteten`/`AUSWAHL_ABLEITUNG`, `kinderAusdruecklich`, `mitgelaufeneKinder`/`ABWAHL_MIT_KINDERN`, `BASIS_IM_KONTEXT.route`), tot: `deriveMissingChildMetrics`, `moveWithDerivedChildren`

> **Schicht:** Frontend (SvelteKit) plus ein additives Feld in der Python-API `GET /api/metrics` (Go reicht ungeprüft durch, kein DTO) und die Ratsche-Dateien. Kein Go-Code, kein Datenmodell-Wechsel, kein gespeichertes Feld ändert sich.
>
> **Querschnitt:** Trip/Ortsvergleich: der Reiter Wetter ist bereits geteilt; es entsteht kein neuer Baustein. Der Vergleich leitet weiterhin keine Kinder ab (Verhalten unverändert). Mandantentrennung: der Katalog ist nutzerunabhängig, keine Nutzerdaten bewegt, kein Zwei-Nutzer-Test nötig. Kanäle: E-Mail/Telegram/SMS/Premium-SMS-Inhalt unberührt (Python-Ableitung `_append_derived_metrics` bleibt unverändert, hier wird nur das Frontend-Spiegelbild ersetzt).

## Estimated Scope

- **LoC:** App-Code ca. +60/-70 (netto Löschung inkl. der toten Funktionen), Testcode ca. +80/-120 (das Testfile der toten Funktionen entfällt)
- **Files:** 6 App-Dateien (+ `docs/reference/api_contract.md`), 2 Ratsche-Dateien, Testdateien
- **Effort:** medium. Die Dateizahl überschreitet die Richtgröße leicht; der Schnitt ist nicht teilbar, weil Feld und Leser zusammen geändert werden müssen, sonst entsteht ein Zwischenstand mit zwei Quellen. Die Zeilenbilanz ist negativ.

## Scope

In Scheibe B2: die Konstante und alle ihre Leser, das neue API-Feld, Vertragsdoku, Ratsche 17 → 11, angepasste Tests (siehe unten). Nicht in Scope: Scheibe C (`AlertRow` 2, `corridorEditorState` 4, `WIcon` 2, `_design-system` 3), jede Änderung der Python-Ableitung selbst, der Katalog-Tabelle oder der gespeicherten Trip-Daten.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `metric_catalog.ABGELEITETE_GROESSEN` | Python | einzige Quelle der sechs Paare (Folge: Nacht, Tag-Tief, Tag-Hoch je Elter) |
| `GET /api/metrics` (`api/routers/config.py::get_metrics`) | API | liefert je Kind-Eintrag zwei neue Felder (siehe unten) |
| `MetrikEigenschaften` / `eigenschaftenAusKatalog` (`ampelModell.ts`) | Frontend | trägt die neuen Felder in den Reiter Wetter |
| `tests/helpers/katalog_verarbeitung_scan.py`, `tests/unit/ein_katalog_ausnahmen.json`, `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` | Ratsche | Höchststand 17 → 11 (nur schrumpfen) |
| `docs/reference/api_contract.md` (Abschnitt `GET /api/metrics`) | Vertrag | führt die neuen Felder |
| ADR-0127 Nr. 3 | Architektur | Frontend bezieht Metrik-Wissen über die API |

## Implementation Details

### Neues API-Feld (additiv, je Eintrag)

Je Metrik-Eintrag in `GET /api/metrics`: `abgeleitet_von` (Elter-ID oder `null`) und `ableitung_rang` (Position des Paars in `ABGELEITETE_GROESSEN` oder `null`). Je Eintrag und nicht auf oberster Ebene, weil Leser wie `selectTableColumns` die obersten Schlüssel als Kategorien lesen (Muster `trip_default_rank`). `ableitung_rang` ist nötig, weil die Ableitungsfolge nicht der Katalog-/`rang`-Folge entspricht (Kinder stehen im gespeicherten `metrics[]` in der Folge der Tabelle; ein Ableiten aus `rang` änderte die gespeicherte Folge).

### Frontend

- `MetrikEigenschaften` bekommt `abgeleitet_von?`, `ableitung_rang?`; `eigenschaftenAusKatalog` liest sie.
- Neue kleine Funktion `ableitungsRegeln(eig)` in `ampelModell.ts`: liefert `{child, parent}[]` sortiert nach `ableitung_rang`; ohne Katalog (`eig` leer) → `[]` (fail-soft: dann wird nichts abgeleitet, wie im Vergleich).
- Die Regeln werden als Wert getragen statt als Konstante: `WetterStand` bekommt das Feld `regeln` (beim Laden aus `eig` gesetzt); die reinen Funktionen `mitAbgeleiteten`, `auswahlMitAbgeleiteten`, `kinderAusdruecklich`, `mitgelaufeneKinder` und `AUSWAHL_ABLEITUNG[kontext]` erhalten `regeln` als Parameter, `tripMetriken`/Speichern bekommt sie aus dem Stand. Reihenfolge der Ableitung und „Kind direkt hinter dem Elter“ (#3047 p5c, #3363) bleiben bitgleich.
- `DERIVED_METRIC_RULES`, `deriveMissingChildMetrics`, `moveWithDerivedChildren` werden aus `metricsEditor.ts` gelöscht (die beiden Funktionen haben keinen Produktaufrufer, nur Tests).
- Tests und E2E-Helfer (`f007_trip_leere_auswahl`, `ac26_einstellung_gleich_ausgabe`, `vorlage-reihenfolge-3368`, `s3a2794-teil3.helpers`) beziehen die Paare aus einer Test-Fixture der echten API-Antwort statt aus der Konstante.

### Tests, die angepasst werden oder neu entstehen

- Neu (Python): `get_metrics()` liefert für genau die sechs Kinder `abgeleitet_von`/`ableitung_rang` entsprechend `ABGELEITETE_GROESSEN`, für alle übrigen Metriken `null`.
- Neu (Frontend): Paritätstest, dass `ableitungsRegeln(<Fixture der echten Antwort>)` gleich den sechs Paaren in Tabellenfolge ist; Tests der Ableitung mit Regeln als Parameter (bestehende Fälle unverändert, plus „ohne Regeln wird nichts abgeleitet“).
- Gelöscht: `kindmetriken_ableitung_und_mitnahme.test.ts` (nur tote Funktionen); `metricsEditor.test.ts` und die Kommentarverweise in `vergleich_ladepfad_erfindet_keine_kindmetriken.test.ts`/E2E-Kommentaren angepasst.
- Ratsche: `ein_katalog_ausnahmen.json` und `HOECHSTSTAND` 17 → 11; maßgeblich der Lauf von `scanne_frontend --schreibe-ausnahmen`.

## Expected Behavior

- **Input:** Frontend-Stand nach Scheibe B1 (Ausnahmeliste 17).
- **Output:** `DERIVED_METRIC_RULES` und die zwei toten Funktionen existieren nicht mehr; die Kind-Ableitung im Reiter Wetter (Trip) rechnet mit den Regeln aus `/api/metrics`; Ausnahmeliste 11.
- **Side effects:** Für Nutzer keine sichtbare Änderung; gespeicherte Trips bleiben byteidentisch wie bisher geschrieben. API-Antwort bekommt zwei additive Felder. Einziger Randfall: fehlt der Katalog (Ladefehler), leitet der Trip-Reiter keine Kinder ab; der Reiter Wetter braucht den Katalog ohnehin für Zeilen und Grenzen.

## Acceptance Criteria

- **AC-1:** Given der Katalog definiert sechs Kind-Metriken in `ABGELEITETE_GROESSEN` / When `GET /api/metrics` abgefragt wird / Then trägt genau jedes dieser sechs Kinder `abgeleitet_von` (die Elter-ID) und `ableitung_rang` (Position in der Tabelle), alle übrigen Metriken tragen beide Felder als `null`, und der Vertrag `api_contract.md` beschreibt beide Felder.
  - Test: Python-Test gegen `get_metrics()` und Tabelle; Vertragsdoku-Prüfung.

- **AC-2:** Given eine echte `/api/metrics`-Antwort / When das Frontend die Regeln daraus bildet / Then ergeben sich genau die sechs Kind→Elter-Paare in der Folge der Katalog-Tabelle, und ohne Katalog ergibt sich eine leere Regelliste.
  - Test: Frontend-Paritätstest gegen eine aus Python erzeugte Antwort-Fixture; Test mit leerem Katalog.

- **AC-3:** Given ein Trip mit gewähltem Elter (z. B. Temperatur) / When im Reiter Wetter die Auswahl gebildet, eine Vorlage übernommen, „+“ oder „−“ gedrückt oder gespeichert wird / Then verhalten sich Kind-Ableitung, Mitnahme beim Abwählen, ausdrückliches `enabled: false` abgewählter Kinder und die Reihenfolge „Kind direkt hinter dem Elter“ bitgleich zum Stand vor der Änderung, jetzt mit den Regeln aus der API.
  - Test: bestehende Ableitungs-, Mitnahme- und Schreibtests (z. B. `p15_abweichung_abgeleitete_kinder`, `e3_trip_altformat_metrics`, `f007`, `ac26`) laufen unverändert grün gegen die Fixture-Regeln; Zusatztest „ohne Regeln wird nichts abgeleitet“.

- **AC-4:** Given der Ortsvergleich / When dessen Reiter Wetter Auswahl und Speicherung bildet / Then werden weiterhin keine Kinder abgeleitet und der gespeicherte Vergleich bleibt unverändert.
  - Test: bestehender Test `vergleich_ladepfad_erfindet_keine_kindmetriken` und Vergleichs-Schreibtests grün.

- **AC-5:** Given Scheibe B2 ist umgesetzt / When `scanne_frontend` über `frontend/src` und der Ratsche-Test laufen / Then sinken die Funde von 17 auf 11, `hoechststand` in `ein_katalog_ausnahmen.json` und `HOECHSTSTAND` im Test sind beide 11, `DERIVED_METRIC_RULES`, `deriveMissingChildMetrics` und `moveWithDerivedChildren` kommen im Frontend nicht mehr vor, und `--schreibe-ausnahmen` ergibt keine Differenz.
  - Test: Ratsche-Test grün; Scanner-Lauf je Datei; Suche über `frontend/` ohne Treffer.

- **AC-6:** Given Scheibe B2 ist ausgeliefert / When ein Nutzer im Reiter Wetter eines Trips Temperatur und gefühlte Temperatur an- und abwählt, eine Vorlage übernimmt und speichert / Then sieht er dieselben Zeilen, Kinder und Reihenfolge wie vorher und der gespeicherte Trip ist gleich.
  - Test: bestehende Frontend-Suite und `svelte-check` grün; E2E-Verifikation auf Staging (Trip-Detail, Reiter Wetter, Auswahl Temperatur/Windchill samt Kindern, Speichern, Neuladen).

## Definition of Done

- Scanner und Ratsche zeigen 11 (AC-5); Nachweis-Tests rot vor, grün nach der Änderung (TDD).
- Frontend-Suite, `svelte-check`, Python-Test, Ratsche grün; Build grün.
- E2E-Verifikation auf Staging bestanden, Deploy mit Selftest Exit 0.
- #4020 bleibt offen mit Hinweis auf Scheibe C.

## Test Plan

- Automatisiert (vor der Umsetzung rot): neues API-Feld (AC-1), Regelbildung (AC-2), Höchststand 11 gegen Ist 17 (AC-5).
- Nach Push: `/e2e-verify` gegen Staging. Kein Zwei-Nutzer-Test: Katalog nutzerunabhängig.

## Known Limitations

- Fällt der Katalog beim Laden aus, leitet der Trip-Reiter keine Kinder ab (fail-soft, ohnehin ist der Reiter ohne Katalog eingeschränkt).
- B2 senkt nur um 6; Null erreicht die Liste erst mit Scheibe C.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue; folgt ADR-0127 Nr. 3.
- **Rationale:** additives API-Feld je Eintrag, Quelle bleibt die bestehende Katalog-Tabelle. Verworfene Alternativen: (a) generiertes JSON nach ADR-0045 (formal grün, umgeht aber „ausschließlich über die API“, bräuchte ein ADR, das Nr. 3 ablöst); (b) Ableitung aus `rang` (ändert die gespeicherte Kind-Folge); (c) vorhandenes `parent` der Placements-API (nur im Einstelltabellen-Pfad vorhanden, nicht im Reiter Wetter); (d) Modul-globaler Regelspeicher (versteckter Zustand, schlecht testbar).

## Changelog

- 2026-12-27: Initial spec created (Scheibe B2 von #4020: DERIVED_METRIC_RULES)
