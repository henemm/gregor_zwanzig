# Kontext: #3819 – #3260 S6c: Tote Reste entfernen, gesperrte Stellen aus dem Katalog

Workflow `chore-3819-tote-reste-sperrliste` · Teil von #3260 (Schritt 6 – Aufräumen) · Stand 2026-12-06

## Auftrag

- Tote Reste entfernen (#3256 Abschnitt 5, letzte Zeile), **je Stelle erst Aufrufer prüfen**.
- Doppelte Listen zusammenführen: gesperrte Stellen (vier Handkopien) auf den Katalog.
- Validator-Soll bleibt bewusst Handkopie (T6, ADR-0127 Nr. 5).
- Für Nutzer ändert sich nichts Sichtbares. Pflicht-Nachtrag #3260 (P1–P3): Ratsche „ein Katalog, eine Verarbeitung“ darf nicht wachsen und muss schrumpfen.

Legende: (V) am Code geprüft (Explore-Agent, 2026-12-06), (A) nur angenommen. Vor dem Bau jede (A)-Stelle bestätigen.

## Teil A – Tote Reste (Befund je Kandidat)

| # | Kandidat | Urteil | Kern |
|---|---|---|---|
| 1 | CAPE-`display_thresholds` | tot, entfernbar (V) | `src/app/metric_catalog.py:552`; einzige Lesestelle `:1384-1386` (`AMPEL_METRIC_IDS`), CAPE landet dort nicht. Übrige `display_thresholds` leben, nicht anfassen. |
| 2 | `highlight_threshold` | tot, entfernbar (V) | Feld `metric_catalog.py:58`, gesetzt 401/423/483/553, nirgends gelesen. |
| 3 | `precip_highlight`/`wind_highlight`/`wind_risk` | tot, entfernbar (V) | Rückgabe-Schlüssel von `format_trend_tokens`, `src/output/renderers/email/helpers.py:1046-1163`, kein Leser. |
| 4 | `_determine_risk` | tot, entfernbar (V) | `src/output/renderers/trip_report.py:910`; mit ihm `_RISK_LABELS` (:891), Import `RiskEngine` (:56); `self._exposed_sections` (:187) und Importe `RiskType`/`RiskLevel` prüfen (A). |
| 5 | `corridor_match.py` | tot, entfernbar (V) | `src/services/corridor_match.py`, kein Aufrufer; Kommentare `src/app/loader.py:238`, `email/html.py:380`; `api_contract.md:5313, 6114` nachziehen. |
| 6 | `comparison_scoring` `winner`/`score` | teilweise (V) | Kein Renderer/Frontend liest es; einzige Ausgabe `GET /api/compare` (`api/routers/compare.py:154, 191/196`). Frontend ruft die Route nicht auf. Entfernen ändert API-Form. `api_contract.md:6140` veraltet. |
| 7 | `top_ort_letzter_versand` | teilweise (V) | Kein Leser. Wird bei jedem Versand in die Briefing-Datei geschrieben (`scheduler_dispatch_service.py:654`), Go-Struct `internal/model/compare_preset.go:36`, Vertrag an 9 Stellen, 36 Python-Tests, 1 Go-Test, 8 Frontend-Fixtures. **Persistiertes Feld.** |
| 8 | `sms_threshold` | teilweise (V) | Ohne Wirkung. Sicher tot: Kopierschritt `trip_report.py:174-181`, Parameter `sms_mention_thresholds` (Aufrufer übergeben `{}`, `helpers.py:1836` `del`), `MetricSpec.threshold` (`output/tokens/dto.py:123`). Das gespeicherte Feld ist per Vertrag „ohne Wirkung, bleibt gespeichert“ (`api_contract.md:888, 1460, 5458`; `sms_format.md:271/274`), Frontend-Test `feld_erhalt_ohne_ausnahme.test.ts` (#3020 R1) verlangt Erhalt. |
| 9 | SMS „GratSturm“ | **lebt, nicht anfassen (V)** | `sms_trip.py:132`, gelesen `:680-698`, Versandpfad live (Scheduler übergibt `exposed_sections`). Befund #3256 hier überholt. Tests `test_issue_357_358.py` u. a. |

Betroffene Tests (Teil A): `tests/unit/test_cape_ampel_thresholds.py`, `tests/unit/test_configurable_thresholds.py`, `tests/tdd/test_ampel_modell_und_aufloesung.py:62` (10 → 9), `tests/unit/test_trip_report_formatter_v2.py`, `tests/tdd/test_thunder_low_risk_overview.py`, `tests/integration/test_wind_exposition_pipeline.py:210-298, 396`, `tests/tdd/test_corridor_match.py`; zu 6: `test_sport_aware_scoring.py`, `test_issue_366_sunny_fraction.py`, `test_2796_orte_vorlage_statt_profil.py`, `tests/refactor/test_epic_129a_1_module_structure.py`. Tests, die Altes festschreiben, werden umgeschrieben, nicht umgangen (#3260).

Nebenfunde: `ScoreToggle.svelte` nur exportiert, nirgends eingebunden; `frontend/src/lib/types.ts:516` `CompareRow.score` unbenutzt; Docstring `src/app/ampel_templates.py:10`.

### Offene Zuschnitt-Fragen für die Analyse (Teil A)

- **6/7/8 berühren API-Form bzw. Bestandsdaten.** CLAUDE.md „Daten-Schema-Reworks“: Bestandsdaten bleiben erhalten, Read-Modify-Write. Frühere Praxis: `tests/tdd/test_3277_altfelder_entfernen.py` (Altfelder entfernen, RMW-Erhalt) und #3020 R1 als Vorbild lesen. Möglicher Schnitt: in dieser Scheibe nur das wirkungslose Rechnen/Schreiben/Durchkopieren entfernen, Feld-Erhalt in Bestandsdaten unberührt; oder Feld samt Migration entfernen. Technische Entscheidung des Tech Lead, keine PO-Frage, solange nichts Sichtbares sich ändert.
- Produktionsdaten wurden nicht geprüft (nur Dev-Konten ohne die Felder; Fixtures `tests/fixtures/einstellung_auslieferung/*` enthalten `sms_threshold`). Bei Feld-Entfernung vorher zählen (`sudo -n -u claude-gregor`).
- 9 („GratSturm“) fällt aus dem Umfang; im Issue vermerken, dass der Befund überholt ist.

## Teil B – Gesperrte Stellen: Katalog und Handkopien

**Katalog (V), `src/app/metric_catalog.py`:** kein Feld an `MetricDefinition`; `FENSTER_METRIC_IDS` (:1361, sechs Fenstergrößen), `stellen_sperre(metric_id, stelle, surface)` (:1406) mit Gründen `kein_stundenwert` (hourly: Fenster + `sunshine`), `keine_eigene_spalte` (email/Trip: Fenster), `kein_tageswert` (outlook), `kein_kuerzel` (sms); `karten_sperre` (:1423), `eltern_ohne_trip_kuerzel` (:1434). Aufrufer `src/services/placements.py:35,150`, `placements_view_service.py:329-334`. Weg ans Frontend: `api/routers/placements.py`, Go-Proxy ohne Metrik-Wissen, Frontend nur Grund-Schlüssel → i18n (`wasStehtWoAnsicht.ts:37-42`).

**Handkopien im Produktcode (vier, Zählung abgeleitet, in #3256 nicht einzeln benannt):**

| | Stelle | Inhalt | Abgleich mit Katalog |
|---|---|---|---|
| H1 | `src/output/renderers/compare_hourly_metric_ids.py:60` `HOURLY_EXCLUDED_METRIC_IDS` | Fenster + `sunshine` | gleich `stellen_sperre(·,"hourly",·)` |
| H2 | `compare_hourly_metric_ids.py:74-94` `HOURLY_EXCLUSION_REASON`, `_TAGESRICHTUNG_KEY`, `hourly_exclusion_reason()` | Gründe je Metrik, eigene i18n-Schlüssel `vergleich.stunden.ausschluss.*` | **weicht ab**: eigene Texte statt `kein_stundenwert`. Verbraucher nur `compare_metric_catalog.py:427-428` (`hourlySelectable`, `hourlyNotSelectableReason` in `/api/compare/metrics`); Frontend reicht nur durch (`types.ts:614f`, `compareMetricSelection.ts:28f,74-76`), keine Oberfläche gefunden (A) – wahrscheinlich tot seit #3298 |
| H3 | `src/output/renderers/email/helpers.py:98` `NO_HOURLY_COLUMN_METRIC_IDS` | Fenster | gleich `stellen_sperre(·,"email","trip")`; wirkt in `dp_to_row` ohne Flächenbezug (A: Orte-Pfade prüfen) |
| H4 | `src/output/renderers/channel_layout.py:78` `VISIBILITY_GATE_IDS` | Fenster | Bedeutung anders (kanalübergreifend „keine Tabellenspalte“, auch Telegram, das der Katalog nicht sperrt) → nur aus `FENSTER_METRIC_IDS` ableitbar, nicht aus `stellen_sperre` |

Kleiner: `src/services/placements.py:210` `OHNE_EIGENE_SPALTE` doppelt den Grund-Literal des Katalogs (:1415).

**Validator (T6, bleibt Handkopie):** `.claude/hooks/_soll_aus_konfiguration.py:96,101` **importiert** H1 und H3 (verwendet :124, 397, 411, 848). Fallen die Namen weg oder werden Alias, braucht der Validator eine eigene, von Hand geschriebene Kopie; das senkt zugleich `VALIDATOR_IMPORT` (Vorgriff auf #3825, dort Hauptteil).

**Zu klären in der Analyse:** Ist H2 samt API-Feldern `hourlySelectable`/`hourlyNotSelectableReason` tot (dann entfernen, inkl. i18n-Schlüssel) oder wird der Text irgendwo angezeigt? Nur falls ein sichtbarer Text sich ändern würde, ist es eine PO-Frage.

## Ratschen (beide im selben Commit nachziehen)

- `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` (`HOECHSTSTAND = 380`, :38), Scanner `tests/helpers/katalog_verarbeitung_scan.py`, Liste `tests/unit/ein_katalog_ausnahmen.json`. Gleichstand je Datei und Art; weniger ist rot, bis neu erzeugt: `uv run python -m tests.helpers.katalog_verarbeitung_scan --schreibe-ausnahmen`, dann `HOECHSTSTAND` mit Kommentar senken. Alias (`X = FENSTER_METRIC_IDS`) zählt nicht. Erwartung Teil B: bis −4 `ID_SAMMLUNG` (`compare_hourly_metric_ids.py` 4→2, `email/helpers.py` 9→8, `channel_layout.py` 2→1), plus Rückgänge aus Teil A (z. B. `comparison_scoring`, Schwellen).
- `tests/helpers/metrik_listen_scan.py` (#1856, Test `tests/unit/test_metrik_listen_register_ratchet.py`): registriert `VISIBILITY_GATE_IDS` (:355), `HOURLY_EXCLUDED_METRIC_IDS` (:357), `NO_HOURLY_COLUMN_METRIC_IDS` (:373), `HOURLY_EXCLUSION_REASON` (:473-478); Einträge austragen, sonst „zeigt ins Leere“.
- `tests/tdd/test_kein_leser_liest_display_thresholds.py` bleibt grün.

## Bestehende Muster (so bauen)

- #3156: Alias auf Katalog-Ableitung (`email/helpers.py:1398` `_AMPEL_CAPABLE_METRIC_IDS = AMPEL_METRIC_IDS`), Aufrufer unverändert, Register ausgetragen.
- #3260 S2c (Commit `4c316d0a0`): Handtabelle durch Ableitung ersetzt, im selben Commit Ausnahmeliste, `HOECHSTSTAND` (Kommentar-Kette), `metrik_listen_scan.py`, Tests.
- #3260 S1b: `STELLEN_ZWEI_FORMEN`, `OUTLOOK_FRIENDLY_CAPABLE` im Katalog abgeleitet (`metric_catalog.py:1284, 1378`).

## Tests, die die Sperren heute prüfen

`tests/tdd/test_katalog_stellen_formen.py:120-158` (importiert H1, H3 – anpassen), `tests/tdd/test_felt_night_catalog_exclusions.py:89-135` (H1–H3), `tests/unit/test_vergleich_stunden_ausschluss_sprache.py` (H1, H2), `tests/tdd/test_placements_aufloesung.py:348,364`, `tests/tdd/test_placements_tabelle_endpoint.py:508`, `tests/tdd/test_3373_sms_beispiel_karte.py`, `tests/unit/test_compare_hourly_catalog_columns.py`, `tests/tdd/test_channel_metric_matrix.py`, `tests/tdd/test_3712_trip_telegram_achtung.py`, `tests/tdd/test_einstellung_gleich_*.py`; Helfer `tests/helpers/hourly_columns.py:35`, `tests/helpers/einstellung_gleich_mail_orte.py:454`. Frontend: `was_steht_wo_ansicht_3373.test.ts`, `was_steht_wo_stand.test.ts`, `was_steht_wo_karte.test.ts`.

## Specs und ADRs

- `docs/adr/0127-ein-katalog-eine-verarbeitung.md` (:5, :9 „vier Handkopien gesperrte Stellen“), `docs/adr/0124-was-steht-wo-eine-tabelle.md:27`
- `docs/specs/modules/feat_3122_was_steht_wo.md` (:68, :108, :125 nennt die drei Mengen, AC-7 :213, AC-26 :273)
- `docs/specs/modules/feat_3260_s1a_ratsche_ein_katalog.md`; Vorbilder Schritt 6: `feat_3260_s6a_spec_supersedes.md`, `feat_3260_s6b_adr_dokus_nachziehen.md`. Neue Spec: `feat_3260_s6c_*` (mit `supersedes`, falls sie etwas überholt – Wächter aus S6a).
- Inventar `docs/context/3260/inventar_python.md:50, 222`

## Risiken

- **Bestandsdaten/API (6, 7, 8):** kein Replace, kein stilles Entfernen gespeicherter Felder; Zwei-Nutzer-Test bei datenbewegenden Endpoints.
- **Verhalten muss gleich bleiben:** Mail-Inhalt berührt (`email/helpers.py`, `trip_report.py`, `compare_hourly_metric_ids.py`) ⇒ Renderer-Commit-Gate: Modus-Matrix-Test und Validatoren (Orte-Mail, Trip-Briefing) frisch grün gegen echte Staging-Mail.
- **H3/H4 Bedeutungsunterschied:** nicht blind auf `stellen_sperre` umstellen; Flächenbezug prüfen.
- **Validator-Import:** Alias/Entfernen bricht `_soll_aus_konfiguration.py`, wenn nicht mitgezogen.
- **Umfang:** 7 und 8 allein ziehen 36 bzw. 22 Testdateien; ggf. in der Analyse in Kind-Scheiben schneiden (Feld-Entfernung mit Migration als eigenes Sub-Issue von #3260), statt LoC-Limit zu sprengen.

## Analysis

Stand 2026-12-06, strategische Bewertung (Plan-Agent, am Code gelesen, nichts ausgeführt) plus Entscheidungen des Tech Lead.

### Type

Rework/Aufräumen (kein Bug, kein neues Verhalten). Ausgaben aller Kanäle bleiben zeichengleich.

### Entscheidungen (Tech Lead)

- **Zuschnitt V4:** #3819 enthält A1–A5, A8 nur „Rechnen/Durchkopieren“, und Teil B vollständig. **Nicht** in #3819: Feld-Entfernung `top_ort_letzter_versand` und `sms_threshold` sowie `winner`/`score` der Antwort `GET /api/compare` → **#3829** (Sub-Issue von #3260, Muster #3277 → #3351: Code, Frontend-Schreibweg, Vertrag, Datenlauf mit Sicherung). Grund: geltende Regel „Daten-Schema-Reworks“, Vertrag „bleibt gespeichert“ (`api_contract.md:888, 1460, 5458`), aktives Gate `feld_erhalt_ohne_ausnahme.test.ts`; `GET /api/compare` ist eine lebende, gebremste Route (`internal/router/router.go:350`), Aufrufer außerhalb des Frontends nicht ausgeschlossen.
- **A9 „GratSturm“ lebt** und bleibt unberührt (Befund #3256 überholt; im Issue vermerken).
- **H2 wird entfernt** (tot, geprüft): Felder `hourlySelectable`/`hourlyNotSelectableReason` aus `/api/compare/metrics`, `HOURLY_EXCLUSION_REASON`, `_TAGESRICHTUNG_KEY`, `hourly_exclusion_reason()`, i18n-Schlüssel `vergleich.stunden.ausschluss.*` (de/en), Frontend-Durchreicher. Kein Nutzer sieht den Text (kein `.svelte`-Leser) ⇒ keine PO-Frage. Verbraucher ist nur das eigene Frontend.
- **Keine PO-Frage** in dieser Scheibe.

### Geklärte Punkte

- **H3 gilt nur für den Trip:** `dp_to_row`/`aggregate_night_block`/`visible_cols` nutzen nur Trip-Pfade (`trip_report.py:569, 645, 810`, `email/html.py:449, 657, 946, 1071`, `email/plain.py:104`, `narrow.py:289-291`); Orte-Renderer importieren sie nicht. Menge = `stellen_sperre(·,"email","trip")` = `FENSTER_METRIC_IDS`.
- **Kandidat 4:** mit `_determine_risk` (`trip_report.py:910-923`) sterben `_RISK_LABELS` (:891-908), Importe `RiskEngine` (:56), `RiskType`/`RiskLevel` (:36-37), Zuweisung `self._exposed_sections` (:187); Docstring-Kopf :11 korrigieren. `sms_trip.py:114, 631, 785-794` bleibt. `tests/integration/test_wind_exposition_pipeline.py:210-298, 396` prüft nur die tote Methode ⇒ Fälle auf den lebenden Pfad (`sms_trip`/`RiskEngine.assess_segment`) umsetzen, nicht ersatzlos löschen.

### Technical Approach

Teil A
1. CAPE-`display_thresholds` (`metric_catalog.py:552`) und Feld `highlight_threshold` (:58, 401, 423, 483, 553) entfernen; Tests `test_cape_ampel_thresholds.py`, `test_configurable_thresholds.py`, `test_ampel_modell_und_aufloesung.py:62` (10 → 9) umschreiben; Docstring `ampel_templates.py:10`.
2. `precip_highlight`/`wind_highlight`/`wind_risk` aus `format_trend_tokens` (`email/helpers.py:1008-1011, 1046-1053, 1160-1163`).
3. `_determine_risk` samt Anhang (siehe oben), Tests auf lebenden Pfad.
4. `src/services/corridor_match.py` + `tests/tdd/test_corridor_match.py` löschen; Kommentare `loader.py:238`, `email/html.py:380`; `api_contract.md:5313, 6114`.
5. `sms_threshold` nur Rechnen: Kopierschritt `trip_report.py:174-181`, Parameter `sms_mention_thresholds` (`email/html.py:1223`, `plain.py:264`, `compact.py:236`, `helpers.py:1836`), `MetricSpec.threshold` (`output/tokens/dto.py:123`). Modell-/Loader-Feld und gespeicherte Daten **bleiben** (→ #3829).

Teil B
6. Validator zuerst: `.claude/hooks/_soll_aus_konfiguration.py:96, 101` bekommt eigene, von Hand geschriebene Mengen (T6), Importe der Produktnamen entfallen (`VALIDATOR_IMPORT` sinkt).
7. H1 `HOURLY_EXCLUDED_METRIC_IDS` aus dem Katalog ableiten (über `stellen_sperre(m, "hourly", …)` bzw. im Katalog bereitgestellt); H3 `NO_HOURLY_COLUMN_METRIC_IDS` und H4 `VISIBILITY_GATE_IDS` als Alias auf `FENSTER_METRIC_IDS` (Muster #3156, `email/helpers.py:1398`); H2 entfernen; `placements.py:210` `OHNE_EIGENE_SPALTE` aus dem Katalog beziehen. Importzyklus vor dem Bau prüfen (`channel_layout` ↔ `app.metric_catalog`).
8. Im selben Commit: `ein_katalog_ausnahmen.json` neu erzeugen, `HOECHSTSTAND` (380) mit Kommentar-Kette senken, `metrik_listen_scan.py` austragen (:355, :357, :373, :473-478).
9. Doku: Spec `docs/specs/modules/feat_3260_s6c_*.md`, `api_contract.md` (:2553, 5865 H2-Felder; :5313, 6114), ADR-0127 (:5, :9), `feat_3122_was_steht_wo.md` (:68, :108, :125), `docs/context/3260/inventar_python.md:50, 222`; Specs `i18n_katalog_sprache_3021.md`, `i18n_p12_python_ratsche_rest_2751.md` auf H2-Bezug prüfen.

### Affected Files (Change Type)

- MODIFY: `src/app/metric_catalog.py`, `src/output/renderers/compare_hourly_metric_ids.py`, `compare_metric_catalog.py`, `email/helpers.py`, `email/html.py`, `email/plain.py`, `email/compact.py`, `trip_report.py`, `channel_layout.py`, `src/output/tokens/dto.py`, `src/services/placements.py`, `src/app/ampel_templates.py`, `src/app/loader.py` (Kommentar), `src/i18n/messages/{de,en}/vergleich.json`, `frontend/src/lib/types.ts`, `compareMetricSelection.ts`, `.claude/hooks/_soll_aus_konfiguration.py`, `tests/helpers/metrik_listen_scan.py`, `tests/unit/ein_katalog_ausnahmen.json`, `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`, Doku wie oben.
- DELETE: `src/services/corridor_match.py`, `tests/tdd/test_corridor_match.py`.
- Tests anpassen: siehe Listen oben; zusätzlich H2-Treiber `tests/unit/test_compare_hourly_catalog_columns.py`, `test_vergleich_stunden_ausschluss_sprache.py`, Fixture `tests/fixtures/einstellung_gleich_mail/editor_standard.json` (22 Einträge, ist Test-INPUT: Treiber vor Änderung prüfen), `frontend/e2e/sprachwechsel.spec.ts`, `f10Pruefstand.ts`, `katalog_sprache_3021.test.ts`, `f5_compare_metrics.json`.

### Scope / Risk

Etwa 25 Produktdateien, netto rund −550 Zeilen; etwa 40 Testdateien. Risiko mittel: Mail-Renderer berührt ⇒ Renderer-Commit-Gate (Modus-Matrix-Test, Validatoren Orte-Mail und Trip-Briefing frisch grün gegen echte Staging-Mail).

### Nachweis

- Gleichheit vorher/nachher: `tests/tdd/test_3237_golden_vier_kanaele.py`, `test_einstellung_gleich_*.py`, `test_channel_metric_matrix.py`, `test_3712_trip_telegram_achtung.py`, `test_compare_hourly_catalog_columns.py`; Trip-Mail mit und ohne `sms_threshold` identisch (`golden_c.json`).
- RED aus Verhaltenssicht: eine im Katalog neu als Fenstergröße geführte Metrik muss ohne weitere Pflege in Trip-Stundentabelle, Orte-Stundenverlauf und Telegram-Gate gesperrt sein (heute rot, weil drei Handlisten). Dazu Ratsche: Funde der drei Dateien unter heutigem Stand. `_determine_risk`-Fälle auf dem lebenden SMS-Pfad.

### Open Questions

Keine an den PO.
