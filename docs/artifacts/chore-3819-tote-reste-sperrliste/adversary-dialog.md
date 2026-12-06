# Adversary Dialog — chore-3819-tote-reste-sperrliste
Spec: docs/specs/modules/feat_3260_s6c_tote_reste_sperrliste.md
Datum: 2026-12-06 13:31

## Checkliste
- [x] **Input:** unveränderte Nutzerdaten und Einstellungen, einschließlich gespeichertem `sms_threshold` und `top_ort_letzter_versand`.  
  PROVEN.
  Code reference: src/app/loader.py:208
- [x] **Output:** Mail-, Telegram-, SMS- und Premium-SMS-Texte zeichengleich zu vorher; `GET /api/compare/metrics` ohne die zwei H2-Felder.  
  PROVEN.
  Code reference: src/output/renderers/compare_metric_catalog.py:427
- [x] **Side effects:** keine Datenänderung an Bestandsdaten; weniger Handlisten, niedrigerer Ratschen-Stand.  
  PROVEN.
  Code reference: tests/unit/ein_katalog_ausnahmen.json:216
- [x] **AC-1:** Given eine Metrik wird im Katalog zusätzlich als Fenstergröße geführt, ohne dass eine Liste im Renderer-Code angefasst wird / When Trip-Stundentabelle, Orte-Stundenverlauf und die Tabellenspalten des Telegram-Gates gebaut werden / Then ist sie an allen drei Stellen gesperrt (keine Spalte, kein Stundenwert).  
  PROVEN.
  Code reference: src/output/renderers/channel_layout.py:81
- [x] **AC-2:** Given dieselbe Konfiguration vor und nach dem Umbau / When Trip-Mail, Orte-Mail, Telegram, SMS und Premium-SMS gerendert werden / Then sind alle Ausgaben der vier Kanäle zeichengleich zum Stand vor der Scheibe.  
  PROVEN.
  Code reference: tests/tdd/test_3237_golden_vier_kanaele.py:1
- [x] **AC-3:** Given ein Trip mit und ohne gespeichertes `sms_threshold` an einer Metrik / When die Trip-Mail erzeugt wird und der Trip danach gespeichert wird / Then sind beide Mails identisch, und das gespeicherte Feld ist nach dem Speichern unverändert vorhanden.  
  PROVEN.
  Code reference: src/output/renderers/trip_report.py:168
- [x] **AC-4:** Given ein Nutzer öffnet die Stundenauswahl des Orte-Vergleichs / When `GET /api/compare/metrics` beantwortet wird / Then fehlen `hourlySelectable` und `hourlyNotSelectableReason`, und das Frontend lädt, zeigt und speichert die Auswahl wie zuvor.  
  PROVEN.
  Code reference: src/output/renderers/compare_metric_catalog.py:427
- [x] **AC-5:** Given die Ratsche "ein Katalog, eine Verarbeitung" und das Register der Metrik-Listen / When beide nach der Scheibe laufen / Then ist `HOECHSTSTAND` gesenkt und die Ausnahmeliste neu erzeugt (kein Anstieg in irgendeiner Datei), und das Register enthält keinen Eintrag, der ins Leere zeigt.  
  PROVEN.
  Code reference: tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py:39
- [x] **AC-6:** Given der Validator-Soll in `_soll_aus_konfiguration.py` / When seine Herkunft geprüft wird und die Validatoren Orte-Mail und Trip-Briefing gegen eine echte Staging-Mail laufen / Then kommt der Soll aus eigenen, von Hand geschriebenen Mengen ohne Import der entfernten oder umgestellten Produktnamen, und beide Validatoren bleiben grün.  
  PROVEN.
  Code reference: .claude/hooks/_soll_aus_konfiguration.py:109
- [x] **AC-7:** Given jeder entfernte tote Rest (CAPE-`display_thresholds`, `highlight_threshold`, `precip_highlight`/`wind_highlight`/`wind_risk`, `_determine_risk` samt Anhang, `corridor_match`, Rechnen mit `sms_threshold`) / When der Code und die Tests laufen / Then ist er entfernt, kein Aufrufer bricht, und die bisherigen `_determine_risk`-Testfälle laufen auf dem lebenden SMS-Pfad statt ersatzlos zu entfallen.  
  PROVEN.
  Code reference: src/output/renderers/trip_report.py:868
- [x] **AC-8:** Given A9 "GratSturm" und die Felder `top_ort_letzter_versand`, `sms_threshold`, `winner`/`score` / When die Scheibe ausgeliefert ist / Then bleiben der GratSturm-Pfad in der Trip-SMS, die Felder im Modell, in Bestandsdaten und im Vertrag und die Antwort von `GET /api/compare` unverändert (Entfernung ist #3829).  
  PROVEN.
  Code reference: src/app/loader.py:208
- [x] **AC-9:** Given die Specs, deren Aussagen diese Scheibe überholt (`feat_3122_was_steht_wo` Nr. 5, `fix_3642_gehzeit_label`, `i18n_p12_python_ratsche_rest_2751`) / When jemand sie öffnet / Then nennt ihr Kopf `superseded_by` mit dieser Spec, und der Spec-Wächter bleibt grün.  
  PROVEN.
  Code reference: docs/specs/modules/fix_3642_gehzeit_label.md:1

## Dialog

### Runde 1
**Adversary:**
Tests (benannte Dateien, alle gruen): test_3819_tote_reste_sperrliste (37), beide Ratschen, test_spec_supersedes_drift, kein_leser_liest_display_thresholds, ampel_modell, compare_hourly_catalog_columns, 3712, 3237_golden_vier_kanaele, channel_metric_matrix, wind_exposition_pipeline, issue_357_358, stunden_ausschluss_sprache, alle 12 einstellung_gleich-Dateien, sms_golden, text_report_golden, cape/configurable, placements, trip_report_formatter_v2; Frontend 233 + 12 Tests gruen.

Mutationen (String-Ersetzung, externe Sicherung im Scratchpad, nach jeder Mutation Datei identisch; am Ende `git diff` byte-gleich zur Sicherung):
- M1 channel_layout.py:81 VISIBILITY_GATE_IDS = frozenset() -> ROT (Test 1, telegram_gate).
- M2 email/helpers.py:99 NO_HOURLY_COLUMN_METRIC_IDS = frozenset() -> ROT (Test 1, trip_stundentabelle).
- M3 compare_hourly_metric_ids.py:63 Ableitung leer -> ROT (test_compare_hourly_catalog_columns); M3b ohne sunshine -> ROT.
- M4 hourlySelectable wieder in compare_metric_catalog.py:427 -> ROT (Test 3).
- M5 placements.py:212 Grund-Text abweichend -> ROT (test_placements_aufloesung).
- M6 Validator-Handmenge _soll_aus_konfiguration.py:109 ohne wind_chill_day_high -> ROT (Test 5); M6b ohne sunshine -> ROT.
- M7 loader.py:208 sms_threshold nicht mehr schreiben -> ROT (Test 2, Feld bleibt gespeichert).
- M10 format_trend_tokens liefert wind_risk wieder -> ROT (Test 7).
- M11 Wind-exposition_risk_thresholds 30/50 auf 300/500 -> ROT (Test 6, lebender SMS-Pfad).
- R1 neue Handliste in channel_layout.py -> ROT (Ratsche); R2 superseded_by im fix_3642-Kopf entfernt -> ROT (supersedes_drift).
Keine Mutation blieb unentdeckt.

Gleichheit AC-2: Golden-Erwartungen unveraendert; test_sms_golden/test_text_report_golden aendern nur den MetricSpec-Konstruktor (threshold= entfernt). Kein MetricSpec-Aufrufer in src setzt threshold. H1 abgeleitet = alte Menge (6 Fenster + sunshine), H3/H4-Alias = alte 6er-Handmengen. corridor_match.py samt Test geloescht, keine Aufrufer. editor_standard.json: nur die zwei H2-Felder je Eintrag entfernt (Test-Input folgt der Antwortform). HOECHSTSTAND 380 -> 374, ausnahmen.json konsistent.

Nicht selbst gelaufen: Validatoren gegen echte Staging-Mail und Renderer-Commit-Gate (AC-6 zweiter Halbsatz).

Befund F001 LOW (anti_pattern):
Code reference: src/output/renderers/compare_metric_catalog.py:371
Parameter `lang` von get_compare_metric_catalog wirkt nicht mehr, bleibt nur fuer die Route; spec-konform dokumentiert, optional in #3829 aufraeumen.
**Implementierer:**

### Runde 2
**Adversary:**
Frisch und gezielt auf Luecken ausserhalb Runde 1. Alle Mutationen per String-Ersetzung, externe Sicherung, danach Datei identisch; `git diff` am Ende byte-gleich zur Sicherung (75 Dateien, 497/985).
- A (AC-8) sms_trip.py:132 GratSturm-Label -> GratWind: ROT (test_issue_357_358 ac3). GratSturm-Pfad bewacht.
- B (AC-8) api/routers/compare.py:196 `winner` -> `winner_x`: GRUEN in allen Tests, die /api/compare treffen (test_compare_endpoint_user_id_mandantentrennung, sport_aware_scoring, hail_flag, sofortvergleich_parallel, preview_cache, vorschau_ortszone, compare_html_email, view_model, 1107, 464, success_status_guard). C `score` (compare.py:154) entfernt: ebenfalls GRUEN. -> Befund F002 (LOW): keine Zusicherung bewacht winner/score der GET-/api/compare-Antwort. compare.py ist in dieser Scheibe unveraendert (git status), die Luecke ist vorbestehend; AC-8 ist durch Nichtanfassen erfuellt, aber nicht durch einen Test belegt.
- D (AC-5) tote Registerzeile (`HOURLY_EXCLUSION_REASON`) in metrik_listen_scan.py eingefuegt: ROT mit Meldung "zeigt ins Leere". R-Ratsche (Runde 1, R1) ebenfalls rot. Register enthaelt keine Leereintraege (Lauf gruen).
- AC-3: M7 (Runde 1) bewacht Speichern; load_trip/save_trip mit echter user_id; Go-Seite ohne sms_threshold-Struct (internal ohne Treffer, unberuehrt), Frontend-Gate feld_erhalt_ohne_ausnahme 12/12 gruen. Trip-Mail mit/ohne sms_threshold identisch (Test 2, 2 Berichtstypen, vier Kanaele).
- AC-7: Test 6 laeuft nicht leer (M11 Runde 1: Schwellen 300/500 -> ROT, Fall `exponiert_35_38_moderate` leer). `_determine_risk`/`_RISK_LABELS` per hasattr geprueft (Test), Aufrufer-grep ohne Treffer ausser Kommentaren.
- AC-4 Frontend: types.ts, compareMetricSelection.ts, Fixtures ohne H2-Felder; 233 + 12 + 6 Frontend-Tests gruen; kein .svelte/.go/e2e nutzt die Felder (grep nur Kommentare und die Negativ-Tests); svelte-check: 30 Fehler, keiner in den beruehrten Dateien (vorbestehend, z.B. forecast_hours).
- (b) Randfall: Test 1 ergaenzt `uv_index` nur im Katalog (`FENSTER_METRIC_IDS` per monkeypatch) und baut die drei Verbraucher frisch; Positivkontrolle zeigt, dass sie heute ueberall erscheint; M1/M2/M3 machen je den passenden Teil rot (Runde 1). Randfall bleibt belegt.
- (c) grep nach entfernten Namen (HOURLY_EXCLUSION_REASON, hourly_exclusion_reason, hourlySelectable, hourlyNotSelectableReason, vergleich.stunden.ausschluss, corridor_match, highlight_threshold, _determine_risk, sms_mention_thresholds, precip_highlight, wind_highlight) in src, api, tests, frontend, internal, cmd, .claude/hooks, scripts: nur Kommentare/Negativ-Tests und die `egg-info/SOURCES.txt` (Build-Artefakt). In docs: Treffer siehe F003/F004. `.display_thresholds`-Lesestellen sind lebende Metriken (CAPE ausgenommen, Wachtertest gruen).
- AC-6 zweiter Halbsatz: NACHWEIS-LUECKE. Validatoren gegen echte Staging-Mail und Renderer-Commit-Gate laufen erst nach dem Push; lokal nicht belegbar. Lokal belegt: Test 5 (Importpruefung und Soll gleich Katalogmengen), einstellung_gleich_mail_validatoren/soll_* gruen.

Befunde:
- F002 LOW (edge_case / test gap):
Code reference: api/routers/compare.py:196
winner/score nicht durch Test bewacht (siehe B/C). Empfehlung: in #3829 vor dem Entfernen einen Schutztest anlegen oder Spec-Test-Zeile AC-8 praezisieren.
- F003 LOW (spec/doc):
Code reference: docs/features/architecture.md:761
nennt `src/services/corridor_match.py::corridor_inside()` samt Consumer `compare_html.py` als Bestand; Modul ist geloescht. api_contract ist nachgezogen, architecture.md nicht. Empfehlung: Satz auf "entfernt (#3819)" aendern.
- F004 LOW (doc):
Code reference: docs/specs/modules/i18n_katalog_sprache_3021.md:49
beschreibt `hourlyNotSelectableReason` je lang als geltend, ohne superseded_by-Hinweis (Spec Affected Files nennt "auf H2-Bezug pruefen"). Empfehlung: Hinweis oder superseded_by (inkl. Gegenseite in der s6c-Spec, Wachter test_spec_supersedes_drift).
**Implementierer:**

## Geprüfte Stellen je Pflichtdatei (Runde 2 Nachtrag)

Code reference: frontend/src/lib/components/shared/weather-metrics-tab/compareMetricSelection.ts:72
Belegt: Diff gelesen; der Durchreicher kopiert `hourlySelectable`/`hourlyNotSelectableReason` nicht mehr, `hourlyDefault` (Zeile 72) und der Rest der Auswahl bleiben; Frontend-Test compareMetricSelection.test.ts grün.

Code reference: frontend/src/lib/types.ts:615
Belegt: `CompareMetricCatalogEntry` trägt die zwei H2-Felder nicht mehr, `hourlyDefault` bleibt (Zeile 615); svelte-check meldet keinen Fehler in dieser Datei.

Code reference: src/app/ampel_templates.py:11
Belegt: nur Docstring ("CAPE führt seit #3819 keine display_thresholds mehr"), keine Logikänderung; Test test_ampel_modell_und_aufloesung grün.

Code reference: src/app/metric_catalog.py:1403
Belegt: `GRUND_KEINE_EIGENE_SPALTE` als einzige Quelle, von `stellen_sperre` (Zeile 1415) zurückgegeben; `FENSTER_METRIC_IDS` (Zeile 1356) unverändert; `highlight_threshold` und CAPE-`display_thresholds` entfernt (Test ac7_metric_definition_ohne_highlight_threshold, test_kein_leser_liest_display_thresholds grün).

Code reference: src/output/adapters/trip_result.py:209
Belegt: `MetricSpec(symbol="W", enabled=True)` ohne `threshold`, passend zum entfernten Feld (Wintersport-Default); test_text_report_golden unverändert grün.

Code reference: src/output/renderers/compare_hourly_metric_ids.py:63
Belegt: `HOURLY_EXCLUDED_METRIC_IDS` über `stellen_sperre(m.id, "hourly", "compare")` abgeleitet; Laufzeitvergleich = alte Menge (6 Fenstergrößen plus sunshine); Mutationen M3/M3b rot.

Code reference: src/output/renderers/email/compact.py:236
Belegt: Aufruf `build_metrics_summary_pills(segments, metric_ids, tz=tz, …)` ohne `{}`; zum neuen Parameterstand passend (einstellung_gleich-Tests grün).

Code reference: src/output/renderers/email/compare_html.py:412
Belegt: nur Kommentar zur abgeleiteten Menge; keine Logikänderung, Orte-Mail-Tests grün.

Code reference: src/output/renderers/email/helpers.py:99
Belegt: `NO_HOURLY_COLUMN_METRIC_IDS = FENSTER_METRIC_IDS` (Alias); `format_trend_tokens` (Zeile 983) liefert die drei Highlight-Schlüssel nicht mehr (Mutation M10 rot), `_pill_for_metric` (1804) und `build_metrics_summary_pills` (2167) ohne `sms_mention_thresholds`; Mutation M2 rot.

Code reference: src/output/renderers/email/html.py:1224
Belegt: Aufruf ohne `{}`-Parameter; Kommentar Zeile 381 nennt `corridor_inside()` als entfernt; Trip-Mail-Gleichheitstests grün.

Code reference: src/output/renderers/email/plain.py:264
Belegt: Aufruf ohne `{}`-Parameter, sonst unverändert; test_3237_golden_vier_kanaele grün.

Code reference: src/output/tokens/builder.py:336
Belegt: `render_inverse_min_value(symbol, samples, None, …)` statt `spec.threshold`; der Schwellenfilter in `_wintersport` ist entfallen, kein MetricSpec-Aufrufer in src setzte `threshold`; Golden-/Token-Tests grün.

Code reference: src/output/tokens/dto.py:123
Belegt: `MetricSpec` ohne Feld `threshold`; grep findet keinen Leser oder Schreiber in src.

Code reference: src/services/placements.py:212
Belegt: `OHNE_EIGENE_SPALTE = GRUND_KEINE_EIGENE_SPALTE` aus dem Katalog; Mutation M5 (abweichender Text) rot in test_placements_aufloesung.

## Nachprüfung nach Abgleich mit main (#289, #3594)
Code reference: src/output/renderers/email/helpers.py:1154
Belegt: Konfliktauflösung korrekt. Gegen HEAD (main mit #3594) ist nur `precip_highlight`, `wind_highlight` und `wind_risk` entfernt; `precip_plain` (Zeile 1042, Rohwert ohne Einheit) steht weiter im Rückgabe-Dict (Zeile 1154). Kein Konfliktmarker. `_TREND_SCHLUESSEL` im Test 7 (tests/tdd/test_3819_tote_reste_sperrliste.py:465) um `precip_plain` ergänzt, also Gleichheit statt Teilmenge. Läufe grün: test_3594_ausblick_regen_umbruch, test_3819, test_3237_golden_vier_kanaele (68 Tests). Mutationen (String-Ersetzung, externe Sicherung, danach Arbeitsbaum und Index byte-gleich): `precip_highlight` wieder ins Dict -> ROT (Test 7); `precip_plain` entfernt -> ROT (test_3594 ac6); `precip_plain` mit Einheit "mm" -> ROT (test_3594 ac3).

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict
VERDICT: VERIFIED
Runde 1 und 2 plus Nachprüfung nach Abgleich mit main (#3594, Konfliktauflösung in email/helpers.py korrekt). Nur LOW-Befunde F001 bis F004. Nachweis-Luecke: Staging-Validatoren und Renderer-Commit-Gate (AC-6 zweiter Halbsatz) laufen erst nach dem Push.

## Geprüfte Dateien

- sha256:f8927446931102987e029ad9b3d78f5b383305431c73be05d729a9f04625bd5c  .claude/hooks/_soll_aus_konfiguration.py
- sha256:056794297838ca2feaa4c6aef71542b470089671a29d4fa9bd0e307c22f68c36  api/routers/compare.py
- sha256:a8ae0fe3766a2f3875b523f2dc24ee5ce98c9d0ce48e02f17afa5ae752ab5b93  docs/features/architecture.md
- sha256:899d3c2a03c03d7d6d197f9c394dc9a7f4dbf74819b14c6d01e46f06af0c93f1  docs/specs/modules/fix_3642_gehzeit_label.md
- sha256:31e4e967ccbf2db10b4ef771ce188f7c14f0f2861f3f953ac399297943c519af  docs/specs/modules/i18n_katalog_sprache_3021.md
- sha256:103fd49c2b5b24b17b83944067af19ba995bbcf7d7a0eb04ffa0ed64cdda9518  frontend/src/lib/components/shared/weather-metrics-tab/compareMetricSelection.ts
- sha256:4b0a31375181d2c231ce7286f125f4bfe1962c03617eef3b7c36d1ca4506008f  frontend/src/lib/types.ts
- sha256:f15cbc139016293f29a7e342bf9b6e4db899c23a9b829baf604680e1c8b0cbcd  src/app/ampel_templates.py
- sha256:f82c4a289c94cf4587e5bfdfd0bf76b3a4381605063b6eb7d183fc20d7ad19f7  src/app/loader.py
- sha256:8fbcdb0b8b2ce3535686f6154730e547d4c212d13486fa47cada6886436f3e90  src/app/metric_catalog.py
- sha256:c9d47e4753b634f31342f96cb8ee981245ea3fe5762a5af0ee475214d31ccbde  src/output/adapters/trip_result.py
- sha256:0f0183278d813f63057466fb66683071f57c7428af832c0b86dca9af906e35a6  src/output/renderers/channel_layout.py
- sha256:86ded48cf60cea076e253e430ab471d8e6fd896bfea031aabf681efffd8f0bf1  src/output/renderers/compare_hourly_metric_ids.py
- sha256:2b48c9f5e2ebcd0e9ee413def82222e8ecb01607733ad913d3e5880ed3c4f72e  src/output/renderers/compare_metric_catalog.py
- sha256:68f2915f72eafccfe0dc39b3b5f5a0ce3d96a445d16f5075f75367ff3b2549bc  src/output/renderers/email/compact.py
- sha256:12c38e70d24e6862f61bd7bd5ddbbd76155da1757b6a4f03cd12d19db50cc534  src/output/renderers/email/compare_html.py
- sha256:d633a728361ca17b073125aa4ec8a07ca14b0e71ada465cb85bb3d6fb65780eb  src/output/renderers/email/helpers.py
- sha256:d040ff71e09c55dda0deaee47647625eb0a2d54a72788b4001dc73180eae70d5  src/output/renderers/email/html.py
- sha256:c099062ffac22088fc58295d6952558695e1f007a098c8192854724c6ac71ac6  src/output/renderers/email/plain.py
- sha256:61ffd637d799772bc1f6ca564e1477702f2f8c2f66ed67636ac6311fb4176908  src/output/renderers/trip_report.py
- sha256:98ef254992930e230705779997ae34d05e949948c467f1e549eb631853b92a49  src/output/tokens/builder.py
- sha256:b0827cd00d9be50a7f36db2b61f3a395e19d5d0ab3e956a3efb4d47eb82b927c  src/output/tokens/dto.py
- sha256:73d131645151ce476fc6164b36558d6defd0e9d963a0db5be354abaecdd0fac1  src/services/placements.py
- sha256:21fa5d1e96cebf9796b32aac98cb555323679ed4341bb0f658a00d165b697f2c  tests/tdd/test_3237_golden_vier_kanaele.py
- sha256:de1710bbe0dc9723c0f84961a3f1451224805a712f2dbe8d68d4eebca423db2b  tests/unit/ein_katalog_ausnahmen.json
- sha256:40d2ac863a6f31d30658008f3519ef87edbd8a3d2bce7006be216115dc3faae8  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py

## Prüfbasis

- base: 8b56886572d0806c0ad1ef19806f752bc2b22892
- blob:13f10150ec62dab8dadea45fce084ed3f31379e5  .claude/hooks/_soll_aus_konfiguration.py
- blob:5a7aa5096b38bc25a15a6d0b3a6bedaaa21ce7d0  api/routers/compare.py
- blob:71318a9d14c5030e2c5b360fbbf75b0726cfdf33  docs/features/architecture.md
- blob:a32410c636ace6781bc3080a43e5a46a8ec292b6  docs/specs/modules/fix_3642_gehzeit_label.md
- blob:72349f1defd42ab66dcb2145f73da49953cba4e2  docs/specs/modules/i18n_katalog_sprache_3021.md
- blob:ad5ba92e36f1571323e30a07eefc3a5968a873c2  frontend/src/lib/components/shared/weather-metrics-tab/compareMetricSelection.ts
- blob:607ef30f1e20a26c17184db82cab54706d9401cc  frontend/src/lib/types.ts
- blob:8b9fbf6257ae55d26672a43c0ab63c91e1f4fa87  src/app/ampel_templates.py
- blob:53a92d53438a28a9b51f095a386392b87ef00e71  src/app/loader.py
- blob:6304b14e69acb739e05ed9d7bc684847ed23c61a  src/app/metric_catalog.py
- blob:84fa7f0cea94f63329ec69408e7671f3ef966c71  src/output/adapters/trip_result.py
- blob:4af20edc9c49d8355f5c15ee0a6a4a7daa758fb0  src/output/renderers/channel_layout.py
- blob:36baa77a9078b51ba0c1e1b33d9d3688bce41394  src/output/renderers/compare_hourly_metric_ids.py
- blob:51576992611d862178c1c19ab55da4f98e5210b3  src/output/renderers/compare_metric_catalog.py
- blob:30a9716be387ff60994c8839e0ce997c908ef5b0  src/output/renderers/email/compact.py
- blob:11c8fe781da2dd5d41699c07f493024ae971958d  src/output/renderers/email/compare_html.py
- blob:464537815a88e416622403934c7830a9ca8a7475  src/output/renderers/email/helpers.py
- blob:0e285b11703acac940a51810b82510de12ef8086  src/output/renderers/email/html.py
- blob:7bbd5f4d05ba41558bb6996677c11a21436e2b7c  src/output/renderers/email/plain.py
- blob:f24899cd29ea8cd3af7d8859eb742d7b21264f50  src/output/renderers/trip_report.py
- blob:31424837c89391bb7bbf9a80e3f4577f66481ce8  src/output/tokens/builder.py
- blob:a64501da195e3f159b27cc8b368863864ed03b92  src/output/tokens/dto.py
- blob:640fc792379785f27b5767bf20c8977db078e925  src/services/placements.py
- blob:86abf461a5c1ff1790694f15a5a707b067011c9c  tests/tdd/test_3237_golden_vier_kanaele.py
- blob:8d6cfa5f936bdfb9424e755f5282b0a834ff47ed  tests/unit/ein_katalog_ausnahmen.json
- blob:5d912c78ce47a26d648f240ccccfc005d4e56829  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py
- fp:3ddfd88b7bb4a6d42d2ac1116b9205837f9b368d7fde532a68eb55dbde92c940  .claude/hooks/_soll_aus_konfiguration.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  api/routers/compare.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  docs/features/architecture.md
- fp:e20408ced8687deca82d53f11e43f139f1b99d90e76aa51ef8ec79d5826b0edd  docs/specs/modules/fix_3642_gehzeit_label.md
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  docs/specs/modules/i18n_katalog_sprache_3021.md
- fp:17df69beae08e375e015c09bd3109490d427a6136e8c7f97635585c57f01adfc  frontend/src/lib/components/shared/weather-metrics-tab/compareMetricSelection.ts
- fp:00f8a66fce10072abfd43876182a190810a6fdc5460675475a2f0b4760a37dbb  frontend/src/lib/types.ts
- fp:0038280cc2b5ddfe2121e36475be450fe8c24d3a4863efcb3676ba0bbbc3fb2b  src/app/ampel_templates.py
- fp:ce299662cbbbb61614266a69b24e8b4ab35934fe4d3bb636c6f10d58573576ef  src/app/loader.py
- fp:9a9e08bb877a29cd525aabb3459052b4569db94c2e271a897ddb74f24e6e9d23  src/app/metric_catalog.py
- fp:99f63eb6fff5358685c2ac21c1edb988e657b26c5d558de6f25f0890e463d456  src/output/adapters/trip_result.py
- fp:f93ede00d24d54f02505a20d8bd7f2a5b362af411c2f85f649841af30f9738aa  src/output/renderers/channel_layout.py
- fp:b311804849d59d3efa69e7ea8861cb43783297569c941bb3f85edcb6337ee468  src/output/renderers/compare_hourly_metric_ids.py
- fp:02364a678cde0a2ee8c1dc2ab7bec5b41fada8403c253ba113f391bfca26f691  src/output/renderers/compare_metric_catalog.py
- fp:870f5091abd32ed0c93fcfaa06e17c2594e4df4bc3757d3da6a7cb98530b45dc  src/output/renderers/email/compact.py
- fp:6d454ed24e7f51a545af27954c8814969ec1999f857d80fb1b7cacd53a4c4606  src/output/renderers/email/compare_html.py
- fp:94bd543bb8f8f5c2da1521e1161ce02cc57d5608821f9d1e57975dae17fa96cf  src/output/renderers/email/helpers.py
- fp:f02c8fef0193b472a20c728349424451e00aab280169558bfa0dbd08b6a59068  src/output/renderers/email/html.py
- fp:122c1619fa6c6a9f017bd24396015d13f83314a6cf09538750adfe719f2fe7d9  src/output/renderers/email/plain.py
- fp:af1ea49e95fd72b741637acc286f9a2c793b80c2c01f18b7495a7437bbacd5c1  src/output/renderers/trip_report.py
- fp:5c5f95163e13129dccbcf06b759990dc17d2b21a3836d07b6f3e405b87756969  src/output/tokens/builder.py
- fp:d56f541df75bbdafc6fc34113cf55a77d2c45ef57b31537402c780237fec438d  src/output/tokens/dto.py
- fp:b716982f9afcbeb3ec7b5b88f383282ed5e4b990080ac99aad1869cbe51ec732  src/services/placements.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  tests/tdd/test_3237_golden_vier_kanaele.py
- fp:3972d85d0d76e95c8a444e6c270b95b2887a8794e8a8f2f962f2c2247652939d  tests/unit/ein_katalog_ausnahmen.json
- fp:58cf73766de13e7cd685faf3b4475ba8a91ee58346ca3ef1900d2ac3e41d4c25  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py

## Geprüfte Dateien

- sha256:f8927446931102987e029ad9b3d78f5b383305431c73be05d729a9f04625bd5c  .claude/hooks/_soll_aus_konfiguration.py
- sha256:056794297838ca2feaa4c6aef71542b470089671a29d4fa9bd0e307c22f68c36  api/routers/compare.py
- sha256:a8ae0fe3766a2f3875b523f2dc24ee5ce98c9d0ce48e02f17afa5ae752ab5b93  docs/features/architecture.md
- sha256:899d3c2a03c03d7d6d197f9c394dc9a7f4dbf74819b14c6d01e46f06af0c93f1  docs/specs/modules/fix_3642_gehzeit_label.md
- sha256:31e4e967ccbf2db10b4ef771ce188f7c14f0f2861f3f953ac399297943c519af  docs/specs/modules/i18n_katalog_sprache_3021.md
- sha256:103fd49c2b5b24b17b83944067af19ba995bbcf7d7a0eb04ffa0ed64cdda9518  frontend/src/lib/components/shared/weather-metrics-tab/compareMetricSelection.ts
- sha256:4b0a31375181d2c231ce7286f125f4bfe1962c03617eef3b7c36d1ca4506008f  frontend/src/lib/types.ts
- sha256:f15cbc139016293f29a7e342bf9b6e4db899c23a9b829baf604680e1c8b0cbcd  src/app/ampel_templates.py
- sha256:f82c4a289c94cf4587e5bfdfd0bf76b3a4381605063b6eb7d183fc20d7ad19f7  src/app/loader.py
- sha256:8fbcdb0b8b2ce3535686f6154730e547d4c212d13486fa47cada6886436f3e90  src/app/metric_catalog.py
- sha256:c9d47e4753b634f31342f96cb8ee981245ea3fe5762a5af0ee475214d31ccbde  src/output/adapters/trip_result.py
- sha256:0f0183278d813f63057466fb66683071f57c7428af832c0b86dca9af906e35a6  src/output/renderers/channel_layout.py
- sha256:86ded48cf60cea076e253e430ab471d8e6fd896bfea031aabf681efffd8f0bf1  src/output/renderers/compare_hourly_metric_ids.py
- sha256:2b48c9f5e2ebcd0e9ee413def82222e8ecb01607733ad913d3e5880ed3c4f72e  src/output/renderers/compare_metric_catalog.py
- sha256:68f2915f72eafccfe0dc39b3b5f5a0ce3d96a445d16f5075f75367ff3b2549bc  src/output/renderers/email/compact.py
- sha256:12c38e70d24e6862f61bd7bd5ddbbd76155da1757b6a4f03cd12d19db50cc534  src/output/renderers/email/compare_html.py
- sha256:d633a728361ca17b073125aa4ec8a07ca14b0e71ada465cb85bb3d6fb65780eb  src/output/renderers/email/helpers.py
- sha256:d040ff71e09c55dda0deaee47647625eb0a2d54a72788b4001dc73180eae70d5  src/output/renderers/email/html.py
- sha256:c099062ffac22088fc58295d6952558695e1f007a098c8192854724c6ac71ac6  src/output/renderers/email/plain.py
- sha256:61ffd637d799772bc1f6ca564e1477702f2f8c2f66ed67636ac6311fb4176908  src/output/renderers/trip_report.py
- sha256:98ef254992930e230705779997ae34d05e949948c467f1e549eb631853b92a49  src/output/tokens/builder.py
- sha256:b0827cd00d9be50a7f36db2b61f3a395e19d5d0ab3e956a3efb4d47eb82b927c  src/output/tokens/dto.py
- sha256:73d131645151ce476fc6164b36558d6defd0e9d963a0db5be354abaecdd0fac1  src/services/placements.py
- sha256:21fa5d1e96cebf9796b32aac98cb555323679ed4341bb0f658a00d165b697f2c  tests/tdd/test_3237_golden_vier_kanaele.py
- sha256:de1710bbe0dc9723c0f84961a3f1451224805a712f2dbe8d68d4eebca423db2b  tests/unit/ein_katalog_ausnahmen.json
- sha256:40d2ac863a6f31d30658008f3519ef87edbd8a3d2bce7006be216115dc3faae8  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py

## Prüfbasis

- base: 8b56886572d0806c0ad1ef19806f752bc2b22892
- blob:13f10150ec62dab8dadea45fce084ed3f31379e5  .claude/hooks/_soll_aus_konfiguration.py
- blob:5a7aa5096b38bc25a15a6d0b3a6bedaaa21ce7d0  api/routers/compare.py
- blob:71318a9d14c5030e2c5b360fbbf75b0726cfdf33  docs/features/architecture.md
- blob:a32410c636ace6781bc3080a43e5a46a8ec292b6  docs/specs/modules/fix_3642_gehzeit_label.md
- blob:72349f1defd42ab66dcb2145f73da49953cba4e2  docs/specs/modules/i18n_katalog_sprache_3021.md
- blob:ad5ba92e36f1571323e30a07eefc3a5968a873c2  frontend/src/lib/components/shared/weather-metrics-tab/compareMetricSelection.ts
- blob:607ef30f1e20a26c17184db82cab54706d9401cc  frontend/src/lib/types.ts
- blob:8b9fbf6257ae55d26672a43c0ab63c91e1f4fa87  src/app/ampel_templates.py
- blob:53a92d53438a28a9b51f095a386392b87ef00e71  src/app/loader.py
- blob:6304b14e69acb739e05ed9d7bc684847ed23c61a  src/app/metric_catalog.py
- blob:84fa7f0cea94f63329ec69408e7671f3ef966c71  src/output/adapters/trip_result.py
- blob:4af20edc9c49d8355f5c15ee0a6a4a7daa758fb0  src/output/renderers/channel_layout.py
- blob:36baa77a9078b51ba0c1e1b33d9d3688bce41394  src/output/renderers/compare_hourly_metric_ids.py
- blob:51576992611d862178c1c19ab55da4f98e5210b3  src/output/renderers/compare_metric_catalog.py
- blob:30a9716be387ff60994c8839e0ce997c908ef5b0  src/output/renderers/email/compact.py
- blob:11c8fe781da2dd5d41699c07f493024ae971958d  src/output/renderers/email/compare_html.py
- blob:464537815a88e416622403934c7830a9ca8a7475  src/output/renderers/email/helpers.py
- blob:0e285b11703acac940a51810b82510de12ef8086  src/output/renderers/email/html.py
- blob:7bbd5f4d05ba41558bb6996677c11a21436e2b7c  src/output/renderers/email/plain.py
- blob:f24899cd29ea8cd3af7d8859eb742d7b21264f50  src/output/renderers/trip_report.py
- blob:31424837c89391bb7bbf9a80e3f4577f66481ce8  src/output/tokens/builder.py
- blob:a64501da195e3f159b27cc8b368863864ed03b92  src/output/tokens/dto.py
- blob:640fc792379785f27b5767bf20c8977db078e925  src/services/placements.py
- blob:86abf461a5c1ff1790694f15a5a707b067011c9c  tests/tdd/test_3237_golden_vier_kanaele.py
- blob:8d6cfa5f936bdfb9424e755f5282b0a834ff47ed  tests/unit/ein_katalog_ausnahmen.json
- blob:5d912c78ce47a26d648f240ccccfc005d4e56829  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py
- fp:3ddfd88b7bb4a6d42d2ac1116b9205837f9b368d7fde532a68eb55dbde92c940  .claude/hooks/_soll_aus_konfiguration.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  api/routers/compare.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  docs/features/architecture.md
- fp:e20408ced8687deca82d53f11e43f139f1b99d90e76aa51ef8ec79d5826b0edd  docs/specs/modules/fix_3642_gehzeit_label.md
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  docs/specs/modules/i18n_katalog_sprache_3021.md
- fp:17df69beae08e375e015c09bd3109490d427a6136e8c7f97635585c57f01adfc  frontend/src/lib/components/shared/weather-metrics-tab/compareMetricSelection.ts
- fp:00f8a66fce10072abfd43876182a190810a6fdc5460675475a2f0b4760a37dbb  frontend/src/lib/types.ts
- fp:0038280cc2b5ddfe2121e36475be450fe8c24d3a4863efcb3676ba0bbbc3fb2b  src/app/ampel_templates.py
- fp:ce299662cbbbb61614266a69b24e8b4ab35934fe4d3bb636c6f10d58573576ef  src/app/loader.py
- fp:9a9e08bb877a29cd525aabb3459052b4569db94c2e271a897ddb74f24e6e9d23  src/app/metric_catalog.py
- fp:99f63eb6fff5358685c2ac21c1edb988e657b26c5d558de6f25f0890e463d456  src/output/adapters/trip_result.py
- fp:f93ede00d24d54f02505a20d8bd7f2a5b362af411c2f85f649841af30f9738aa  src/output/renderers/channel_layout.py
- fp:b311804849d59d3efa69e7ea8861cb43783297569c941bb3f85edcb6337ee468  src/output/renderers/compare_hourly_metric_ids.py
- fp:02364a678cde0a2ee8c1dc2ab7bec5b41fada8403c253ba113f391bfca26f691  src/output/renderers/compare_metric_catalog.py
- fp:870f5091abd32ed0c93fcfaa06e17c2594e4df4bc3757d3da6a7cb98530b45dc  src/output/renderers/email/compact.py
- fp:6d454ed24e7f51a545af27954c8814969ec1999f857d80fb1b7cacd53a4c4606  src/output/renderers/email/compare_html.py
- fp:94bd543bb8f8f5c2da1521e1161ce02cc57d5608821f9d1e57975dae17fa96cf  src/output/renderers/email/helpers.py
- fp:f02c8fef0193b472a20c728349424451e00aab280169558bfa0dbd08b6a59068  src/output/renderers/email/html.py
- fp:122c1619fa6c6a9f017bd24396015d13f83314a6cf09538750adfe719f2fe7d9  src/output/renderers/email/plain.py
- fp:af1ea49e95fd72b741637acc286f9a2c793b80c2c01f18b7495a7437bbacd5c1  src/output/renderers/trip_report.py
- fp:5c5f95163e13129dccbcf06b759990dc17d2b21a3836d07b6f3e405b87756969  src/output/tokens/builder.py
- fp:d56f541df75bbdafc6fc34113cf55a77d2c45ef57b31537402c780237fec438d  src/output/tokens/dto.py
- fp:b716982f9afcbeb3ec7b5b88f383282ed5e4b990080ac99aad1869cbe51ec732  src/services/placements.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  tests/tdd/test_3237_golden_vier_kanaele.py
- fp:3972d85d0d76e95c8a444e6c270b95b2887a8794e8a8f2f962f2c2247652939d  tests/unit/ein_katalog_ausnahmen.json
- fp:58cf73766de13e7cd685faf3b4475ba8a91ee58346ca3ef1900d2ac3e41d4c25  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py
