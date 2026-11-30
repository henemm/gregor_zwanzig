# Context: fix-3396-grosswetterlage-tagesetappe

Issue #3396 (Nebenbefund aus #3348, Refs #3036). Strang C, Meilenstein „Going Live".

## Request Summary

Die Großwetterlage („Wetterlage: STABIL/WECHSELHAFT/FRAGIL") erscheint in der Trip-Mail nur,
wenn die heutige Etappe über UTC-Mitternacht reicht. Bei normaler Tagesetappe fehlt sie immer,
auch mit eingeschaltetem Schalter `show_stability`. Ziel: Mit Schalter an zeigt jede Trip-Mail mit
Folge-Etappen die Großwetterlage, unabhängig von der Uhrzeit der heutigen Etappe.

## Ursache (im Code belegt)

- `src/services/weather_pattern.py:84-107` `WeatherPatternService.compute_for_trip` sammelt nur
  `confidence_pct` aus DataPoints mit `dp.ts.date() > target_date` (UTC) aus `segment_weather`.
- `segment_weather` enthält nur die Segmente der **heutigen** Etappe
  (`src/services/trip_briefing_aufbau.py:100-108`, Aufruf vor Nacht/Trend).
- Die Konfidenz setzt `TripReportSchedulerService._enrich_ensemble_for_trip`
  (`src/services/trip_report_scheduler.py:2815ff.`) nur im Zeitfenster
  `min(segment.start_time)..max(segment.end_time)` der übergebenen Segmente (Ensemble-Call mit
  `start/end` aus den Segmenten). Ergo: Tagesetappe ⇒ keine DataPoints nach dem Briefing-Datum ⇒
  `compute_stability([])` ⇒ `None` ⇒ kein Block. Nur eine Nachtetappe über Mitternacht liefert
  DataPoints am Folgetag.
- Die Docstring-Annahme in `compute_for_trip` („Ensemble liefert bis T+96h/T+120h") stimmt seit
  Bug #288 / #1983 nicht mehr: die Anreicherung ist auf das Segment-Zeitfenster beschnitten.
- Bestehende Tests (`tests/tdd/test_weather_pattern.py`, `test_issue_479_f12_confidence_refactor.py`)
  prüfen `compute_stability` isoliert und `compute_for_trip` nur für letzte Etappe / leere Liste —
  der Realfall (Tagesetappe ohne Folgetages-Punkte) ist ungeprüft (Mock-Annahme statt Wirkung).

## Related Files

| Datei | Rolle |
|---|---|
| `src/services/weather_pattern.py` | `compute_stability` (rein), `WeatherPatternService.compute_for_trip` |
| `src/services/trip_briefing_aufbau.py:79-160` | `trip_anreichern`: Wetterlage → Nacht → Trend (`_build_stage_trend`) → Gewitter-Vorschau |
| `src/services/trip_report_scheduler.py:2991-3150` | `_build_stage_trend`: holt Folge-Etappen-Wetter (bis 3 Zeilen, Horizont-Grenze) |
| `src/services/trip_report_scheduler.py:3560-3590` | `_abrufe_fuer_etappen`: je Folge-Etappe `_fetch_weather` + `_enrich_ensemble_for_trip` ⇒ diese Daten **haben** Folgetages-`confidence_pct` |
| `src/services/trip_report_scheduler.py:2815ff.` | `_enrich_ensemble_for_trip`: ein Ensemble-Call je Segmentliste, setzt `confidence_pct_min` |
| `src/app/models.py:917` | `TrendResult(rows, state, horizon_days)` — Trend-Rückgabe |
| `src/app/models.py:1041` | `show_stability: bool = True` |
| `src/services/report_config_resolver.py:109-141` | `show_stability`, `show_multi_day_trend` in Render-Optionen |
| `src/output/renderers/email/html.py:1274`, `compact.py:245` | Darstellung des Blocks (unverändert) |
| `src/providers/openmeteo.py:1236-1270` | Ensemble-Anreicherung in `fetch_forecast`, `compute_confidence_pct(lead_h)` |

## Existing Patterns

- Trend-Daten werden wiederverwendet statt neu geholt (#1275 Gewitter-Vorschau aus Trend-Zeilen,
  Fallback-Abruf nur wenn Trend fehlt: `_build_thunder_forecast_from_trend_or_fetch`). Dasselbe
  Muster passt hier: Folgetages-Konfidenz aus den Trend-Abrufen, Fallback nur ohne Trend.
- Vorschau-Pfad übergibt `trend_result` bereits fertig (`trip_anreichern(..., trend_result=...)`,
  #1839) ⇒ Versand und Vorschau müssen dieselbe Quelle nutzen (Paritäts-Tests
  `tests/tdd/test_preview_parity_without_outlook.py`).

## Dependencies / Dependents

- Abhängig: `Trip.get_future_stages`, `_build_stage_trend`, Ensemble-Anreicherung.
- Nutzer des Ergebnisses: `TripAnreicherung.stability_result` → E-Mail HTML/Plain/Compact.
  SMS/Telegram/Premium tragen das Label nicht (WL-Token entfernt in #479; Kanal-Parität: Frage
  „Wetterlage" ist laut #479 per C+/C~/C? abgedeckt — nicht Teil dieses Bugs).

## Existing Specs

- `docs/specs/modules/weather_pattern.md` (Master F12, teils überholt durch #479)
- `docs/specs/_archive/modules/issue_479_f12_confidence_refactor.md` (Wetterlage aus
  `confidence_pct_min` der **Folge-Etappen**, keine eigenen API-Calls)

## Risks

- Zusätzlicher Ensemble-Call, falls Trend aus ist (Kosten/Laufzeit, Rate-Limit) — #479 wollte
  „keine API-Calls in F12". Bevorzugt Wiederverwendung der Trend-Daten.
- Reihenfolge in `trip_anreichern` ändern (Wetterlage nach Trend) — Vorschau-/Versand-Parität.
- Lead-Time-Cap in `compute_confidence_pct` macht Werte für weite Tage automatisch niedriger —
  Labelverteilung wird realistischer (mehr WECHSELHAFT/FRAGIL), fachlich gewollt (#479: min der
  Folge-Etappen).
- Ensemble-Fehlschlag ⇒ weiterhin kein Block (fail-soft), das ist korrekt.

## Analysis

**Type:** Bug (zwei unabhängige Prüfer — bug-intake und Plan — bestätigen die Ursache).

### Befund

1. Ursache wie oben belegt: `weather_pattern.py:104` filtert UTC-Datum > Briefing-Datum, aber
   `segment_weather` hat nur die heutige Etappe und die Ensemble-Konfidenz nur im Segment-Fenster
   (`_enrich_ensemble_for_trip` → `_apply_ensemble_spreads`, trip_report_scheduler.py:2892-2933).
2. Zweiter Fehler (Zeitzone): UTC-Tag gegen Ortstag (`tests/test_output_timezone_guard.py:980`,
   Register-Eintrag `weather_pattern.py::compute_for_trip::0` als OFFEN #3546). Zuordnung muss über
   das Ortsdatum der Folge-Etappe (`stage.date`) laufen, nicht über `dp.ts.date()`.
3. Folge-Etappen-Konfidenz existiert schon: `_build_stage_trend` → `_abrufe_fuer_etappen` holt je
   Folge-Etappe Wetter + Ensemble; `aggregate_stage(seg_weather).confidence_pct_min` ist gesetzt
   (weather_metrics.py:924-992), geht aber verloren — die Trend-Zeile (`trend_zeile`) trägt keinen
   Konfidenz-Schlüssel, `TrendResult` nur rows/state/horizon_days.
4. Trend aus (`show_multi_day_trend=False`): kein Datenpfad mit Folgetages-Konfidenz vorhanden.
5. Vorschau ruft denselben Baustein `trip_anreicherung_bauen` (preview_service.py:197-241) mit
   fertigem `trend_result` ⇒ Parität bleibt, solange nur dieser Baustein die Wetterlage berechnet.

### Varianten (Plan-Agent)

| | A Trend wiederverwenden + Fallback | B eigener Ensemble-Call immer | C heutiges Fenster erweitern |
|---|---|---|---|
| Zusatz-Calls Trend an | 0 | +1…3 | 0 |
| Zusatz-Calls Trend aus | +1…3 (Fallback) | +1…3 | 0 |
| fachlich richtiger Ort (Ziel je Folge-Etappe) | ja | nur je Etappe | nein (heutiger Anker) |
| Parität Vorschau/Versand | gut | 2. Quelle | riskant |
| Regression | mittel | niedrig | hoch (ändert C+/C~/C? und #1983) |

**Entscheidung (Tech Lead): Variante A.**

### Technical Approach

1. `_build_stage_trend`: je Trend-Zeile additiv `row["confidence_pct_min"] = agg.confidence_pct_min`
   (Muster `row["date"]`, #1275; Verbraucher lesen nur bekannte Schlüssel).
2. `weather_pattern.py`: `compute_for_trip` nimmt die Konfidenz der **Folge-Etappen** entgegen
   (Werte je Etappe, zugeordnet über `stage.date`), kein UTC-Datumsfilter mehr; Label =
   `compute_stability(min der vorhandenen Werte)`; letzte Etappe ⇒ None; alle None ⇒ None.
   Veralteten Docstring korrigieren.
3. `trip_anreicherung_bauen` (trip_briefing_aufbau.py): Wetterlage nach dem Trend berechnen.
   Quelle: `trend_result.rows[*]["confidence_pct_min"]`. Fallback nur wenn `show_stability` an und
   kein Trend (aus/UNAVAILABLE/ohne Werte): neue Scheduler-Methode, die die nächsten bis zu 3
   Folge-Etappen im Horizont wie Trend-Phase 1 vorbereitet und über `_abrufe_fuer_etappen` holt
   (nur Konfidenz auswerten, keine Zeilen rendern). `show_stability` aus ⇒ kein Abruf.
4. Zeitzonen-Register-Eintrag #3546 für `compute_for_trip` anpassen (UTC-Vergleich entfällt).
5. Monkeypatch-Tests in `tests/tdd/test_trip_briefing_aufbau_luecken.py:353-385` mitziehen.

**Affected Files:** `src/services/weather_pattern.py` (MODIFY), `src/services/trip_briefing_aufbau.py`
(MODIFY), `src/services/trip_report_scheduler.py` (MODIFY), `tests/test_output_timezone_guard.py`
(MODIFY), neue Tests `tests/tdd/test_fix_3396_grosswetterlage_tagesetappe.py` (CREATE), ggf.
`test_trip_briefing_aufbau_luecken.py`, `test_weather_pattern.py`, `test_preview_parity_without_outlook.py`.

**Scope/Risk:** ca. 90 LoC Prod + 120 Test, 3 Prod-Dateien. Risiko mittel (Mail-Inhalt, Reihenfolge im
Briefing-Aufbau). Bewusste Abweichung von #479 „keine API-Calls in F12": nur im Fallback (Trend aus),
in der Spec dokumentiert. Label wird realistischer (Lead-Time-Cap ⇒ öfter WECHSELHAFT/FRAGIL).

**Rote Pflichtfälle:** Tagesetappe ohne Mitternacht + Trend an ⇒ Label; Trend aus ⇒ Label über
Fallback; Vorschau = Versand; letzte Etappe ⇒ kein Label; `show_stability` aus ⇒ kein Fallback-Abruf;
Werte aller Folge-Etappen None ⇒ kein Label; Nacht-/Ortszeit-Punkt der heutigen Etappe nach UTC-
Mitternacht zählt nicht als Folgetag.

**Open Questions:** keine Produktfrage — Verhalten ist durch Issue-Ziel und #479 festgelegt.
