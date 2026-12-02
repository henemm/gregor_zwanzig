# Kontext: #3260 Schritt 3, Scheibe B – Etappen-Pille aus der Abo-Ampel

Workflow: `feat-3260-s3b-etappen-pille` · Quelle: Issue #3260 (E5, T5, AC-3.1/3.2/3.3/3.6, Pflicht-Nachtrag P1–P3), Befund #3256 Abschnitt 2 „Etappen-Risiko in der App".

## Request Summary

- Die Etappen-Pille (heute OK/Achten/Risiko, drei Stufen) zeigt künftig die **schlechteste Ampelfarbe, die das Briefing für diese Etappe zeigt**, berechnet aus der Abo-Ampel des Trips (`resolve_ampel`). Vier Wörter: grün „OK", gelb „Achten", orange „Kritisch" (neu, DE+EN über den i18n-Katalog), rot „Risiko".
- `risk_thresholds` / `exposition_risk_thresholds` verlieren ihre Wirkung auf die Pille (T5). Exposition: Gleichheit mit dem Briefing.
- Alle Verbraucher: HubOverview, TripStageRow, StageCardM, EditStagesPanelNew (über `utils/stageRisk.ts`).
- ADR-0127: Bewertung läuft über Katalog + `src/output/metric_format.py`; keine eigene Schwelle; Ausnahmeliste der Ratsche darf nicht wachsen (soll schrumpfen).
- Beispiel E5/AC-3.1: Böen 46 km/h, Vorlage Allgemein (gelb 30 / orange 45 / rot 60) → heute „OK" (risk_thresholds gust medium 50), neu „Kritisch".

## Related Files

| Datei:Zeile | Rolle |
|---|---|
| `src/services/stage_weather.py:19-34` | Importe `RiskEngine`, eigene `_LEVEL_ORDER`, `_RISK_TO_COLOR` (nur red/yellow) |
| `src/services/stage_weather.py:93-142` | `_compute_one_stage`: Exposition erkennen (101-104), `RiskEngine.assess_segment` je Segment, Max-Level, `has_any_risk`-Krücke (#1474b), Abbildung HIGH→red, MODERATE/irgendein Risiko→yellow, sonst green |
| `src/services/stage_weather.py:38-54` | `_segments_for_stage` (Scoped-Trip, gleiche Segmentbildung wie Briefing: `convert_trip_to_segments`) |
| `src/services/stage_weather.py:57-66` | Segment-Fetch `enrich_ensemble=False` (Confidence-Regel nie aktiv) |
| `src/services/stage_weather.py:163-231` | `compute_stage_weather_mit_status` (parallel, fail-soft, Drossel ADR-0117) |
| `src/services/risk_engine.py:39-110` | `assess_segment`: Gewitter (126-140), Katalog-`risk_thresholds` wind/gust/precip/pop/wind_chill/visibility (66-100, Prüfung 142-178: `> high`, `>= medium`, `< high_lt`), Exposition (201-243, `exposition_risk_thresholds`), Confidence (180-199) |
| `src/app/metric_catalog.py:59-60` | Felder `risk_thresholds`, `exposition_risk_thresholds`; Werte u. a. 281 (wind_chill), 390-391 (wind 50/70, Exp. 30/50), 412-413 (gust 50/70, Exp. 40/60), 450, 472, 671 |
| `api/routers/internal.py:82-125` | `GET /api/_internal/trips/{trip_id}/stages-weather?user_id=…`: `load_all_trips(user_id)` → Trip → `compute_stage_weather_mit_status` |
| `internal/handler/proxy.go:224-258` | Go-Proxy `StagesWeatherProxyHandler`, injiziert `user_id` aus Auth-Kontext, Body 1:1 durchgereicht (kein Go-DTO) |
| `internal/router/router.go:339` | Route `GET /api/trips/{id}/stages/weather` (mit Mengenbremse) |
| `docs/reference/api_contract.md:5153-5190` | DTO: `{results: {stage_id: {weather_summary{…}, risk: "green"\|"yellow"\|"red"} \| null}, hinweis?, gedrosselt?}` |
| `frontend/src/lib/types.ts:656-677` | `StageWeatherResult.risk: 'green'\|'yellow'\|'red'\|null` |
| `frontend/src/lib/utils/stageRisk.ts:11-45` | `StageRisk`-Typ, `riskToPill` (red→bad/`bausteine.risiko.rot`, yellow→warn/`…gelb`, green→good/`…gruen`, sonst neutral „—"), `fetchStageRisk` |
| `frontend/src/lib/components/trip-detail/HubOverview.svelte:12,77-82,121` | lädt `fetchStageRisk`, reicht `risk` an TripStageRow |
| `frontend/src/lib/components/trip-detail/TripStageRow.svelte:4,12,17,93` | eigener Prop-Typ `'green'\|'yellow'\|'red'\|null`, `riskToPill`, `<Pill tone>` |
| `frontend/src/lib/components/edit/EditStagesPanelNew.svelte:59,120-124,844` | lädt `fetchStageRisk`, reicht an StageCardM |
| `frontend/src/lib/components/mobile/StageCardM.svelte:18,26,67,173` | `riskToPill(risk)` → `<Pill>` |
| `frontend/src/lib/components/ui/pill/Pill.svelte:7-9,25-30` | Töne: `good/warn/bad/neutral` (+ success/warning/danger/…); **kein Orange-Ton** |
| `frontend/src/app.css:705-722, 234-237/374-377` | Pill-Tönungen; Ampel-Tokens `--g-ampel-gruen/gelb/orange/rot` existieren (genutzt z. B. 841-844) |
| `frontend/src/lib/i18n/messages/{de,en}/bausteine.json:67-69` | `bausteine.risiko.rot/gelb/gruen` (DE Risiko/Achten/OK, EN Risk/Caution/OK); „Kritisch"/„Critical" gibt es nur als `alarme.stufe.critical` |
| `frontend/src/lib/components/trip-detail/StageList.svelte:37` + `StageDetailRow.svelte:37-55` | **fünfter, nicht gemounteter** Verbraucher (nur `index.ts`-Export + f9-Prüfstand), eigene Abbildung auf `trip.risiko.gering/mittel/hoch` |
| `src/app/ampel.py:228-234` | `resolve_ampel(subscription)` (Trip-Objekt direkt möglich: liest `display_config`) |
| `src/app/ampel.py:237-269` | `ampel_mit_bezug(ampel, bezug_m)`, `bezug_fuer(stage)` (relative Metriken Nullgrad-/Schneefallgrenze) |
| `src/app/ampel.py:331-372` | `AMPEL_LESER`, `hat_ampel`, `AMPEL_BESTANDSAUSNAHMEN` (Stellen stundentabelle/orte_uebersicht/pille/sms/telegram_stunde), `faerbt_an` |
| `src/app/ampel.py:375-488` | `schwellen_aus_ampel`, `thunder_color`, `ampel_stufe`, `ampel_schaerfe`, `schlimmster_index` |
| `src/app/ampel_templates.py:157-180` | Vorlage „allgemein" (gust 30/45/60, wind 30/50/70, precip 1/5/10, pop 30/60/80, cloud_total 60/85, sunshine unten 3/1 …) |
| `src/output/metric_format.py:150-228` | `severity_for(metric_id, wert, ampel=)`, `severity_from_thresholds` (Band-Kern) |
| `src/output/metric_format.py:231-254` | `escalate_pair_watch` (Paar-Regel gelb+gelb → orange) |
| `src/output/metric_format.py:357-369, 450-481` | `_stufe` (inkl. Gewitter über `thunder_color`), `darstellung` → `Zelle.stufe` |
| `src/output/renderers/email/html.py:205-262` | `_row_risk`: **Zeilenpunkt des Briefings** = schärfste Stufe aus gust, wind(+Windrichtung `mit_windrichtung`), precip, pop, visibility, Gewitter, plus Paar-Eskalation; 4-wertig ok/yellow/watch/risk → green/yellow/orange/red (265-275) |
| `src/output/renderers/email/html.py:644-697` | Zell-Tönung der Stundentabelle (`ampel_level` bzw. `severity_for` je `faerbt_an("stundentabelle")`, Gewitter, Windrichtung) |
| `src/output/renderers/email/helpers.py:716, 733-742, 1757-1766` | `ampel_level`, `mit_windrichtung`, `_pille_ampelton` (Tageswert-Pillen, `faerbt_an("pille")`, `schlimmster_index`) |
| `src/output/renderers/trip_report.py:191-194, 526-560, 717` | Briefing: `ampel_mit_bezug(resolve_ampel(dc), bezug_fuer(stage_stats))`, Stundenzeilen im Segmentfenster (`_extract_hourly_rows`, `_dp_to_row`) |

## Existing Patterns

- **Ampel-Auflösung:** immer `resolve_ampel(trip)` (bzw. des `display_config`) + `ampel_mit_bezug(…, bezug_fuer(stage))` für relative Metriken (Briefing `trip_report.py:193`). Leere Ampel scheitert laut (`_pruefe_aufgeloest`).
- **Stufe eines Werts:** `metric_format.severity_for(mid, wert, ampel=)`; Gewitter `ampel.thunder_color(level, ampel)` (leicht fest gelb, mittel/hoch je Vorlage). `metric_format._stufe` kapselt beides.
- **„Schlimmster Wert einer Reihe":** `ampel.schlimmster_index(werte, lambda v: ampel_schaerfe(ampel, mid, v))` (je Metrik). Eine Funktion „schärfste Stufe über eine Etappe / alle Metriken" gibt es **nicht**; die nächste Entsprechung ist `html._row_risk` (je Stundenzeile, im Renderer, nicht in `metric_format`).
- **Exposition im Briefing:** die Mail färbt **nichts** nach Exposition (`exposed_sections` wird an `render_email` gereicht, aber in `email/` nicht gelesen). Einzige Wirkung: SMS-Token `WE` „GratWind/GratSturm" über `sms_trip._detect_risk` → `RiskEngine` (`sms_trip.py:681-701, 783-800`). Folge für T5 („Gleichheit mit dem Briefing"): die Pille bewertet Exposition **nicht** (keine Farbe im Briefing).
- **Frontend-Pille:** Wort über `tr()` aus `bausteine.json`, Ton über `Pill tone`; Sprache reaktiv per `$locale` (TripStageRow:17).
- **Mandantentrennung:** Trip kommt über `load_all_trips(user_id)` im Python-Router; Go injiziert `user_id` aus dem Auth-Kontext. `stage_weather` hat das Trip-Objekt bereits → `resolve_ampel(trip)` ohne weiteren Ladevorgang, isoliert je Nutzer (AC-3.6 strukturell erfüllt).

## Dependencies / Dependents

**Upstream (Pille braucht):** `resolve_ampel`, `ampel_mit_bezug`/`bezug_fuer`, `metric_format.severity_for`/`_stufe`/`escalate_pair_watch`, `thunder_color`, `mit_windrichtung`, Segment-Zeitreihe `SegmentWeatherData.timeseries`, `display_config.metrics` (welche Spalten das Briefing zeigt).

**Andere Nutzer von `risk_engine` – bleiben unverändert (außerhalb der Scheibe):**
- `src/output/renderers/sms_trip.py:30, 685, 783-800` – SMS-Token `WE` (GratWind/GratSturm) aus `exposition_risk_thresholds`; einziger produktiver Nutzer außer stage_weather. Darum bleiben `risk_engine.py` und die Katalogfelder bestehen.
- `src/output/renderers/trip_report.py:54, 856-889` – `_determine_risk`/`_RISK_LABELS`: in `src/` **ohne Aufrufer** (nur Tests `test_trip_report_formatter_v2.py:479-487`, `tests/integration/test_wind_exposition_pipeline.py:211-226`) – toter Code, nicht anfassen (kein Drive-by).
- `src/output/tokens/builder.py:416` `risk_engine`-Parameter (ungenutzt), `tokens/dto.py:166` `main_risk`, `output/subject.py:25,166` – Betreff-Übersetzung, nicht berührt.
- Alarme (`trip_alert.py`, `ampel_alarm.py`, `deviation_alert_engine.py`) lesen bereits die Ampel, nicht `risk_thresholds`.

**Downstream (Pille wird gelesen von):** HubOverview → TripStageRow; EditStagesPanelNew → StageCardM; StageList/StageDetailRow (nicht gemountet).

## Existing Specs / ADRs (und was abgelöst wird)

- `docs/adr/0106-profil-ampel-einzige-bewertung.md` Nr. 3 („alle Leser nutzen dieselbe Ampel") – **Nachtrag nötig** (Issue: „Etappen-Pille als fünfter Leser; Wörter beschreiben, Farbe bewertet").
- `docs/adr/0127-ein-katalog-eine-verarbeitung.md` Nr. 2 – nennt „Etappen-Pille" ausdrücklich als Verbraucher von `metric_format`.
- `docs/adr/0015-dual-stack-zielarchitektur.md` – Python-Endpoint als SSoT der Etappenbewertung (bleibt).
- `docs/specs/modules/stage_weather_python_endpoint.md` (implemented, #1212) – Schritt 6 „RiskEngine je Segment, max", AC-2 (HIGH→red), **AC-3 (Wind genau 70 → gelb, `> high`)**, Exposition-Eskalation → **abgelöst** durch die neue Scheiben-Spec.
- `docs/specs/_archive/modules/fix_1223_cockpit_stage_risk_colors.md` – PO-Mapping drei Wörter → **abgelöst** (Issue nennt es ausdrücklich).
- `docs/specs/modules/fix_1474b_gewitterschwelle_cockpit.md` (`has_any_risk`, leichtes Gewitter → gelb) – Verhalten bleibt inhaltlich (leicht = fest gelb über `thunder_color`), Mechanik entfällt.
- `docs/reference/api_contract.md:5153-5190` – `risk` um `"orange"` erweitern, Herleitung neu beschreiben.
- Weitere Spec-Treffer: `feat_2682_hub_uebersicht_geteilt.md`, `i18n_f11_bausteine_ts_2660.md`, `rework_3384_waisen_s4.md` (nur Erwähnung, prüfen).

## Tests to rewrite

| Test | Heute festgenagelt | Neu |
|---|---|---|
| `tests/tdd/test_stage_weather_parity.py:141-238` | AC-2 Wind 100 → red; AC-3 Wind/Böen genau 70 → **yellow** (risk_thresholds `> 70`); AC-4 Exposition: Wind 35 exponiert ≠ green, nicht exponiert green | Werte gegen Vorlage Allgemein (70 → rot, `>=`); Exposition-Test entfällt bzw. kehrt sich um (gleich wie Briefing) |
| `tests/tdd/test_stage_weather_endpoint.py:108-155` | `risk in ("green","yellow","red")` | + `"orange"`; Zwei-Nutzer-Test (252) um AC-3.6 (verschiedene Vorlagen) erweitern |
| `tests/tdd/test_cockpit_color_distinguishes_low_from_none.py:126-181` | none→green, LOW→yellow, MED→yellow, HIGH→red | MED → **orange** (Allgemein: mittel=orange), HIGH → red |
| `tests/tdd/test_wind_exposition.py:155-232` | RiskEngine-Exposition (bleibt gültig, SMS nutzt sie) | vermutlich **unverändert**; nur prüfen, dass kein Test die Pille an Exposition bindet |
| `tests/unit/test_configurable_thresholds.py:30-139` | Katalogwerte `risk_thresholds` | unverändert, solange Felder für SMS bleiben |
| `tests/unit/test_cape_ampel_thresholds.py` | CAPE ohne Ampelfarbe | kein Pillenbezug → unverändert |
| `frontend/src/lib/utils/__tests__/stageRisk.test.ts`, `…/hilfstexte_sprache.test.ts:28-36` | drei Wörter DE/EN | vier Wörter, orange → neuer Ton |
| `frontend/src/lib/i18n/__tests__/deutsch_unveraendert.test.ts:380-382` | Schlüsselliste | neuen Schlüssel ergänzen |
| `tests/tdd/test_thunder_mention_threshold_shared.py:76` | Kommentar-Bezug auf stage_weather | prüfen |

## Ratchet entries

- `tests/unit/ein_katalog_ausnahmen.json:186-189` `src/services/risk_engine.py`: `SCHWELLE 1` (Zeile 189 Confidence `>= 40`), `VERARBEITUNG_AUSSEN 13`. **Bleibt** in dieser Scheibe (SMS-WE nutzt RiskEngine); Abbau erst, wenn SMS-Exposition umgebaut ist (Schritt 6 / eigenes Ticket).
- `stage_weather.py`, `stageRisk.ts`, HubOverview, TripStageRow, StageCardM, EditStagesPanelNew: **keine Einträge** heute. Neue Abbildung in `stage_weather` darf keinen Fund erzeugen (keine Metrik-ID-Sammlung, kein Zahlvergleich) → Logik gehört nach `metric_format`.
- `src/output/renderers/email/html.py:250` `ID_SAMMLUNG` (das `severities`-Dict in `_row_risk`): **Schrumpf-Chance** – wenn die Zeilen-Stufe als eine Funktion nach `metric_format` wandert und Mail-Zeilenpunkt wie Pille sie rufen, −1.
- `frontend/…/StageDetailRow.svelte` `FRONTEND_SCHWELLE 1` (Zeile 133 `precip_mm > 0`) – unabhängig, nicht anfassen.
- `HOECHSTSTAND = 383` (`tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py:37`), bei Abbau senken + Kommentar.

## Risks

1. **„Was zeigt das Briefing" ist mehrdeutig.** Zeilenpunkt (`_row_risk`: Wind, Böen, Regen, Regen-W., Sicht, Gewitter, Paar-Eskalation) ≠ Zelltönungen (zusätzlich Temperatur, Bewölkung, Taupunkt, Schneefall…) ≠ Tageswert-Pillen (Bewölkung, Sonnenstunden, Taupunkt, Nacht). Wörtlich „schlechteste Farbe, die das Briefing zeigt" hieße: Allgemein mit 90 % Bewölkung → orange → Pille „Kritisch"; < 1 h Sonne → orange. Das kann der PO-Absicht widersprechen. Siehe offene Frage 1.
2. **Paritäts-Granularität:** Paar-Eskalation und Windrichtung wirken je Stunde; die Pille muss stündlich über dieselben Zeilen (Segmentfenster `start_time`…`display_end_time`) bewerten, nicht über Tagesaggregate, sonst weicht sie vom Briefing ab.
3. **Datenbasis:** stage_weather holt Segmente mit `enrich_ensemble=False` und eigenem Cache; das Briefing nutzt den Scheduler-Pfad (Gewitter-Anreicherung etc.). Kleine Abweichungen möglich; heute schon so (Parity-Test deckt es teilweise ab).
4. **Welche Metriken:** Das Briefing färbt nur angezeigte Spalten (`display_config.metrics` enabled + `faerbt_an`). Die Pille muss dieselbe Auswahl lesen, sonst färbt sie nach einer nicht gezeigten Metrik.
5. **Übergangsfenster Frontend/Backend:** liefert das Backend `"orange"`, bevor das Frontend es kennt, zeigt `riskToPill` neutral „—" (Falsch-Neutral). Reihenfolge: Frontend zuerst.
6. **Neuer Pill-Ton:** `Pill.svelte` kennt kein Orange; neuer Ton + CSS-Zeile in `app.css` (Kontrast WCAG-AA prüfen, Design-Leitprinzip), Ampel-Token `--g-ampel-orange` vorhanden.
7. **Exposition:** Nach T5 entfällt die Exposition-Eskalation der Pille (Briefing färbt Exposition nicht). Nutzer mit exponierten Graten sehen ggf. „OK", wo heute „Achten" stand; SMS-`WE` bleibt. Im Spec-„Überholt" benennen.
8. Nicht gemounteter Verbraucher `StageList/StageDetailRow` würde bei `"orange"` keinen Ton zeigen; nur im f9-Prüfstand sichtbar. Nicht anfassen oder Minimalergänzung – Entscheidung in Analyse.

## Size estimate & split proposal

| Teil | Produktcode | Tests |
|---|---|---|
| Backend: neue Funktion in `metric_format` (Stufe je Stundenzeile/Etappe, aus `_row_risk` herausgelöst), `html._row_risk` delegiert, `stage_weather` auf `resolve_ampel` + neue Funktion (RiskEngine/Exposition raus), Router-Docstring, `api_contract.md` | ~90–120 LoC (4–5 Dateien) | ~150–200 (Parity/Endpoint/Cockpit-Umschrieb + AC-3.1/3.2/3.3/3.6) |
| Frontend: `stageRisk.ts` (+orange, Ton), `types.ts`, `TripStageRow` Prop-Typ, `Pill.svelte` + `app.css` Ton, `bausteine.json` DE/EN | ~30–40 LoC (6–7 Dateien, je 1–5 Zeilen) | ~40–60 |
| Doku: ADR-0106-Nachtrag, Spec, Ratschen-Kommentar | – | – |

Gesamt deutlich > 250 LoC → **Aufteilung:**
- **S3b-1 Frontend (zuerst):** Pille kennt vier Stufen – `"orange"` → „Kritisch"/„Critical" (neuer i18n-Schlüssel, z. B. `bausteine.risiko.orange`), neuer Orange-Ton, Typen erweitert. Ohne Verhaltensänderung, weil das Backend noch kein `orange` liefert. AC-3.3 (Wort-/Farbteil) hier per Komponententest.
- **S3b-2 Backend:** Etappenstufe aus der Abo-Ampel über `metric_format` (eine Funktion, von Mail-Zeilenpunkt und Pille geteilt), `stage_weather` ohne RiskEngine, API-Vertrag `orange`, Tests umschreiben, ADR-0106-Nachtrag, Ratsche −1 (html.py ID_SAMMLUNG). AC-3.1, 3.2, 3.6 + E2E auf Staging.

## Open questions

1. **(Produkt, ggf. AskUserQuestion)** Was zählt als „Farbe, die das Briefing zeigt"? Empfehlung Tech Lead: der **Zeilenpunkt** der Stundentabelle (`_row_risk`: Wind/Böen/Regen/Regen-W./Sicht/Gewitter + Paar-Regel), weil er im Briefing genau die Aussage „wie riskant ist diese Stunde" trägt; Bewölkung, Sonnenstunden, Taupunkt würden sonst einen grauen, harmlosen Tag „Kritisch" machen. Alternative wörtlich: jede getönte Zelle/Pille. AC-3.1 (Böen) ist mit beiden erfüllt. Falls T5 als „jede Zelle" gemeint ist, mit Beispiel (90 % Bewölkung → „Kritisch") vorlegen.
2. Soll die Pille nur Metriken berücksichtigen, die der Trip im Briefing anzeigt (Empfehlung: ja, Parität), auch wenn der Zeilenpunkt heute Wind/Böen/Regen unabhängig von der Spaltenauswahl liest? (`_row_risk` liest Zeilenwerte, die nur vorhanden sind, wenn die Spalte aktiv ist – in Analyse verifizieren.)
3. Exposition: bestätigen, dass die Pille sie nicht mehr bewertet (T5-Wortlaut deckt das; im Spec unter „Überholt" festhalten).
4. `StageList`/`StageDetailRow` (nicht gemountet): mitziehen, ignorieren oder separat löschen (eigenes Ticket)? Empfehlung: ignorieren, Nebenbefund-Issue.

## Analysis

**Type:** Feature (Schritt 3, Scheibe B des Auftrags #3260; E5, T5, AC-3.1–3.3, AC-3.6)

### Zuschnitt (Tech-Lead-Entscheid)

Gesamtumfang ≈ 150 LoC Produkt + ≈ 200 LoC Tests → zwei Scheiben, Frontend zuerst (sonst erscheint ein vom Kern geliefertes `orange` als neutrales „—"):

- **S3b-1 (dieser Workflow `feat-3260-s3b-etappen-pille`): App kann vier Stufen.** `orange` → Wort „Kritisch"/„Critical" (neuer Katalog-Schlüssel `bausteine.risiko.*`, DE+EN), Orange-Ton der Pille (Token `--g-ampel-orange`, WCAG-AA-Kontrast), Typen erweitert, alle vier Verbraucher (HubOverview, TripStageRow, StageCardM, EditStagesPanelNew) über `stageRisk.ts`. Bestehende drei Stufen unverändert (grün OK, gelb Achten, rot Risiko). Kein Kern-Verhalten geändert; Pille zeigt Orange, sobald der Kern es liefert. Deckt AC-3.3 (Wörter DE/EN) auf App-Seite ab.
- **S3b-2 (eigener Workflow): Kern bewertet aus der Abo-Ampel.** Neue Funktion in `src/output/metric_format.py` (`zeilen_stufe` je Stunde, `etappen_stufe` = Maximum über Segmentfenster), Eingaben: Stundenzeilen mit Trip-Auswahl (`dc`), `ampel_mit_bezug(resolve_ampel(trip), bezug_fuer(stage))`. `html._row_risk` wird dünner Adapter (P2: Mail-Zeilenpunkt und Pille dieselbe Funktion). Metrikmenge per Katalog-Flag (P1), nicht als Handliste → Ratsche `ID_SAMMLUNG html.py:250` entfällt. `stage_weather` verwirft RiskEngine/Exposition; `risk_engine.py` und Katalog-`risk_thresholds` bleiben für SMS-`WE` (Test sichert ab). ADR-0106-Nachtrag, `api_contract.md` (`orange`), Specs `stage_weather_python_endpoint.md` AC-2/3 und `fix_1223` als überholt markieren. AC-3.1, 3.2, 3.6.

### Affected Files S3b-1

| Datei | Change |
|---|---|
| `frontend/src/lib/utils/stageRisk.ts` | MODIFY – Stufe `orange` → Ton + Wort |
| `frontend/src/lib/types.ts` (Risiko-Level-Typ) | MODIFY |
| `frontend/src/lib/components/**/Pill.svelte` | MODIFY – Orange-Ton |
| `frontend/src/app.css` | ggf. MODIFY (Ton-Klasse) |
| `TripStageRow` (Prop-Typ) | MODIFY |
| `src/i18n/messages/{de,en}/bausteine.json` | MODIFY – `risiko.kritisch` |
| Tests `stageRisk.test.ts`, `hilfstexte_sprache.test.ts`, `deutsch_unveraendert.test.ts` | MODIFY |

Scope ≈ 40 LoC Produkt + 50–80 LoC Tests. Risiko niedrig (reine Anzeige-Erweiterung).

### Offene Produktfrage (für S3b-2, vor deren Spec per AskUserQuestion)

Lesart T5 „schlechteste Farbe, die das Briefing für die Etappe zeigt":
- **A (Empfehlung):** Stunden-Risikopunkt des Briefings (Böen, Wind inkl. Richtung, Regen, Regenwahrscheinlichkeit, Sicht, Gewitter, Paar-Regel). Böen 46 → Kritisch; Bewölkung zählt nicht.
- **B:** jede Ampel-getönte Zelle (zusätzlich Bewölkung, Temperatur, Sonne …). Vorlage Allgemein: 60 % Bewölkung → „Achten", 85 % → „Kritisch", Sonne < 1 h → „Kritisch".
S3b-1 ist von der Antwort unabhängig.

### Schichtfrage S3b-2
`stage_weather` braucht dieselben Stundenzeilen wie das Briefing. Entscheid in S3b-2-Analyse: gemeinsamer Zeilenbau, Abnahme über Gleichheit Pille ↔ Zeilenpunkt im echten Briefing derselben Etappe.

### Risiken
Exposition fällt in S3b-2 aus der Pille (Mail färbt sie nicht) → in Spec unter „Überholt"; Datenbasis `enrich_ensemble=False` vs. Scheduler-Pfad; Ratsche `HOECHSTSTAND` darf nicht wachsen.
