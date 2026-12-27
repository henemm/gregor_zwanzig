---
entity_id: ausnahmeliste_frontend_scheibe_b1
type: refactor
created: 2026-12-27
updated: 2026-12-27
status: implemented
workflow: ausnahmeliste-frontend-scheibe-b
supersedes: []
version: "1.0"
tags: [adr-0127, ratsche, frontend, katalog, issue-4020, issue-3825, issue-3260]
---

# Ausnahmeliste Frontend, Scheibe B1: Kategorie-Folge, Gruppenfolge, Hinweis-Liste, Tages-Summe-Vorbelegung (#4020)

## Approval

- [ ] Approved

## Purpose

Vier Konstanten im Frontend duplizieren Metrik-Wissen, das der Katalog schon über die API liefert oder das im Textkatalog steht (Ausnahmeliste der Katalog-Ratsche, ADR-0127 Nr. 3). Scheibe B1 ersetzt sie durch die einzige Quelle und senkt Ausnahmeliste und Höchststand von 44 auf 40. Die Ableitungsregeln (`DERIVED_METRIC_RULES`, 6 Funde) folgen als Scheibe B2 in einem eigenen Workflow; #4020 bleibt bis nach Scheibe C offen.

## Source

- **File:** `frontend/src/lib/components/trip-detail/metricsEditor.ts`, `frontend/src/lib/components/shared/wetter-tab/ampelModell.ts`, `frontend/src/lib/i18n/index.ts`, `frontend/src/lib/components/shared/mailInhaltKonstanten.ts`, `frontend/src/lib/components/shared/mailInhaltZustand.ts`, `frontend/src/lib/components/trip-new/tripNewLogic.ts`
- **Identifier:** `CATEGORY_ORDER` (und `selectTableColumns`), `GRUPPEN_FOLGE` (und `zeilenGruppen`), `HINWEIS_IDS` (und `hinweisSchluessel`), `DEFAULT_DAILY_SUMMARY_METRICS` (und `ladeMailZustand`, `ergaenzeStandardwerteReportConfig`)

> **Schicht:** ausschliesslich Frontend (`frontend/src/...`, SvelteKit) plus zwei Ratsche-Dateien unter `tests/unit/` und ein Python-Nachweis-Test. Keine neue API, kein Go-, kein Python-Produktcode, kein Vertragswechsel.
>
> **Querschnitt:** Trip/Ortsvergleich: der Reiter Wetter (`shared/wetter-tab/`) ist bereits geteilt, es entsteht kein neuer Baustein und kein Pendant. Mandantentrennung: der Katalog ist nutzerunabhängig und es werden keine Nutzerdaten bewegt, daher ist kein Zwei-Nutzer-Test nötig (die Vorbelegung betrifft nur, welches Feld im Trip-Blob steht, nicht wessen Daten). Kanäle: Briefing-/Alarm-Inhalt und alle vier Kanäle (E-Mail, Telegram, SMS, Premium-SMS) bleiben unberührt; der Python-Default der Tages-Summe wird nur nachgewiesen, nicht geändert.

## Estimated Scope

- **LoC:** App-Code ca. +20/-35 (Nettolöschung), Testcode ca. +60/-40
- **Files:** 6 App-Dateien, 2 Ratsche-Dateien, Testdateien (siehe Implementation Details)
- **Effort:** medium. Die sechste App-Datei überschreitet die Richtgröße (4-5 Dateien) um eine, bewusst: eine weitere Mini-Scheibe kostete einen ganzen Durchlauf für drei Zeilen; das Risiko ist gering, weil es netto Löschung ist und weder Datenmodell noch API wechseln. Zwei der sechs Dateien (`mailInhaltKonstanten.ts`, `mailInhaltZustand.ts`) verlieren nur Zeilen.

## Scope

In Scheibe B1: die sechs App-Dateien unter „Source“, `tests/unit/ein_katalog_ausnahmen.json`, `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`, die unter „Tests, die angepasst werden“ genannten Tests, der neue Python-Nachweis-Test und der Kommentar-Nebenbefund in `tests/tdd/test_2955_wetter_metrik_inhalte.py`. Nicht in Scope: Scheibe B2 (`DERIVED_METRIC_RULES`, tote Ableitungsfunktionen), Scheibe C (Darstellung/Demo), jede Änderung an API, Go- oder Python-Produktcode.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `GET /api/metrics` (`api/routers/config.py::get_metrics`) | API | liefert Kategorien in der Folge `temperature, wind, precipitation, atmosphere, winter` (Objekt-Schlüssel) und je Eintrag `group` und `rang` |
| `frontend/src/lib/i18n/messages/{de,en}/wetter.json` | Textkatalog | Schlüssel `wetter.hinweis.<id>` = Quelle der Hinweis-Menge (je 13 Schlüssel, davon 12 Metriken plus `ueber_ortshoehe`) |
| `src/app/loader.py` (~Z711), `src/app/models.py` (~Z1078) | Python | setzt `daily_summary_metrics` auf `tages_summe_grundauswahl()`, wenn das Feld fehlt |
| `metric_catalog.WETTER_GRUPPEN`, `metric_catalog.TAGES_SUMME_GRUNDAUSWAHL` | Python | Paritätsquelle für die Tests |
| `tests/helpers/katalog_verarbeitung_scan.py` (`scanne_frontend`) | Testwerkzeug | Funde je Datei, Nachweis der Absenkung |
| `tests/unit/ein_katalog_ausnahmen.json`, `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` | Ratsche | `hoechststand` / `HOECHSTSTAND` werden gesenkt (nur schrumpfen) |
| ADR-0127 Nr. 3 | Architektur | Frontend bezieht Metrik-Wissen ausschließlich über die API aus dem Katalog |

## Implementation Details

### Ersatz je Fund (alle belegt)

| Fund | Ersatz | Beleg |
|---|---|---|
| `CATEGORY_ORDER` (`metricsEditor.ts`) | `selectTableColumns` iteriert `Object.keys(catalog)` (Folge der API) | `get_metrics()` liefert `temperature, wind, precipitation, atmosphere, winter` (ausgeführt); einziger Leser über `tripActiveMetricNames.ts` (Trip-Hub) |
| `GRUPPEN_FOLGE` (`ampelModell.ts`) | `zeilenGruppen` ordnet die Gruppen nach dem kleinsten `rang` ihrer Metriken (aus `eig`, kommt schon über `/api/metrics`); fehlt `rang`, Rückfall auf Erstauftreten | aus echter Antwort berechnet = `WETTER_GRUPPEN` (ausgeführt); `_REITER_WETTER` ist nach Gruppen geordnet, `rang = enumerate` (`metric_catalog.py` ~Z1824-1855) |
| `HINWEIS_IDS` (`ampelModell.ts`) | `hinweisSchluessel` fragt über eine neue kleine Abfrage im i18n-Modul (`index.ts`), ob der Textschlüssel `wetter.hinweis.<id>` im deutschen Textkatalog existiert | genau 12 Metrik-Schlüssel plus `ueber_ortshoehe` (keine Metrik-Id, fällt von selbst heraus), de und en gleich. Eine Quelle (der Text) statt einer zweiten Liste |
| `DEFAULT_DAILY_SUMMARY_METRICS` (`mailInhaltKonstanten.ts`) | „Mit Standardwerten speichern“ schreibt `daily_summary_metrics` nicht mehr, wenn das Feld fehlt; Python setzt denselben Default | `loader.py:711-712`, `models.py:1078`; Go liest das Feld nicht; einziger Leser `ladeMailZustand` ← `ergaenzeStandardwerteReportConfig`, kein Svelte-Leser |

Falle bei der Vorbelegung: nie eine leere Liste schreiben (hieße „keine Kennzahlen“); bereits gesetzte Werte bleiben unverändert. Die Hinweis-Abfrage im i18n-Modul prüft nur Existenz im deutschen Katalog; en ist durch den bestehenden Paritätstest der Kataloge abgedeckt.

### Ausdrücklich NICHT in Scheibe B1

- `DERIVED_METRIC_RULES` (6 Funde) samt `deriveMissingChildMetrics`/`moveWithDerivedChildren` (tot): Scheibe B2, eigener Workflow unter #4020, `hoechststand` 40 auf 34.
- `AlertRow`, `WIcon`, `corridorEditorState`, `_design-system` (11 Funde): Scheibe C.

### Tests, die angepasst werden

- `metricsEditor.test.ts` (`selectTableColumns` ohne `CATEGORY_ORDER`), `ampelModell.test.ts` (eigene `GRUPPEN_FOLGE`-Kopie entfernen, Testkatalog bekommt `rang`), `fix2955_metrik_inhalte.test.ts`, `nicht_im_briefing_kontextkatalog.test.ts`, `fix2913_metrikliste_mockup.test.ts` (liest `HINWEIS_IDS`), `mail_inhalt_konstanten.test.ts`, `mail_inhalt_zustand.test.ts`, `standardwerte_payload_paritaet_trip.test.ts` (erwartet das Feld heute), `trip_anlegen_zustellung_verdrahtung_3332.test.ts`, `trip_pfad_ohne_altfelder_3297.test.ts`, `rework_3020_defaults_gleich_auslieferung.test.ts`.
- Neu: Python-Nachweis-Test (unter `tests/unit/`), dass ein ohne `daily_summary_metrics` gespeicherter Trip beim Laden die Grundauswahl Regen/Wind/Sicht/Gewitter ergibt.
- Neu: Frontend-Test, dass die Gruppenfolge aus einer echten `/api/metrics`-Antwort (Fixture aus der Python-Antwort) `WETTER_GRUPPEN` entspricht.
- Nebenbefund: veralteter Kopfkommentar `tests/tdd/test_2955_wetter_metrik_inhalte.py:12` („liefert kein Feld rang“) widerspricht den Tests darunter; wird im Zug korrigiert (nur Kommentar).
- `tests/unit/ein_katalog_ausnahmen.json`, `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`: 44 auf 40; Einträge für `metricsEditor.ts` (-1), `ampelModell.ts` (-2), `mailInhaltKonstanten.ts` (-1) schrumpfen bzw. entfallen. Maßgeblich ist der Lauf von `scanne_frontend` / `--schreibe-ausnahmen`; weicht er ab, gilt der Scan.

## Expected Behavior

- **Input:** Frontend-Stand nach Scheibe A (Ausnahmeliste 44).
- **Output:** Die vier Konstanten existieren nicht mehr; Trip-Hub-Spalten, Gruppenfolge und Hinweise kommen aus API-Folge, `rang` und Textkatalog; Ausnahmeliste und Höchststand 40.
- **Side effects:** Für Nutzer keine sichtbare Änderung. Einzige Datenänderung: Ein per „Mit Standardwerten speichern“ angelegter Trip trägt `daily_summary_metrics` nicht mehr im gespeicherten Blob; beim Laden setzt Python dieselbe Grundauswahl. Keine neuen Abhängigkeiten, keine Info.plist-/Speicher-Schlüssel.

## Acceptance Criteria

- **AC-1:** Given die API liefert die Kategorien in der Folge Temperatur, Wind, Niederschlag, Atmosphäre, Winter / When der Trip-Hub die Metrik-Spalten bildet / Then erscheinen die Spalten in genau der Kategorienfolge der API-Antwort, ohne eine feste Kategorienliste im Frontend.
  - Test: Frontend-Test mit einer Katalog-Antwort in anderer Schlüsselfolge (Folge folgt der Antwort) und mit der echten Folge; `selectTableColumns` liefert beide Male die Antwortfolge.

- **AC-2:** Given eine echte `/api/metrics`-Antwort mit `group` und `rang` je Metrik / When der Reiter Wetter (Trip und Orte) seine Gruppen ordnet / Then folgen die Gruppen dem kleinsten `rang` ihrer Metriken (Rückfall: Reihenfolge des Erstauftretens, wenn kein `rang` vorliegt), und das Ergebnis entspricht für die echte Antwort der Gruppenfolge `WETTER_GRUPPEN` (Temperatur, Wind, Niederschlag/Gewitter, Himmel/Sicht, Schneehöhe).
  - Test: Frontend-Test gegen eine aus Python erzeugte Antwort-Fixture, Vergleich mit `WETTER_GRUPPEN`; Test mit Katalog ohne `rang` prüft den Rückfall.

- **AC-3:** Given der deutsche Textkatalog führt Hinweise unter `wetter.hinweis.<id>` / When der Reiter Wetter die Untertitel der Metriken bildet / Then erscheint ein Hinweis genau für die 12 Metriken mit diesem Textschlüssel, `ueber_ortshoehe` (keine Metrik-Id) erzeugt keinen Untertitel, und die sichtbaren Hinweistexte sind in Deutsch und Englisch gleich wie vorher.
  - Test: Frontend-Test zählt die Metriken mit Hinweis (12) und vergleicht Untertitel de/en mit dem Stand vor der Änderung; Test, dass eine Metrik ohne Schlüssel keinen Untertitel bekommt.

- **AC-4:** Given ein neuer Trip wird mit „Mit Standardwerten speichern“ angelegt / When `daily_summary_metrics` im Entwurf fehlt / Then schreibt die Speicherung dieses Feld nicht, ein bereits gesetztes Feld bleibt unverändert, und es wird nie eine leere Liste geschrieben; wird der so gespeicherte Trip in Python geladen, ergibt `daily_summary_metrics` die Grundauswahl Regen, Wind, Sicht, Gewitter (`TAGES_SUMME_GRUNDAUSWAHL`).
  - Test: Frontend-Test für `ergaenzeStandardwerteReportConfig` (Feld fehlt, Feld gesetzt, Feld leer-gesetzt bleibt unangetastet) und Python-Nachweis-Test mit Lader auf einem ohne Feld gespeicherten Trip.

- **AC-5:** Given Scheibe B1 ist umgesetzt / When `scanne_frontend` über `frontend/src` läuft und der Ratsche-Test läuft / Then sinken die Scanner-Funde von 44 auf 40, `hoechststand` in `ein_katalog_ausnahmen.json` und `HOECHSTSTAND` im Test sind beide 40, `CATEGORY_ORDER`, `GRUPPEN_FOLGE`, `HINWEIS_IDS` und `DEFAULT_DAILY_SUMMARY_METRICS` kommen im Frontend nicht mehr vor, und `--schreibe-ausnahmen` ändert die Datei nicht mehr.
  - Test: Ratsche-Test (Regeln a-e) grün; Scanner-Lauf je Datei; Suche über `frontend/` nach den vier Namen ohne Treffer.

- **AC-6:** Given Scheibe B1 ist ausgeliefert / When Reiter Wetter (Trip und Orte), Trip-Hub und die Mail-Tages-Summe nach „Mit Standardwerten speichern“ benutzt werden / Then sieht der Nutzer dieselbe Gruppenfolge, dieselben Untertitel, dieselben Spalten und dieselbe Tages-Summe (Regen, Wind, Sicht, Gewitter) wie vorher.
  - Test: bestehende Frontend-Suite und `svelte-check` grün; E2E-Verifikation auf Staging öffnet Trip-Detail, Reiter Wetter beider Kontexte und einen frisch mit Standardwerten angelegten Trip samt Mail-Tages-Summe.

## Definition of Done

- Scanner und Ratsche zeigen 40 (AC-5); Nachweis-Tests rot vor, grün nach der Änderung (TDD).
- Frontend-Suite, `svelte-check`, Ratsche-Test und Python-Nachweis-Test grün; Build grün.
- E2E-Verifikation auf Staging bestanden, Deploy mit Selftest Exit 0.
- #4020 bleibt offen mit Hinweis auf B2 und C; Nebenbefund-Kommentar korrigiert.

## Test Plan

- Automatisiert (vor der Umsetzung rot): Höchststand 40 gegen Ist 44; Gruppenfolge-/Hinweis-/Spaltenfolge-Tests gegen die echte Antwortform; Standardwerte-Test ohne Feld; Python-Nachweis zur Grundauswahl.
- Nach Push: `/e2e-verify` gegen Staging. Kein Zwei-Nutzer-Test: Der Katalog ist nutzerunabhängig und die Änderung bewegt keine Nutzerdaten; die Vorbelegung betrifft nur das Fehlen eines Feldes im eigenen Trip.

## Known Limitations

- B1 senkt die Ausnahmeliste nur um 4 von 44; Null erreicht sie erst nach B2 (`DERIVED_METRIC_RULES`) und Scheibe C.
- Die Hinweis-Menge hängt am deutschen Textkatalog; ein künftiger Hinweis braucht daher nur den Textschlüssel, keine Codeänderung (gewollt).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue; folgt ADR-0127 Nr. 3 (Frontend bezieht Metrik-Wissen über die API, Liste nur schrumpfen).
- **Rationale:** Alle Ersatzquellen (API-Folge, `rang`, Textkatalog, Python-Default) bestehen bereits; keine Entscheidungsfläche ändert sich. Verworfene Alternative: generiertes JSON nach ADR-0045 für alle Funde (ca. 50 Zeilen, kein Signaturwechsel), das den Scanner formal grün machte, aber ADR-0127 Nr. 3 („ausschließlich über die API“) umgeht; dafür müsste ADR-0127 Nr. 3 durch ein neues ADR abgelöst werden. Ebenfalls verworfen: Katalogfeld `hat_hinweis`, weil es eine zweite Liste in Python samt Paritätstest erzeugte.

## Klarstellungen

- 2026-12-27 (Tech Lead, Leitstand-Ja): Nach Wegfall von `DEFAULT_DAILY_SUMMARY_METRICS` hat `frontend/src/lib/components/shared/mailInhaltKonstanten.ts` keinen Aufrufer aus `routes/` mehr (Rest seit #3297 nur in Tests). Die Waisen-Ratsche (Obergrenze Literal 0) bleibt unverändert; die tote Datei wird in B1 mitgelöscht, ebenso die 12 dadurch unbenutzten Textschlüssel `layout.mail_inhalt.*` in `de/en layout.json` und die Testbezüge. Abweichung vom Umfang: 9 statt 6 App-Dateien, ausschließlich Löschung, kein sichtbarer Unterschied. Zahlen der Ratsche: nach Nachziehen auf main 31 auf 27 (statt 44 auf 40); maßgeblich ist der Scan.

## Changelog

- 2026-12-27: Initial spec created (Scheibe B1 von #4020: CATEGORY_ORDER, GRUPPEN_FOLGE, HINWEIS_IDS, DEFAULT_DAILY_SUMMARY_METRICS)
