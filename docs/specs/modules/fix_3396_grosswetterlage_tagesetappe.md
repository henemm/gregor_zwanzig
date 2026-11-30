---
entity_id: fix_3396_grosswetterlage_tagesetappe
type: bugfix
created: 2026-11-30
updated: 2026-11-30
status: draft
version: "1.0"
workflow: fix-3396-grosswetterlage-tagesetappe
tags: [bugfix, weather_pattern, email, F12, trend, "#3396", "#3546"]
---

# Bug #3396: Großwetterlage fehlt bei normalen Tagesetappen

## Approval

- [ ] Approved

## Purpose

Die Großwetterlage ("Wetterlage: STABIL / WECHSELHAFT / FRAGIL") erscheint in der Trip-Mail heute nur, wenn die heutige Etappe über UTC-Mitternacht reicht. Bei normaler Tagesetappe fehlt sie immer, auch bei eingeschaltetem Schalter. Die Spec stellt her, dass jede Trip-Mail mit Folge-Etappen die Wetterlage zeigt, unabhängig von der Uhrzeit der heutigen Etappe.

## Source

- **File:** `src/services/weather_pattern.py`
- **Identifier:** `WeatherPatternService.compute_for_trip`, `compute_stability`
- **Sekundär:** `src/services/trip_briefing_aufbau.py` (`trip_anreichern` / `trip_anreicherung_bauen`), `src/services/trip_report_scheduler.py` (`_build_stage_trend`, `_abrufe_fuer_etappen`), `tests/test_output_timezone_guard.py` (Register #3546)

> **Schicht:** ausschließlich Python-Core (`src/services/`). Kein Frontend, keine Go-API.
> **Trip/Vergleich-Teilung:** kein Compare-Pendant (Wetterlage gibt es nur im Trip-Briefing); keine neue Komponente.
> **Mandantentrennung:** keine Nutzerdaten werden bewegt; `user_id` unverändert aus dem bestehenden Aufrufkontext.
> **Kanäle:** nur E-Mail trägt das Label (HTML, Plain, Compact). SMS, Telegram und Premium-SMS bleiben unverändert; der WL-Token bleibt entfernt (#479), die Frage "Wetterlage" ist dort über C+/C~/C? abgedeckt.

## Ursache

`compute_for_trip` sammelt `confidence_pct` nur aus DataPoints mit UTC-Datum nach dem Briefing-Datum, und zwar aus `segment_weather`, das nur die Segmente der heutigen Etappe enthält. Die Ensemble-Konfidenz wird nur im Zeitfenster dieser Segmente gesetzt (Bug #288 / #1983). Bei Tagesetappe gibt es keine Punkte nach dem Briefing-Datum, `compute_stability([])` liefert `None`, der Block entfällt. Zweiter Fehler: UTC-Tag wird gegen Ortstag verglichen (Register-Eintrag #3546).

## Estimated Scope

- **LoC:** ca. +90 Produktion, ca. +120 Tests
- **Files:** 3 Produktionsdateien, 1 Guard-Test, 1 neue Testdatei, bis zu 3 bestehende Tests angepasst
- **Effort:** medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `Trip.get_future_stages` | Methode | Liefert Folge-Etappen mit Ortsdatum `stage.date` |
| `TripReportScheduler._build_stage_trend` | Methode | Holt Folge-Etappen-Wetter samt Ensemble, Quelle der Konfidenz bei Trend an |
| `TripReportScheduler._abrufe_fuer_etappen` | Methode | Abruf je Folge-Etappe (Wetter + Ensemble), auch für den Fallback |
| `aggregate_stage(...).confidence_pct_min` | Funktion | Konfidenz je Etappe (`weather_metrics.py`) |
| `TrendResult` (`src/app/models.py`) | Dataclass | Transport der Trend-Zeilen (rows, state, horizon_days) |
| `show_stability`, `show_multi_day_trend` | Render-Optionen | Schalter Großwetterlage bzw. Ausblick (`report_config_resolver.py`) |
| `preview_service.trip_anreicherung_bauen` | Aufrufer | Vorschau nutzt denselben Baustein wie der Versand |
| `#479` (F12 Konfidenz-Refactor) | Spec | Label = min Konfidenz der Folge-Etappen, Schwellen 75/50 |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/services/weather_pattern.py` | MODIFY | `compute_for_trip` nimmt Konfidenz je Folge-Etappe, kein UTC-Datumsfilter, Docstring korrigiert |
| `src/services/trip_briefing_aufbau.py` | MODIFY | Wetterlage nach dem Trend berechnen; Quelle Trend-Zeilen, sonst Fallback |
| `src/services/trip_report_scheduler.py` | MODIFY | `_build_stage_trend` trägt `confidence_pct_min` je Zeile; neue Fallback-Methode für die nächsten bis zu 3 Folge-Etappen |
| `tests/test_output_timezone_guard.py` | MODIFY | Register-Eintrag `weather_pattern.py::compute_for_trip::0` (#3546) anpassen, UTC-Vergleich entfällt |
| `tests/tdd/test_fix_3396_grosswetterlage_tagesetappe.py` | CREATE | Rote Pflichtfälle (siehe Test Plan) |
| `tests/tdd/test_trip_briefing_aufbau_luecken.py` | MODIFY | Monkeypatch-Tests (Z. 353-385) an neue Reihenfolge anpassen |
| `tests/tdd/test_weather_pattern.py` | MODIFY | Aufrufe von `compute_for_trip` auf neue Signatur |
| `tests/tdd/test_preview_parity_without_outlook.py` | MODIFY | Paritätsfall Wetterlage ergänzen |

## Implementation Details

Entscheidung (Tech Lead): Variante A, Trend-Daten wiederverwenden, Fallback nur ohne Trend. Die Alternativen B (immer eigener Ensemble-Call) und C (heutiges Fenster erweitern, ändert C+/C~/C? und #1983) wurden verworfen.

1. `_build_stage_trend`: je Trend-Zeile additiv `row["confidence_pct_min"] = agg.confidence_pct_min` (Muster `row["date"]`, #1275). Bestehende Verbraucher lesen nur bekannte Schlüssel, Rendering unverändert.
2. `compute_for_trip`: erhält die Konfidenzwerte der Folge-Etappen, zugeordnet über das Ortsdatum der Etappe (`stage.date`), nicht über `dp.ts.date()`. Es werden die bis zu 3 nächsten Folge-Etappen im Vorhersagehorizont berücksichtigt. Label = `compute_stability(min der vorhandenen Werte)`, Schwellen 75/50 unverändert. Letzte Etappe oder alle Werte `None` ergibt `None`.
3. `trip_anreicherung_bauen`: Wetterlage wird nach dem Trend berechnet. Quelle: `trend_result.rows[*]["confidence_pct_min"]`. Fallback nur, wenn `show_stability` an ist und kein verwertbarer Trend vorliegt (Ausblick aus, UNAVAILABLE oder ohne Werte): neue Scheduler-Methode bereitet die nächsten bis zu 3 Folge-Etappen im Horizont wie Trend-Phase 1 vor und holt sie über `_abrufe_fuer_etappen`; ausgewertet wird nur die Konfidenz, es werden keine Zeilen gerendert. `show_stability` aus: weder Block noch Abruf.
4. Vorschau und Versand rufen denselben Baustein mit derselben Quelle (Vorschau übergibt `trend_result` fertig, #1839); damit bleibt die Parität erhalten.
5. Zeitzonen-Register #3546: Der OFFEN-Eintrag `src/services/weather_pattern.py::compute_for_trip::0` ("dp_ts.date() > target_date vergleicht den UTC-Tag …") wird entfernt, weil der UTC-Datumsvergleich in `compute_for_trip` entfällt; der Wächter muss danach ohne diesen Eintrag grün sein (kein toter Registereintrag).

Fehlerverhalten: Ensemble-Fehler ergibt fail-soft keinen Block, die Mail wird trotzdem gebaut.

### Bewusste Abweichungen und Grenzen

- **Abweichung von #479 ("keine API-Calls in F12"):** nur im Fallback bei ausgeschaltetem Ausblick, mit bis zu 3 zusätzlichen Abrufen. Bei eingeschaltetem Ausblick entstehen keine Zusatz-Abrufe.
- **Keine Änderung an SMS, Telegram, Premium-SMS:** der WL-Token bleibt entfernt (#479).
- **Labelverteilung:** durch die Lead-Time-Begrenzung in `compute_confidence_pct` liegen Werte weiter Tage niedriger; WECHSELHAFT und FRAGIL treten öfter auf. Fachlich gewollt (#479: Minimum der Folge-Etappen).

## Expected Behavior

- **Input:** Trip mit Folge-Etappen, `show_stability` an, Trend an oder aus
- **Output:** `StabilityResult(label, confidence_pct)` oder `None`; E-Mail zeigt Block "Wetterlage" bei Ergebnis
- **Side effects:** Fallback-Abruf (Wetter plus Ensemble, bis zu 3 Folge-Etappen) nur bei `show_stability` an und Trend aus bzw. ohne Werte

## Test Plan

### Automated Tests (TDD RED)

Test-Politik: kein `Mock()`/`patch()`-Theater. Echte `SegmentWeatherData`/`TrendResult`-Fixtures; Netzzugriff in Kern-Tests nur über vorhandene injizierbare Nahtstellen (z. B. die bestehende Abruf-Funktion der Scheduler-Methoden).

- [ ] Test 1: GIVEN Tagesetappe ohne Mitternacht und Trend mit Konfidenzwerten WHEN die Anreicherung gebaut wird THEN `stability_result` ist gesetzt.
- [ ] Test 2: GIVEN Ausblick aus und `show_stability` an WHEN die Anreicherung gebaut wird THEN Wetterlage kommt über den Fallback-Abruf der Folge-Etappen.
- [ ] Test 3: GIVEN gleicher Trip WHEN Vorschau und Versand gebaut werden THEN beide liefern dasselbe Label.
- [ ] Test 4: GIVEN letzte Etappe WHEN berechnet wird THEN kein Ergebnis.
- [ ] Test 5: GIVEN `show_stability` aus WHEN gebaut wird THEN kein Ergebnis und die Abruf-Nahtstelle wird nicht aufgerufen.
- [ ] Test 6: GIVEN Konfidenz aller Folge-Etappen `None` WHEN gebaut wird THEN kein Block und die Mail wird trotzdem gebaut.
- [ ] Test 7: GIVEN Punkte der heutigen Etappe nach UTC-Mitternacht (Ortsdatum = heute) WHEN berechnet wird THEN zählen sie nicht als Folgetag.
- [ ] Test 8: GIVEN Folge-Etappen mit Konfidenz 90/60/40 und eine vierte mit 10 WHEN berechnet wird THEN Label FRAGIL aus Minimum 40, vierte Etappe ignoriert; mit 90/80/78 STABIL, bei 74 WECHSELHAFT (Grenzen 75/50).
- [ ] Test 9: GIVEN Folge-Etappe außerhalb des Vorhersagehorizonts WHEN berechnet wird THEN sie fließt nicht ein.

## Acceptance Criteria

- **AC-1:** Given ein Trip mit Folge-Etappen, einer heutigen Tagesetappe ohne UTC-Mitternacht, aktivem Schalter Großwetterlage und aktivem Ausblick / When die Trip-Mail gebaut wird / Then enthält sie den Block "Wetterlage" mit STABIL, WECHSELHAFT oder FRAGIL.
  - Test: Trip-Briefing für eine Tagesetappe bauen und prüfen, dass die Wetterlage mit dem erwarteten Label erscheint (Test 1).

- **AC-2:** Given aktiver Schalter Großwetterlage und ausgeschalteter Ausblick / When die Trip-Mail gebaut wird / Then erscheint die Wetterlage über einen Fallback-Abruf der nächsten Folge-Etappen.
  - Test: Briefing ohne Ausblick bauen; Wetterlage ist vorhanden und die Abruf-Nahtstelle wurde für die Folge-Etappen genutzt (Test 2).

- **AC-3:** Given derselbe Trip mit gleichem Wetterstand / When die Vorschau und der Versand der Mail erzeugt werden / Then zeigen beide dieselbe Wetterlage.
  - Test: Vorschau und Versandpfad nebeneinander bauen und Label vergleichen (Test 3).

- **AC-4:** Given die heutige Etappe ist die letzte Etappe des Trips / When die Trip-Mail gebaut wird / Then erscheint kein Wetterlage-Block.
  - Test: Briefing für die letzte Etappe bauen; kein Ergebnis (Test 4).

- **AC-5:** Given der Schalter Großwetterlage ist ausgeschaltet / When die Trip-Mail gebaut wird / Then erscheint kein Wetterlage-Block und es findet kein zusätzlicher Abruf statt.
  - Test: Briefing mit ausgeschaltetem Schalter bauen; kein Block, Abruf-Nahtstelle bleibt ungenutzt (Test 5).

- **AC-6:** Given die Konfidenz aller Folge-Etappen fehlt wegen eines Ensemble-Fehlers / When die Trip-Mail gebaut wird / Then erscheint kein Wetterlage-Block und die Mail wird trotzdem fertig gebaut.
  - Test: Folge-Etappen ohne Konfidenzwerte; Mail entsteht ohne Block und ohne Fehler (Test 6).

- **AC-7:** Given Punkte der heutigen Etappe liegen nach UTC-Mitternacht, aber am Ortsdatum der heutigen Etappe / When die Wetterlage berechnet wird / Then zählen diese Punkte nicht als Folgetag, die Zuordnung erfolgt über das Ortsdatum der Folge-Etappe.
  - Test: Nur Punkte der heutigen Etappe nach UTC-Mitternacht, keine Folge-Etappen-Werte; kein Label (Test 7).

- **AC-8:** Given bis zu 3 nächste Folge-Etappen im Vorhersagehorizont mit unterschiedlicher Konfidenz / When die Wetterlage berechnet wird / Then entspricht das Label dem Minimum dieser Konfidenzen mit den Schwellen 75 (STABIL) und 50 (WECHSELHAFT), alles darunter ist FRAGIL.
  - Test: Wertekombinationen an den Grenzen 75/74 und 50/49 sowie eine vierte Etappe, die ignoriert wird (Tests 8 und 9).

## Definition of Done

- AC-1 bis AC-8 durch benannte Kern-Tests in `tests/tdd/test_fix_3396_grosswetterlage_tagesetappe.py` belegt; die Tests für AC-1 und AC-2 waren vor der Umsetzung nachweislich rot (Tagesetappe ohne Wetterlage).
- Adversary mit Mutations-Gegenprobe (u. a. Fallback entfernt, UTC-Datumsfilter wieder eingesetzt, `min` durch `max` ersetzt, Schalter-Prüfung vor dem Fallback entfernt) ohne offenes Finding.
- Zeitzonen-Wächter grün ohne den Register-Eintrag `weather_pattern.py::compute_for_trip::0`.
- Staging: echt zugestellte Trip-Mail einer Tagesetappe mit Folge-Etappen zeigt den Wetterlage-Block (DE und EN), Briefing-Mail-Validator grün.
- Alle 6 CI-Checks grün, Prod-Deploy mit Selftest-Exit 0.

## Known Limitations

- Fallback kostet bis zu 3 zusätzliche Abrufe, nur bei Ausblick aus und Schalter an.
- Label wird bei weit entfernten Tagen häufiger WECHSELHAFT oder FRAGIL (Lead-Time-Begrenzung, gewollt).
- Der Ort für die Konfidenz ist je Folge-Etappe, nicht der heutige Anker.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Bugfix innerhalb der bestehenden Entscheidung #479 (Label aus Folge-Etappen-Konfidenz); die Abweichung beschränkt sich auf einen dokumentierten Fallback und berührt keine ADR-Entscheidungsfläche.

## Changelog

- 2026-11-30: Initial spec created (Bug #3396, Variante A)
