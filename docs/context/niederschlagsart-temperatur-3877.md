# Context: Niederschlagsart passt nicht zur Temperatur (#3877)

## Request Summary
Briefings zeigen „Niederschlagsart Regen“ bei tiefem Frost (und seltener „Schnee“ bei Wärme). Gemessen an echten Gipfeln und Talorten, siehe Intake-Befund (Issue-Kommentar, `docs/artifacts/niederschlagsart-temperatur-3877/intake-befund.md`). Beheben in der gemeinsamen Datenquelle, für alle vier Kanäle, Trip und Orte.

## Related Files
| File | Relevance |
|------|-----------|
| `src/providers/openmeteo.py` | `_parse_precip_type` (Z. 779) liest nur Code und Menge; Aufrufe in `_parse_response` (Z. 1064) und `_derive_thunder_fields` (Z. 521); Code-Mengen Z. 287-293 |
| `src/services/weather_metrics.py` | `get_weather_emoji` und `_WMO_SEVERITY` lesen `wmo_code`; `_compute_precip_type` bildet den Tageswert |
| `src/output/renderers/email/helpers.py`, `trip_report.py` | reichen `wmo_code` als Symbol in der Sonnenschein-Spalte durch |
| `api/routers/mcp_wetter.py`, `api/routers/compare.py` | geben `wmo_code` je Stunde nach außen |
| `src/output/renderers/sms_trip.py`, `orte_sms.py`, `metric_format.py` | zeigen nur den fertigen Wert, keine eigene Ableitung |
| `src/providers/geosphere.py` | eigene Niederschlagsart aus Modellfeld, nicht betroffen |

## Existing Patterns
- Ableitungen aus dem Wettercode sitzen als kleine `_parse_*`-Funktionen im Provider, der Ersatzmodell-Weg füllt nur Lücken.
- Tests: `tests/tdd/test_fix_3245_niederschlagsart.py` mit lokalem HTTP-Server über den echten `fetch_forecast`.

## Dependencies
- Upstream: Open-Meteo (`weather_code`, `precipitation`, `temperature_2m` auf Ortshöhe).
- Downstream: Mail, Telegram, SMS, Premium-SMS (Trip und Orte), MCP-Wetterausgabe, Wettersymbol.

## Existing Specs
- `docs/specs/modules/fix_3245_niederschlagsart.md`: AC-3 (Gewitter ergibt immer Regen) wird bei Frost geändert. Die dort verworfene Temperatur-Heuristik betraf nur Schneeregen.
- ADR-0095 (Kanal-Parität), ADR-0106 (Anzeigegröße ohne Ampel).

## Risks & Considerations
- Gefrierender Regen ist sicherheitsrelevant und darf im plausiblen Bereich nie verschwinden.
- Gewitter- und Hagelableitung müssen unverändert bleiben.
- Wort und Symbol dürfen sich nicht widersprechen.
- Temperatur kann fehlen, dann gilt das bisherige Verhalten.

## Vorüberlegung für die Analyse (noch nicht entschieden)
- Weg A: Wettercode einmal im Provider an die Temperatur angleichen (Menge bleibt), Art und Symbol folgen daraus. Folge: MCP- und Vergleichs-Ausgabe zeigen den angeglichenen Code statt des Rohwerts. Gewittercodes bleiben unverändert (es gibt keinen Schneegewitter-Code), nur die Art wird Schnee.
- Weg B: Code roh lassen, nur die Art in `_parse_precip_type` korrigieren. Kleiner, aber das Symbol zeigt weiter Regen bei Frost.
- Tendenz A, weil Wort und Symbol nur so ohne Eingriff in drei Darstellungsstellen übereinstimmen.
- Offen: gefrierender Regen (56/57/66/67) bei -50 °C oder bei +8 °C widerspricht ebenfalls; Grenze belegen (Vorsicht: sicherheitsrelevant, im plausiblen Bereich nie ändern).
- Offen: `elevation=nan`-Gegenprobe für die Ursachenvermutung; Temperatur, die erst aus dem Ersatzmodell nachgefüllt wird.

## Auftrag der Leitung
- Nur in diesem Worktree arbeiten (Basis origin/main), den Server-Checkout nicht anfassen.
- Intake-Befund liegt unter `docs/artifacts/` (gitignored): beim Commit `git add -f`.
- Nach Abschluss Ergebnis per `herdr agent prompt` an die Leitung wAQ:p1 (Gregor Dirigent) melden, danach den eigenen Bereich zeitversetzt schließen.

## Analysis

### Type
Bug

### Ursache (belegt, `docs/artifacts/niederschlagsart-temperatur-3877/messung_ursache.py`, 25 Orte, 38 Tage, 15.12.2026)
1. **Höhenumrechnung:** Open-Meteo rechnet die Temperatur auf die Ortshöhe um, der Wettercode bleibt auf Gitterhöhe. Mit `elevation=nan` verschwinden die Widersprüche: Kilimanjaro 734 → 0 Regenstunden unter -2 °C (bis 5,17 mm), Monte Cinto ECMWF 228 → 0, Zugspitze 57 → 0; umgekehrt Geiranger 27 → 0 Schneestunden ab 5 °C, Lauterbrunnen 29 → 0.
2. **Spurenmengen bei ECMWF:** 0,03 bis 0,07 mm werden auch ohne Umrechnung und im Flachland als Regen-Code geliefert (Jakutsk bis -48 °C, Denali 27 → 27, Everest 21 → 21, Moskau 33 → 33).
3. Beides trifft dieselbe Codestelle: Art und Symbol folgen dem Code, nie der Temperatur.

Damit ist die Vermutung aus dem Intake-Befund bestätigt. Es sind keine reinen Testort-Fehler.

### Varianten
| | Weg | Eingriff | Bewertung |
|---|---|---|---|
| A | Code einmal je Abruf in `_abschliessen` an die Temperatur angleichen, Art daraus neu bilden | 1 neue Funktion + 1 Aufruf | **Empfohlen.** Wort, Symbol, MCP und Vergleich stimmen überein; läuft nach dem Lückenfüllen, also mit der endgültigen Temperatur. Vorbild `normalisiere_bewoelkung` (ADR-0122) |
| B | Nur `_parse_precip_type` mit Temperatur | 1 Funktion, 2 Aufrufe | Symbol zeigt weiter Regen bei Frost; im Ersatzmodell-Weg fehlt dort die Temperatur (nur fehlende Größen werden abgerufen) |
| C | Abruf mit `elevation=nan` | Abrufparameter | Temperatur wäre am Ort falsch (kippt #1991), Ursache 2 bliebe |
| D | `rain`/`snowfall` zusätzlich abrufen | Parameter, Cache, Fixtures | Quelle liefert in Ursache 2 selbst `snowfall` 0,0; hilft nicht |

### Regel
- Unter -2 °C: Regen-Codes werden Schnee-Codes gleicher Stärke (51/61→71, 53/63→73, 55/65→75, 80/81→85, 82→86). Gewitter 95/96/99 behält den Code (Symbol, Gewitter, Hagel unverändert), die Art wird Schnee.
- Ab +5 °C: Schnee-Codes werden Regen-Codes (71→61, 73→63, 75→65, 77→51, 85→80, 86→82).
- Dazwischen gilt die Quelle. Jennings 2018: Regen/Schnee-Grenze an 95 % der Stationen zwischen -0,4 und 2,4 °C, beide Schwellen liegen mit Abstand außerhalb.
- Gefrierender Regen (56/57/66/67) bleibt immer unangetastet (sicherheitsrelevant). Gemessen: 10 Stunden, alle zwischen -6 und +5 °C; kein offensichtlicher Widerspruch beobachtet.
- Fehlt Temperatur oder Code: unverändert. Trockene Stunden bekommen nie eine Art. Mengen, Neuschnee und Gewitterstufe bleiben.

### Affected Files
| File | Change Type | Description |
|------|-------------|-------------|
| `src/app/precip_consistency.py` | CREATE | Angleichung (reine, idempotente Domänenfunktion über die Zeitreihe, Vorbild `src/app/cloud_cover.py`) |
| `src/providers/openmeteo.py` | MODIFY | ein Aufruf in `_abschliessen` |
| `src/providers/fixture.py` | MODIFY | derselbe Aufruf im Offline-Spiegel (wie ADR-0122) |
| `tests/tdd/test_fix_3877_niederschlagsart_temperatur.py` | CREATE | Kern-Tests über `fetch_forecast` und alle Kanäle |
| `docs/reference/decision_matrix.md`, `docs/adr/0138-…` | MODIFY/CREATE | Quelle und Regel; `wmo_code` ist nicht mehr der Rohcode |

### Scope Assessment
- Files: 3 Code, 1 Test, Doku · LoC: ca. +60 · Risk Level: LOW bis MEDIUM (gemeinsame Datenquelle aller Kanäle)

### Dependencies
Nachgelagert lesen alle Stellen `dp.wmo_code`/`dp.precip_type`. Schnee-Codes haben in `_WMO_SEVERITY` einen höheren Rang als Regen: der Tagescode wird bei Frost höchstens zu Schnee, Gewitter bleibt vorn.

### Open Questions
- keine für den PO; die Schwellen sind belegt.

### Gegenprüfung (Teilagent, nur lesend; Variante A bestätigt)
Auflagen für die Spec:
- Punkte ohne `wmo_code` bleiben ganz unberührt, auch ihre `precip_type` (GeoSphere-Reihe im Totalausfall läuft ebenfalls durch `_abschliessen`).
- Die Regel dreht nur eine vorhandene Art (Regen/Schnee) und legt nie eine an; trockene Stunden bleiben ohne Art.
- Aufruf nach `_enrich_thunder`, neben `normalisiere_bewoelkung`; gleicher Aufruf in `fixture.py`.
- `wmo_code` ist danach nicht mehr der Rohcode: ADR und `decision_matrix.md` nennen es.
