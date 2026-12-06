---
entity_id: feat_3260_s6c_tote_reste_sperrliste
type: refactor
created: 2026-12-06
updated: 2026-12-06
status: implemented
version: "1.0"
workflow: chore-3819-tote-reste-sperrliste
tags: [issue-3819, issue-3260, issue-3256, schritt-6, tote-reste, ein-katalog, sperrliste, ratsche]
supersedes: [feat_3122_was_steht_wo (Nr. 5, Ist-Stand "heute verteilt auf" drei Handlisten), fix_3642_gehzeit_label (HOURLY_EXCLUDED_METRIC_IDS als handgepflegte Obermenge), i18n_p12_python_ratsche_rest_2751 (HOURLY_EXCLUSION_REASON aus dem Katalog)]
---

# Schritt 6c: Tote Reste entfernen, gesperrte Stellen aus dem Katalog

## Approval

- [ ] Approved
- Grundlage: PO-Freigabe 2026-11-21, Issue #3260 (pauschale Freigabe "Alles, ohne Rückfrage"), Schritt 6 und Pflicht-Nachtrag P1 bis P3 (Ratsche "ein Katalog, eine Verarbeitung" darf nicht wachsen und muss schrumpfen). Auftrag autark; es gibt keine PO-Frage (Kontext `docs/context/chore-3819-tote-reste-sperrliste.md`, Abschnitt "Analysis").

## Purpose

Im Code liegen tote Reste (ein nie gelesener Schwellenwert, ein nie genutzter Risiko-Pfad im Trip-Renderer, ein Modul ohne Aufrufer, ein Rechenschritt für eine wirkungslose Schwelle), und die "gesperrten Stellen" einer Metrik stehen in vier handgepflegten Kopien statt im Katalog. Diese Scheibe entfernt die toten Reste und leitet die Sperrlisten aus dem Katalog ab, sodass eine neu als Fenstergröße geführte Metrik ohne weitere Pflege überall gesperrt ist. Für Nutzer ändert sich nichts Sichtbares: Ausgaben aller vier Kanäle (E-Mail, Telegram, SMS, Premium-SMS) bleiben zeichengleich.

## Source

- **Katalog:** `src/app/metric_catalog.py` (`FENSTER_METRIC_IDS`, `stellen_sperre`, Felder `highlight_threshold`, CAPE-`display_thresholds`).
- **Handkopien (Teil B):** `src/output/renderers/compare_hourly_metric_ids.py` (H1 `HOURLY_EXCLUDED_METRIC_IDS`, H2 `HOURLY_EXCLUSION_REASON` samt `hourly_exclusion_reason`), `src/output/renderers/email/helpers.py` (H3 `NO_HOURLY_COLUMN_METRIC_IDS`), `src/output/renderers/channel_layout.py` (H4 `VISIBILITY_GATE_IDS`), `src/services/placements.py` (`OHNE_EIGENE_SPALTE`).
- **Tote Reste (Teil A):** `src/output/renderers/trip_report.py` (`_determine_risk`), `src/output/renderers/email/helpers.py` (`format_trend_tokens`, `_pill_for_metric`, `build_metrics_summary_pills`), `src/services/corridor_match.py`, `src/output/tokens/dto.py` (`MetricSpec.threshold`).
- **Kontext:** `docs/context/chore-3819-tote-reste-sperrliste.md`.

## Estimated Scope

- **LoC:** Produktcode netto rund -550, Tests umgeschrieben (kein ersatzloses Löschen von Verhaltensprüfungen), rund 40 Testdateien berührt.
- **Files:** rund 25 Produktdateien, 2 Löschungen, rund 40 Testdateien, 8 Doku-/Spec-Dateien.
- **Effort:** hoch (viele Einzelstellen, Mail-Renderer berührt). Deploy-Scope: full-stack (Python-Core und Frontend-Durchreicher).

## Scope

### In Scope

**Teil A, tote Reste (je Stelle vorher Aufrufer geprüft, am Code bestätigt):**

1. CAPE-`display_thresholds` (`metric_catalog.py:552`, einzige Lesestelle `:1384-1386` führt CAPE nicht) und das Feld `highlight_threshold` (`:58`, gesetzt `:401, 423, 483, 553`, nirgends gelesen). Die übrigen `display_thresholds` leben und bleiben.
2. Rückgabe-Schlüssel `precip_highlight`, `wind_highlight`, `wind_risk` von `format_trend_tokens` (`email/helpers.py:1008-1011, 1046-1053, 1160-1163`), kein Leser.
3. `_determine_risk` (`trip_report.py:910`) mit `_RISK_LABELS` (`:891`), Import `RiskEngine` (`:56`), Importe `RiskType`/`RiskLevel` (`:36-37`), Zuweisung `self._exposed_sections` (`:187`); Docstring-Kopf (`:11`) korrigieren. `sms_trip.py` (RiskEngine-Nutzung) bleibt.
4. `src/services/corridor_match.py` und `tests/tdd/test_corridor_match.py` löschen; Kommentare `src/app/loader.py:238`, `email/html.py:380`; Vertrag `api_contract.md` (Fundstellen um :5313 und :6114).
5. `sms_threshold` nur "Rechnen/Durchkopieren": Kopierschritt `trip_report.py:174-181`, Parameter `sms_mention_thresholds` (`email/helpers.py:1818, 2184`; Aufrufer übergeben `{}` in `html.py:1223`, `plain.py:264`, `compact.py:236`), `MetricSpec.threshold` (`output/tokens/dto.py:123`).

**Teil B, gesperrte Stellen aus dem Katalog:**

6. Validator-Soll zuerst: `.claude/hooks/_soll_aus_konfiguration.py` (Importe `:95-101`, Verwendung `:124, 397, 411, 848`) bekommt eigene, von Hand geschriebene Mengen (T6, ADR-0127 Nr. 5) und importiert die umgestellten Produktnamen nicht mehr.
7. H1 `HOURLY_EXCLUDED_METRIC_IDS` wird aus dem Katalog abgeleitet (Menge der Metriken, für die `stellen_sperre(m, "hourly", ...)` einen Grund liefert). H3 `NO_HOURLY_COLUMN_METRIC_IDS` und H4 `VISIBILITY_GATE_IDS` werden Alias auf `FENSTER_METRIC_IDS` (Muster #3156, `email/helpers.py:1398` `_AMPEL_CAPABLE_METRIC_IDS = AMPEL_METRIC_IDS`; Aufrufer unverändert). `placements.py:210` `OHNE_EIGENE_SPALTE` wird aus dem Katalog bezogen statt den Grund-Text doppelt zu führen.
8. H2 entfällt: `HOURLY_EXCLUSION_REASON`, `_TAGESRICHTUNG_KEY`, `hourly_exclusion_reason()`, die Felder `hourlySelectable`/`hourlyNotSelectableReason` in `GET /api/compare/metrics` (`compare_metric_catalog.py:427-428`), die i18n-Schlüssel `vergleich.stunden.ausschluss.*` (de/en), die Frontend-Durchreicher (`types.ts`, `compareMetricSelection.ts`) und die Fixtures (`f5_compare_metrics.json`, `f10Pruefstand.ts`). Begründung: tot seit #3298, kein `.svelte` zeigt den Text, einziger Verbraucher ist das eigene Frontend; kein sichtbarer Text ändert sich.
9. `OHNE_EIGENE_SPALTE`-Doppelung und der Katalogkommentar `metric_catalog.py:1359-1360` (nennt die Handkopien) werden bereinigt.

**Ratschen, im selben Commit:** `tests/unit/ein_katalog_ausnahmen.json` neu erzeugen (`uv run python -m tests.helpers.katalog_verarbeitung_scan --schreibe-ausnahmen`), `HOECHSTSTAND` in `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` (heute 380) mit Kommentar-Kette senken (Erwartung: bis -4 `ID_SAMMLUNG`: `compare_hourly_metric_ids.py` 4 auf 2, `email/helpers.py` 9 auf 8, `channel_layout.py` 2 auf 1, dazu Rückgänge aus Teil A), `tests/helpers/metrik_listen_scan.py` austragen (`VISIBILITY_GATE_IDS`, `HOURLY_EXCLUDED_METRIC_IDS`, `NO_HOURLY_COLUMN_METRIC_IDS`, `HOURLY_EXCLUSION_REASON`).

**Doku-Nachzug:** `docs/reference/api_contract.md` (H2-Felder, `corridor_match`-Fundstellen), `docs/adr/0127-ein-katalog-eine-verarbeitung.md` ("vier Handkopien" wird abgebaut), `docs/specs/modules/feat_3122_was_steht_wo.md` (Nr. 5 Ist-Stand), `docs/context/3260/inventar_python.md`, ADR-0124 (Beispiel Nr. 4 nennt `NO_HOURLY_COLUMN_METRIC_IDS`), Spec-Köpfe `superseded_by` (siehe Affected Files).

### Out of Scope (Folge-Issue #3829)

- Entfernen des gespeicherten Feldes `top_ort_letzter_versand` (Briefing-Datei, Go-Struct, Vertrag, Tests).
- Entfernen von `sms_threshold` aus Modell, Loader, Frontend-Schreibweg und Bestandsdaten (Vertrag "ohne Wirkung, bleibt gespeichert"; Gate `feld_erhalt_ohne_ausnahme.test.ts` bleibt grün).
- Entfernen von `winner`/`score` aus der Antwort von `GET /api/compare` (lebende Route, API-Form).
- A9 "GratSturm" (`sms_trip.py`): lebt, wird nicht angefasst. Der Befund aus #3256 ist überholt (im Issue vermerken).
- Hauptteil der Validator-Importe (#3825, hier nur die Importe der umgestellten Namen); Produkttext `funktionen.json` (#3826).

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/app/metric_catalog.py` | MODIFY | `highlight_threshold` und CAPE-`display_thresholds` entfernen; Sperrmengen für Stelle `hourly` bereitstellen; Kommentar :1359-1360 |
| `src/output/renderers/compare_hourly_metric_ids.py` | MODIFY | H1 ableiten; H2 entfernen; `__all__` |
| `src/output/renderers/compare_metric_catalog.py` | MODIFY | Felder `hourlySelectable`/`hourlyNotSelectableReason` entfernen |
| `src/output/renderers/email/helpers.py` | MODIFY | H3 Alias; `format_trend_tokens` ohne Highlight-Schlüssel; `sms_mention_thresholds` entfernen |
| `src/output/renderers/email/html.py`, `plain.py`, `compact.py` | MODIFY | Aufruf ohne `{}`-Parameter; Kommentar `html.py:380` |
| `src/output/renderers/email/compare_html.py` | MODIFY | Kommentar `:411` |
| `src/output/renderers/trip_report.py` | MODIFY | `_determine_risk` samt Anhang, Kopierschritt `sms_threshold`, Importe, Docstring |
| `src/output/renderers/channel_layout.py` | MODIFY | H4 Alias auf `FENSTER_METRIC_IDS` |
| `src/output/tokens/dto.py` | MODIFY | `MetricSpec.threshold` entfernen |
| `src/services/placements.py` | MODIFY | `OHNE_EIGENE_SPALTE` aus dem Katalog |
| `src/app/ampel_templates.py`, `src/app/loader.py` | MODIFY | Docstring :10, Kommentar :238 |
| `src/services/corridor_match.py` | DELETE | kein Aufrufer |
| `tests/tdd/test_corridor_match.py` | DELETE | Prüft nur das gelöschte Modul |
| `src/i18n/messages/de/vergleich.json`, `en/vergleich.json` | MODIFY | `vergleich.stunden.ausschluss.*` entfernen |
| `frontend/src/lib/types.ts`, `compareMetricSelection.ts` | MODIFY | Durchreicher der H2-Felder entfernen |
| `.claude/hooks/_soll_aus_konfiguration.py` | MODIFY | eigene Handmengen statt Produktimporte |
| `tests/helpers/metrik_listen_scan.py` | MODIFY | vier Register-Einträge austragen |
| `tests/unit/ein_katalog_ausnahmen.json` | MODIFY | neu erzeugt |
| `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` | MODIFY | `HOECHSTSTAND` senken, Kommentar-Kette |
| `tests/tdd/test_3819_tote_reste_sperrliste.py` | CREATE | neue Verhaltenstests (RED zuerst) |
| bestehende Tests (siehe Test Plan) | MODIFY | auf Katalog-Ableitung bzw. lebenden Pfad umschreiben |
| `tests/fixtures/einstellung_gleich_mail/editor_standard.json` | MODIFY (nur falls Treiber es verlangt) | ist Test-INPUT; Treiber vorher prüfen |
| `docs/reference/api_contract.md`, `docs/adr/0127-ein-katalog-eine-verarbeitung.md`, `docs/adr/0124-was-steht-wo-eine-tabelle.md`, `docs/context/3260/inventar_python.md` | MODIFY | Doku-Nachzug |
| `docs/specs/modules/feat_3122_was_steht_wo.md`, `fix_3642_gehzeit_label.md`, `i18n_p12_python_ratsche_rest_2751.md` | MODIFY | Kopf: `superseded_by: [feat_3260_s6c_tote_reste_sperrliste (...)]` (Gegenseite zu `supersedes`, Wächter `tests/test_spec_supersedes_drift.py`); `i18n_p12` und `i18n_katalog_sprache_3021` zusätzlich auf H2-Bezug prüfen |

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/app/metric_catalog.py` (`FENSTER_METRIC_IDS`, `stellen_sperre`) | module | einzige Quelle für gesperrte Stellen (ADR-0127) |
| `tests/helpers/katalog_verarbeitung_scan.py`, `ein_katalog_ausnahmen.json` | Test-Hilfe | Ratsche "ein Katalog, eine Verarbeitung", Gleichstand je Datei und Art |
| `tests/helpers/metrik_listen_scan.py` | Test-Hilfe | Register der Metrik-Listen (#1856), darf nicht ins Leere zeigen |
| `tests/test_spec_supersedes_drift.py` | Test | Gegenseitigkeit `supersedes`/`superseded_by` (S6a) |
| `tests/tdd/test_kein_leser_liest_display_thresholds.py` | Test | muss grün bleiben |
| `tests/tdd/test_3237_golden_vier_kanaele.py`, `test_einstellung_gleich_*.py`, `test_channel_metric_matrix.py`, `test_3712_trip_telegram_achtung.py`, `test_compare_hourly_catalog_columns.py` | Test | Gleichheit vorher/nachher |
| Validatoren `email_spec_validator.py` (Orte-Mail), `briefing_mail_validator.py` (Trip-Briefing) | Hook | Renderer-Commit-Gate, gegen echte Staging-Mail |
| #3829 | Issue | Folge: Feld-Entfernung (Out of Scope) |
| #3825 | Issue | Hauptteil der Validator-Importe |

## Implementation Details

Reihenfolge (jeweils zuerst Test rot, dann Umbau):

1. **Validator zuerst:** `_soll_aus_konfiguration.py` erhält eigene Handmengen (Fenster-IDs, Stundenausschluss, Spaltensperre) und importiert die umgestellten Produktnamen nicht mehr; Validator-Lauf bleibt grün (T6, ADR-0127 Nr. 5; senkt `VALIDATOR_IMPORT`).
2. **Teil B:** H1 über `stellen_sperre(m, "hourly", ...)` ableiten (Muster S2c: Handtabelle durch Ableitung, Ratsche im selben Commit). H3 ist nur Trip (Orte-Renderer importieren `dp_to_row`/`aggregate_night_block`/`visible_cols` nicht) und gleich `stellen_sperre(., "email", "trip")`, also Alias auf `FENSTER_METRIC_IDS`. H4 bedeutet kanalübergreifend "keine Tabellenspalte" (auch Telegram, das der Katalog nicht sperrt) und ist daher nur aus `FENSTER_METRIC_IDS` ableitbar, nicht aus `stellen_sperre`; Alias. H2 vollständig entfernen. Der Importzyklus `channel_layout` und `app.metric_catalog` ist vor dem Bau zu prüfen; `channel_layout` importiert `app.models` nur unter `TYPE_CHECKING`, ein lokaler Import im Alias genügt notfalls.
3. **Teil A:** je Stelle Aufrufer erneut suchen, dann entfernen. `_determine_risk`-Testfälle (`tests/integration/test_wind_exposition_pipeline.py:210-298, 396`) werden auf den lebenden SMS-Pfad (`sms_trip`/`RiskEngine.assess_segment`) umgesetzt, nicht ersatzlos gelöscht. `test_ampel_modell_und_aufloesung.py:62` (10 auf 9 Schwellen-Metriken) und `test_cape_ampel_thresholds.py`, `test_configurable_thresholds.py` werden entsprechend umgeschrieben.
4. **Ratschen** im selben Commit wie die Umstellung nachziehen (Ausnahmeliste neu erzeugen, `HOECHSTSTAND` mit Kommentar senken, Register austragen). Ein Alias (`X = FENSTER_METRIC_IDS`) zählt für die Ratsche nicht.
5. **Doku und Spec-Köpfe** am Ende nachziehen.

## Expected Behavior

- **Input:** unveränderte Nutzerdaten und Einstellungen, einschließlich gespeichertem `sms_threshold` und `top_ort_letzter_versand`.
- **Output:** Mail-, Telegram-, SMS- und Premium-SMS-Texte zeichengleich zu vorher; `GET /api/compare/metrics` ohne die zwei H2-Felder.
- **Side effects:** keine Datenänderung an Bestandsdaten; weniger Handlisten, niedrigerer Ratschen-Stand.

## Definition of Done

Alle ACs belegt, Tests vorher rot nachgewiesen, Golden-Tests und Matrix-Tests grün, Ratsche gesenkt, Renderer-Commit-Gate erfüllt (Modus-Matrix-Test und beide Validatoren frisch grün gegen echte Staging-Mail), Adversary mit Mutations-Gegenprobe (zum Beispiel Fenstermetrik aus dem Katalog streichen, Alias auf leere Menge, `sms_threshold`-Wirkung wieder einbauen muss je einen Test rot machen), CI mit allen 6 Checks grün, ausgeliefert, Issue #3829 angelegt und in #3260 einsortiert.

## Test Plan

Politik: kein Mock-Theater (`Mock()`/`patch()`/`MagicMock`), keine Dateiinhalt-Checks als Verhaltensnachweis (Ausnahme nur `# doc-compliance-test` für die reinen Doku-Punkte). Kern-Schicht deterministisch ohne Netz; `uv run pytest` immer mit benannten Testdateien.

### Automated Tests (TDD RED)

Neue Datei `tests/tdd/test_3819_tote_reste_sperrliste.py`:

- [ ] Test 1 (AC-1): GIVEN eine im Katalog zusätzlich als Fenstergröße geführte Metrik (über die echte Katalog-Quelle, ohne Handliste anzufassen) / WHEN Trip-Stundentabelle, Orte-Stundenverlauf und Telegram-Gate (Tabellenspalten) gebaut werden / THEN erscheint sie in keiner der drei. Heute rot, weil drei Handlisten.
- [ ] Test 2 (AC-3): GIVEN dieselbe Trip-Konfiguration einmal mit und einmal ohne gespeichertes `sms_threshold` / WHEN die Trip-Mail gerendert wird / THEN ist der Text identisch; nach dem Speichern über den Schreibweg steht `sms_threshold` weiterhin im Bestand.
- [ ] Test 3 (AC-4): GIVEN `GET /api/compare/metrics` / WHEN die Antwort gelesen wird / THEN trägt kein Eintrag `hourlySelectable` oder `hourlyNotSelectableReason`; `vergleich.stunden.ausschluss.*` ist im Katalog nicht mehr aufgelöst.
- [ ] Test 4 (AC-5): GIVEN die Ratschen / WHEN sie laufen / THEN sinkt `HOECHSTSTAND` unter 380, `ein_katalog_ausnahmen.json` hat keine Funde mehr in den drei Dateien, und `test_metrik_listen_register_ratchet.py` meldet keinen Eintrag ins Leere.
- [ ] Test 5 (AC-6): GIVEN `_soll_aus_konfiguration.py` / WHEN seine Importe gelesen werden (Parser über den Quelltext, ausdrücklich Importprüfung, kein Verhaltensnachweis) / THEN nennt er keinen der umgestellten Namen aus `compare_hourly_metric_ids`/`email.helpers`; die Soll-Mengen sind gleich den Katalogmengen (Vergleich zur Laufzeit).
- [ ] Test 6 (AC-7): GIVEN die Fälle aus `_determine_risk` (Windexposition) / WHEN der lebende SMS-Pfad gerechnet wird / THEN ergeben sie dieselben Stufen wie zuvor erwartet.
- [ ] Test 7 (AC-7): GIVEN `format_trend_tokens` / WHEN aufgerufen / THEN enthält die Rückgabe die Schlüssel `precip_highlight`, `wind_highlight`, `wind_risk` nicht, und alle übrigen Schlüssel sind unverändert.

Umgeschriebene bestehende Tests (Verhalten bleibt, Bezug folgt dem Katalog): `tests/tdd/test_katalog_stellen_formen.py` (:120-158), `test_felt_night_catalog_exclusions.py` (:89-135), `tests/unit/test_vergleich_stunden_ausschluss_sprache.py`, `test_placements_aufloesung.py`, `test_placements_tabelle_endpoint.py`, `test_3373_sms_beispiel_karte.py`, `tests/unit/test_compare_hourly_catalog_columns.py`, `test_cape_ampel_thresholds.py`, `test_configurable_thresholds.py`, `test_ampel_modell_und_aufloesung.py`, `test_trip_report_formatter_v2.py`, `test_thunder_low_risk_overview.py`, `tests/integration/test_wind_exposition_pipeline.py`; Helfer `tests/helpers/hourly_columns.py`, `einstellung_gleich_mail_orte.py`; Frontend `was_steht_wo_*.test.ts`, `katalog_sprache_3021.test.ts`, `frontend/e2e/sprachwechsel.spec.ts`, `f10Pruefstand.ts`, `f5_compare_metrics.json`.

Gleichheitsnachweis ohne Umbau der Erwartung: `test_3237_golden_vier_kanaele.py`, `test_einstellung_gleich_*.py`, `test_channel_metric_matrix.py`, `test_3712_trip_telegram_achtung.py`, `test_compare_hourly_catalog_columns.py` laufen unverändert in der Erwartung grün (Goldens `golden_c.json` ohne Neuerzeugung).

## Acceptance Criteria

- **AC-1:** Given eine Metrik wird im Katalog zusätzlich als Fenstergröße geführt, ohne dass eine Liste im Renderer-Code angefasst wird / When Trip-Stundentabelle, Orte-Stundenverlauf und die Tabellenspalten des Telegram-Gates gebaut werden / Then ist sie an allen drei Stellen gesperrt (keine Spalte, kein Stundenwert).
  - Test: Test 1 mit einer synthetisch ergänzten Katalog-Metrik; heute rot, weil drei Handlisten, danach grün.
- **AC-2:** Given dieselbe Konfiguration vor und nach dem Umbau / When Trip-Mail, Orte-Mail, Telegram, SMS und Premium-SMS gerendert werden / Then sind alle Ausgaben der vier Kanäle zeichengleich zum Stand vor der Scheibe.
  - Test: bestehende Golden- und Matrix-Tests (`test_3237_golden_vier_kanaele`, `test_einstellung_gleich_*`, `test_channel_metric_matrix`, `test_3712_trip_telegram_achtung`) bleiben ohne geänderte Erwartung grün.
- **AC-3:** Given ein Trip mit und ohne gespeichertes `sms_threshold` an einer Metrik / When die Trip-Mail erzeugt wird und der Trip danach gespeichert wird / Then sind beide Mails identisch, und das gespeicherte Feld ist nach dem Speichern unverändert vorhanden.
  - Test: Test 2; zusätzlich `feld_erhalt_ohne_ausnahme.test.ts` unverändert grün.
- **AC-4:** Given ein Nutzer öffnet die Stundenauswahl des Orte-Vergleichs / When `GET /api/compare/metrics` beantwortet wird / Then fehlen `hourlySelectable` und `hourlyNotSelectableReason`, und das Frontend lädt, zeigt und speichert die Auswahl wie zuvor.
  - Test: Test 3 plus Frontend-Tests mit angepassten Fixtures (`f5_compare_metrics.json`) grün; sichtbare Texte unverändert.
- **AC-5:** Given die Ratsche "ein Katalog, eine Verarbeitung" und das Register der Metrik-Listen / When beide nach der Scheibe laufen / Then ist `HOECHSTSTAND` gesenkt und die Ausnahmeliste neu erzeugt (kein Anstieg in irgendeiner Datei), und das Register enthält keinen Eintrag, der ins Leere zeigt.
  - Test: `test_ein_katalog_eine_verarbeitung_ratsche.py` und `test_metrik_listen_register_ratchet.py` grün, Stand unter 380.
- **AC-6:** Given der Validator-Soll in `_soll_aus_konfiguration.py` / When seine Herkunft geprüft wird und die Validatoren Orte-Mail und Trip-Briefing gegen eine echte Staging-Mail laufen / Then kommt der Soll aus eigenen, von Hand geschriebenen Mengen ohne Import der entfernten oder umgestellten Produktnamen, und beide Validatoren bleiben grün.
  - Test: Test 5 und Validator-Lauf `email_spec_validator.py` / `briefing_mail_validator.py` (Exit 0) gegen Staging.
- **AC-7:** Given jeder entfernte tote Rest (CAPE-`display_thresholds`, `highlight_threshold`, `precip_highlight`/`wind_highlight`/`wind_risk`, `_determine_risk` samt Anhang, `corridor_match`, Rechnen mit `sms_threshold`) / When der Code und die Tests laufen / Then ist er entfernt, kein Aufrufer bricht, und die bisherigen `_determine_risk`-Testfälle laufen auf dem lebenden SMS-Pfad statt ersatzlos zu entfallen.
  - Test: Tests 6 und 7, `test_kein_leser_liest_display_thresholds.py`, `test_ampel_modell_und_aufloesung.py` (9 statt 10) und der gezielte Lauf der Teil-A-Testdateien grün.
- **AC-8:** Given A9 "GratSturm" und die Felder `top_ort_letzter_versand`, `sms_threshold`, `winner`/`score` / When die Scheibe ausgeliefert ist / Then bleiben der GratSturm-Pfad in der Trip-SMS, die Felder im Modell, in Bestandsdaten und im Vertrag und die Antwort von `GET /api/compare` unverändert (Entfernung ist #3829).
  - Test: `test_issue_357_358.py` und die Tests zu `GET /api/compare` unverändert grün; Bestandsfixtures mit `sms_threshold` laden weiterhin.
- **AC-9:** Given die Specs, deren Aussagen diese Scheibe überholt (`feat_3122_was_steht_wo` Nr. 5, `fix_3642_gehzeit_label`, `i18n_p12_python_ratsche_rest_2751`) / When jemand sie öffnet / Then nennt ihr Kopf `superseded_by` mit dieser Spec, und der Spec-Wächter bleibt grün.
  - Test: `tests/test_spec_supersedes_drift.py` grün.

## Known Limitations

- Das Feld `sms_threshold` bleibt bis #3829 im Modell und in den Bestandsdaten, ohne Wirkung.
- `top_ort_letzter_versand` wird weiter bei jedem Versand geschrieben, ohne Leser, bis #3829.
- `winner`/`score` bleiben in `GET /api/compare`; `ScoreToggle.svelte` und `CompareRow.score` in `types.ts` sind unbenutzt und gehören zu #3829.
- Produktionsdaten wurden nicht gezählt, weil in dieser Scheibe kein Feld entfernt wird.
- Die Begründungstexte des Stundenausschlusses (H2) entfallen ohne Ersatz, weil keine Oberfläche sie zeigt; sollte später doch ein Hinweis nötig sein, gilt der Katalog-Grund `kein_stundenwert` mit den Schlüsseln der Karte "Was steht wo".

## Risiken

- **Renderer-Commit-Gate:** Mail-Inhalt berührt (`email/helpers.py`, `trip_report.py`, `compare_hourly_metric_ids.py`); Modus-Matrix-Test und beide Validatoren müssen frisch grün sein, sonst blockt der Commit.
- **Importzyklus** `channel_layout` und `app.metric_catalog`: vor dem Bau prüfen, notfalls lokaler Import.
- **H3/H4-Bedeutung:** nicht blind auf `stellen_sperre` umstellen (H4 sperrt auch Telegram, was der Katalog nicht tut); nur Alias auf `FENSTER_METRIC_IDS`.
- **Test-Fixture** `tests/fixtures/einstellung_gleich_mail/editor_standard.json` (22 Einträge) ist Test-Input: Treiber vorher lesen, nicht anpassen, um Tests grün zu bekommen.
- **Validator-Import:** Alias oder Entfernen bricht `_soll_aus_konfiguration.py`, wenn Schritt 1 nicht zuerst kommt.
- **Aktive Gate-Config:** Die Scheibe braucht keine menschliche Sperre (override) und keine Änderung der wirksamen Gate-Config (AUTARK).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue
- **Rationale:** Setzt ADR-0127 (ein Katalog, eine Verarbeitung, Nr. 5 Validator-Soll bleibt Handkopie) um; der Nachtrag in ADR-0127 ("vier Handkopien gesperrte Stellen" ist abgebaut) ist reiner Doku-Nachzug, keine neue Entscheidung.

## Changelog

- 2026-12-06: Initial spec created (Issue #3819, Epic #3260 Schritt 6c).
