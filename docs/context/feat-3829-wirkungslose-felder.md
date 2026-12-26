# Context: feat-3829-wirkungslose-felder

Issue #3829 (Teil von #3260, Schritt 6 – Aufräumen; abgetrennt aus #3819, Kontext dort: `docs/context/chore-3819-tote-reste-sperrliste.md`).
Stand: origin/main `7b34131e9` (2026-12-26). #3819 ist geschlossen (2026-12-06): Rechen-/Durchreichstellen von `sms_threshold` sind schon weg.

## Request Summary

Drei wirkungslose Reste entfernen: (1) das gespeicherte Briefing-Feld `top_ort_letzter_versand`, (2) das gespeicherte Feld `sms_threshold` je Metrik in `display_config.metrics[]`, (3) `winner`/`score` aus der Antwort von `GET /api/compare` samt `comparison_scoring.calculate_score`. Ausgaben aller vier Kanäle bleiben zeichengleich. Muster #3277 → #3351 (Code, Frontend-Schreibweg, Vertrag, Datenlauf mit Sicherung).

## Related Files (App-Code)

### 1. `top_ort_letzter_versand` (persistiert in `data/users/<uid>/briefings/<id>.json`, kind=vergleich)
| Datei | Stelle | Rolle |
|---|---|---|
| `src/services/scheduler_dispatch_service.py` | :618-657 | einziger Schreiber (`_mutate` setzt `letzter_versand` + `top_ort_letzter_versand`), Parameter `top_ort` |
| `src/app/models.py` | :1231 | `ComparePreset.top_ort_letzter_versand` |
| `src/app/loader.py` | :296 | Loader liest Feld |
| `internal/model/compare_preset.go` | :36 | Go-Struct `TopOrtLetzterVersand` (omitempty) |
| `frontend/src/lib/types.ts` | :720 | Frontend-Typ |
| `docs/reference/api_contract.md` | 9 Stellen | Vertrag |
Kein Leser. Tests: ~36 Python-Testdateien (überwiegend Fixtures), `internal/handler/compare_preset_put_server_fields_test.go`, 8 Frontend-Fixtures, `goMergeServerPruefstand.ts`.

### 2. `sms_threshold` (persistiert in Trip- und Briefing-`display_config.metrics[]`)
| Datei | Stelle | Rolle |
|---|---|---|
| `src/app/models.py` | :727 | `MetricConfig.sms_threshold` |
| `src/app/loader.py` | :207-209, :1136 | Schreiben (nur wenn gesetzt) / Lesen |
| `frontend/src/lib/types.ts` | :255 | Frontend-Typ |
| Go | – | `DisplayConfig` ist `map[string]interface{}` (schemalos), Go hält das Feld nicht typisiert |
| Kommentare/Docstrings | `email/helpers.py`, `compact.py`, `html.py`, `plain.py`, `outlook.py`, `sms_trip.py`, `trip_report.py`, `trip_report_scheduler.py` | nur Erwähnung „wirkt nicht mehr“ |
| Vertrag | `api_contract.md:888, 1460, 5458`, `sms_format.md:271/274`, `telegram_format.md`, `premium_sms_format.md`, `operations_playbook.md`, ADR-0106 | „ohne Wirkung, bleibt gespeichert“ |
Gate: `frontend/.../weather-metrics-tab/__tests__/feld_erhalt_ohne_ausnahme.test.ts` (#3020 R1) erzwingt Erhalt → umschreiben. Fixtures `tests/fixtures/einstellung_auslieferung/*.json` (golden), `befehl_antwortzeit/golden_berichte.json`, `metric_cascade/khw_display_config_widerspruch.json`. Alt-Migration `scripts/migrate_2792_profil_ampel.py` nennt das Feld (historisch, bleibt).

### 3. `winner`/`score` (`GET /api/compare`, keine Persistenz)
| Datei | Stelle | Rolle |
|---|---|---|
| `api/routers/compare.py` | :154, :191-196 | Antwortfelder `locations[].score`, `winner` |
| `src/services/comparison_engine.py` | :21, :450-451, :558, :692, :696 | `calculate_score`-Aufrufe, `LocationResult(score=…)`, dict `result["score"]` |
| `src/services/comparison_scoring.py` | 276 Zeilen | `calculate_score` + `_score_wintersport/_wandern/_allgemein` |
| `src/app/user.py` | :196 `ComparisonResult.winner`; `LocationResult.score` | Modell |
| `src/app/profile.py:18`, `src/app/ampel.py:197` | Docstring/Kommentar | Verweis |
| `frontend/.../ScoreToggle.svelte` | nur exportiert | tot |
| `frontend/src/lib/types.ts:516` | `CompareRow.score` | unbenutzt |
| `docs/reference/api_contract.md:6140` | veraltet |
Renderer: `output/renderers/comparison.py:516/597` sagt bereits „kein Score/Winner mehr“. Ortsreihenfolge = konfigurierte Reihenfolge, kein Score-Sort (#1110/#1359) ⇒ Entfernen ändert keine Kanal-Ausgabe. Route lebt und ist gebremst (`internal/router/router.go:350`); Frontend ruft sie nicht auf → Zugriffsprotokoll Prod prüfen. Go-Tests `compare_preset_send_test.go` nutzen `"winner":"Zermatt"` nur als Fake-Antwort der Send-Route (andere Route, nicht betroffen).
Tests: `test_sport_aware_scoring.py`, `test_issue_366_sunny_fraction.py`, `unit/test_2796_orte_vorlage_statt_profil.py`, `refactor/test_epic_129a_1_module_structure.py`, `test_success_status_guard.py:979`.

## Existing Patterns
- `docs/specs/modules/feat_3277_altfelder_entfernen.md` (Code + Frontend-Schreibweg + Vertrag + Wächter), `feat_3351_altfelder_datenlauf.md` (Datenlauf mit Sicherung, erst Staging dann Prod, Zahlen ins Issue).
- `scripts/migrate_3277_altfelder.py` (Vorlage Datenlauf), `tests/test_altfeld_namen_sperre.py` (Feldnamen-Wächter, wird um die neuen Namen erweitert).
- Read-Modify-Write mit Merge (CLAUDE.md „Daten-Schema-Reworks“), Pre-Snapshot-Hook `data_schema_backup.py` bei Schema-Dateien.

## Dependencies / Überschneidungen
- **Ratsche `tests/unit/ein_katalog_ausnahmen.json:159`** führt `src/services/comparison_scoring.py` als Ausnahme. Löschen des Moduls schrumpft die Liste (P3: darf nur schrumpfen). Diese Datei ist gemeinsamer Teil mit #3825/#4015 (Katalog-Ratsche, parallel in Arbeit) → vor Änderung neuesten `origin/main` holen, Eintrag nur entfernen.
- #3941 (Schneefallgrenze) läuft parallel; Überschneidung möglich in `api_contract.md`, `types.ts`, `models.py`/`loader.py`.
- Go-Merge der Briefings (`_rmw_compare_preset`, Go-PUT-Merge) behält unbekannte Felder; nach Code-Entfernung bleiben Altwerte in Bestandsdateien bis zum Datenlauf liegen (harmlos, kein Leser).

## Existing Specs
- `docs/specs/modules/feat_3260_s6c_tote_reste_sperrliste.md` (#3819, Abgrenzung), `feat_2792_s1_profil_ampel.md` (E1: `sms_threshold` wirkt nicht), `rework_3020_altbausteine_entfernen.md` (R1 Feld-Erhalt).

## Risks & Considerations
- **Umfang:** App-Code über Python (≥6 Dateien), Go, Frontend, Vertrag, dazu Datenlauf → über dem Limit von 4–5 Dateien/±250 Zeilen. Zuschnitt in Scheiben nötig (Analyse).
- **Datenlauf:** Bestand in Prod nicht gezählt (Dev-Konten ohne Felder). Vorher zählen (`sudo -n -u claude-gregor`), Sicherung, Staging zuerst.
- **API-Form:** externer Aufrufer von `GET /api/compare` nicht ausgeschlossen → Prod-Zugriffsprotokoll (nginx) auswerten, bevor `winner`/`score` fallen.
- **Zeichengleichheit:** `test_3237_golden_vier_kanaele.py`, `test_einstellung_gleich_*.py`, Golden-Fixtures mit `sms_threshold` (Trip-Mail mit/ohne identisch).
- **Zwei-Nutzer-Test** für den Datenlauf und den Briefing-Schreibweg.

## Übergabe an /20-analyse

- Worktree: `.claude/worktrees/fix-3829-wirkungslose-felder` (per EnterWorktree mit path wieder betreten).
- Zuschnitt-Vorschlag: **A** `winner`/`score` + `comparison_scoring` (keine Persistenz; vorher nginx-Zugriffsprotokoll Prod für `GET /api/compare`); **B** Code-Entfernung `top_ort_letzter_versand` + `sms_threshold` (Modell, Loader, Dispatch-Schreiber, Go-Struct, `types.ts`, Vertrag, Wächter `test_altfeld_namen_sperre.py`, `feld_erhalt_ohne_ausnahme.test.ts` umschreiben); **C** Datenlauf mit Sicherung nach `migrate_3277_altfelder.py` (Staging, dann Prod, Zahlen ins Issue).
- Auftrag: Auto-Approve bei grüner Ampel, sonst `hc send t7v`; Fragen an Leitstand t7v; nach Abschluss t7v benachrichtigen, dann `workflow.py close-self`.

## Analysis

### Neue Messwerte (2026-12-26)
- Prod-nginx-Protokoll 12.–26.12.2026 (14 Tage, 23 478 Gregor-Anfragen): **0 Aufrufe** von `GET /api/compare` (ohne Unterpfad). Genutzt werden nur `/api/compare/presets*` und `/api/compare/metrics`. ⇒ kein externer Aufrufer, `winner`/`score` dürfen fallen.
- Bestand Prod (`/var/lib/gregor`, 275 JSON): 7 Dateien mit `top_ort_letzter_versand`, 1 Datei mit 3 `sms_threshold`-Einträgen, 1 Nutzer. Staging (`/var/lib/gregor-staging`, 1239 JSON): 4 Dateien `top_ort_letzter_versand`, 0 `sms_threshold`, 3 Nutzer.

### Befunde
- **Datenlauf ist nötig:** Go-Store behält unbekannte Top-Level-Felder (`internal/store/raw_merge.go:52-79` `mergeUnknownTopLevel`, ADR-0101/#3092); nach Streichung aus dem Struct bleibt `top_ort_letzter_versand` in der Datei. Python-RMW `altfelder_entfernen` (`loader.py:142-157`) wirkt nicht auf Listenelemente; Frontend reicht `metrics[]`-Einträge unverändert durch (`feld_erhalt_ohne_ausnahme.test.ts`). Ohne Datenlauf blieben beide Felder dauerhaft im Bestand.
- **winner/score:** einziger Nutzer `api/routers/compare.py:154, 191-196`; intern `comparison_engine.py:21, 451, 476, 558, 692, 696`, `user.py:127` (`LocationResult.score`), `user.py:196` (`winner` = `valid[0]`). Kein MCP-/Scheduler-/Telegram-/Renderer-Nutzer. Ortsreihenfolge sortiert nicht nach Score (`comparison_engine.py:522-525`, #1359) ⇒ Kanal-Ausgaben zeichengleich.

### Varianten
| | Zuschnitt | App-Dateien | App-Zeilen | Bewertung |
|---|---|---|---|---|
| I | A winner/score · B Code beider Felder · C ein Datenlauf | 5 / 7-8 / 1 | −330 / −45 / +150 | B reißt Dateigrenze (4–5) |
| II | A winner/score · B1 `top_ort_letzter_versand` Code+Datenlauf · B2 `sms_threshold` Code+Datenlauf | je 4–5 | je < 250 | jede Scheibe in den Grenzen und für sich abgeschlossen (kein Zwischenzustand „Code weg, Daten noch da") |
| III | kein Datenlauf | wie B | −45 | verworfen: Felder blieben ewig gespeichert |

### Entscheidung (Tech Lead)
**Variante II.** Diese Sitzung setzt **Scheibe A** um (Spec-Gegenstand #3829): `winner`/`score` aus Antwort, Engine, Modell; Modul `comparison_scoring.py` löschen; Ratschen-Eintrag `tests/unit/ein_katalog_ausnahmen.json:159` nur entfernen (vorher frischen `origin/main`, parallele Arbeit #3825/#4015); Vertrag `api_contract.md:6140`/openapi; `ScoreToggle.svelte` und `CompareRow.score` (`types.ts:516`) entfernen; Feldnamen-Wächter um `calculate_score`/`winner`-Antwortfeld erweitern, soweit eindeutig.
Zeilengrenze: `comparison_scoring.py` (276 Z.) ist die ersatzlose Löschung eines toten Moduls; gezählt wird geänderter/neuer App-Code (~−55 Z. außerhalb des Moduls). Begründung: Grenze dient Prüfbarkeit, ganze Dateilöschung ist trivial prüfbar.
B1 und B2 als eigene Issues (Teil von #3260), je Code + Frontend-Typ + Vertrag + Wächter + Datenlauf mit Sicherung (Vorlage `migrate_3277_altfelder.py`, erst Staging, dann Prod, Zahlen ins Issue, Zwei-Nutzer-Test). B2 schreibt das Gate `feld_erhalt_ohne_ausnahme.test.ts` um.
**Alternative:** Variante I mit einem gemeinsamen Datenlauf; würde gelten, wenn ein ADR die Dateigrenze für reine Rückbauten aufhöbe.

### Risiken Scheibe A
- API-Form `GET /api/compare` ändert sich (0 Aufrufe belegt) → Vertrag + openapi nachziehen.
- `result["score"]` im dict-Pfad (`comparison_engine.py:558, 692, 696`): Test belegt Abwesenheit, Golden-Tests der vier Kanäle (`test_3237_golden_vier_kanaele.py`) zeigen Zeichengleichheit.
- Tests, die `calculate_score` prüfen (`test_sport_aware_scoring.py`, `test_issue_366_sunny_fraction.py`, `unit/test_2796_orte_vorlage_statt_profil.py`, `refactor/test_epic_129a_1_module_structure.py`, `test_success_status_guard.py:979`) entfallen bzw. werden angepasst.
- Zwei-Nutzer-Test: Vergleichs-Abfrage für zwei Nutzer liefert keine `winner`/`score`-Felder.
