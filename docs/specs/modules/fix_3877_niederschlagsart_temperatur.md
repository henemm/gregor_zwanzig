---
entity_id: fix_3877_niederschlagsart_temperatur
type: bugfix
created: 2026-12-15
updated: 2026-12-15
status: implemented
version: "1.0"
workflow: niederschlagsart-temperatur-3877
tags: [openmeteo, precip_type, wmo_code, kanal-paritaet]
supersedes: [fix_3245_niederschlagsart (AC-3 für Frost)]
---

# Niederschlagsart und Wettersymbol folgen der Temperatur (#3877)

## Approval

- [ ] Approved

## Purpose

Briefings zeigen bei strengem Frost „Regen“ (Wort, Kürzel und Symbol) und seltener bei Wärme „Schnee“, weil Art und Symbol allein dem Wettercode der Quelle folgen, nie der Temperatur am Ort. Der Wettercode wird künftig einmal je Abruf an die endgültige Temperatur angeglichen; Art, Symbol, MCP- und Vergleichsausgabe folgen daraus und widersprechen sich nicht mehr.

## Source

- **File:** `src/app/precip_consistency.py` (neu)
- **Identifier:** `gleiche_niederschlagsart_an(timeseries)`; ein Aufruf in `OpenMeteoProvider._abschliessen` (`src/providers/openmeteo.py`) nach `_enrich_thunder`, neben `normalisiere_bewoelkung`; derselbe Aufruf im Offline-Spiegel `src/providers/fixture.py`

Schicht: Python-Core (`src/app/`, `src/providers/`). Kein Go- und kein Frontend-Code betroffen.

### Querschnitts-Prüfpunkte

- **Trip/Ortsvergleich-Teilung:** Trip und Orte holen über denselben `fetch_forecast`; die Änderung sitzt an dieser einen gemeinsamen Stelle, kein Pendant, keine Neuanlage einer Komponente.
- **Mandantentrennung:** nicht betroffen. Es werden keine Nutzerdaten bewegt, kein Endpoint, keine `user_id`.
- **Kanal-Parität (ADR-0095):** E-Mail, Telegram, SMS (`PT:`) und Premium-SMS lesen dieselbe Datenquelle; Wort, Kürzel und Symbol ändern sich identisch, nur die Form ist kanalgerecht.

## Scope

- **LoC:** ca. +60 Produktivcode, dazu eine Testdatei
- **Files:** 3 Code, 1 Test, Doku
- **Effort:** low (Risiko niedrig bis mittel, weil gemeinsame Datenquelle aller Kanäle)

### Affected Files

| Datei | Change | Beschreibung |
|---|---|---|
| `src/app/precip_consistency.py` | CREATE | reine, idempotente Funktion über die Zeitreihe, Vorbild `src/app/cloud_cover.py` |
| `src/providers/openmeteo.py` | MODIFY | ein Aufruf in `_abschliessen`; `_parse_precip_type` bleibt unverändert |
| `src/providers/fixture.py` | MODIFY | derselbe Aufruf im Offline-Spiegel (wie ADR-0122) |
| `tests/tdd/test_fix_3877_niederschlagsart_temperatur.py` | CREATE | Kern-Tests über den echten `fetch_forecast` |
| `docs/adr/0139-niederschlagsart-folgt-der-temperatur.md`, `docs/adr/README.md` | CREATE / MODIFY | Entscheidung und Index-Zeile |
| `docs/reference/decision_matrix.md` | MODIFY | Quelle und Regel; `wmo_code` ist nicht mehr der Rohcode |
| `docs/specs/modules/fix_3245_niederschlagsart.md` | MODIFY | Hinweis bei AC-3 (siehe Known Limitations), erst mit der Umsetzung |

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `app.models.NormalizedTimeseries`, `ForecastDataPoint` (`t2m_c`, `wmo_code`, `precip_type`) | model | Eingang und Ziel der Angleichung |
| `app.models.PrecipType` | enum | RAIN, SNOW; FREEZING_RAIN und MIXED bleiben unangetastet |
| `app.cloud_cover.normalisiere_bewoelkung` | function | Muster (reine, idempotente Normalisierung am Abruf-Ausgang, ADR-0122) |
| `providers.openmeteo` (`_abschliessen`, `_enrich_thunder`, `_parse_precip_type`) | module | Einhängepunkt; Gewitter- und Hagelableitung laufen davor unverändert |
| `services.weather_metrics` (`get_weather_emoji`, `_WMO_SEVERITY`, `_compute_precip_type`) | module | Leser von `wmo_code`; Schnee-Codes haben höheren Rang als Regen, Gewitter bleibt vorn |
| `api/routers/mcp_wetter.py`, `api/routers/compare.py` | modules | geben `wmo_code` je Stunde nach außen |
| ADR-0095, ADR-0106, ADR-0122 | ADR | Kanal-Parität; Anzeigegröße ohne Ampel; Normalisierung am Abruf-Ausgang |

## Implementation Details

**Ursache (gemessen, 25 Orte, 38 Tage):** (1) Open-Meteo rechnet die Temperatur auf die Ortshöhe um, der Wettercode bleibt auf Gitterhöhe; mit `elevation=nan` verschwinden die Widersprüche (Kilimanjaro 734 → 0 Regenstunden unter -2 °C, Geiranger 27 → 0 Schneestunden ab 5 °C). (2) ECMWF liefert Spurenmengen von 0,03 bis 0,07 mm auch ohne Umrechnung als Regen-Code (Jakutsk bis -48 °C).

**Regel je Datenpunkt** (nur wenn `wmo_code` und `t2m_c` vorhanden sind):

| Temperatur | Codes | vorhandene Art |
|---|---|---|
| unter -2,0 °C (genau -2,0 bleibt) | 51/61→71, 53/63→73, 55/65→75, 80/81→85, 82→86; 95/96/99 bleiben | RAIN wird SNOW |
| ab 5,0 °C (genau 5,0 zählt dazu) | 71→61, 73→63, 75→65, 77→51, 85→80, 86→82 | SNOW wird RAIN |
| dazwischen | Quelle gilt | unverändert |

- 56/57/66/67 samt FREEZING_RAIN bleiben bei jeder Temperatur unangetastet (sicherheitsrelevant; gemessen 10 Stunden, alle zwischen -6 und +5 °C, kein offensichtlicher Widerspruch). MIXED bleibt unangetastet.
- Punkte ohne `wmo_code` oder ohne Temperatur bleiben ganz unberührt, auch ihre `precip_type` (z. B. GeoSphere-Reihe im Totalausfall, die ebenfalls durch `_abschliessen` läuft).
- Es wird nie eine Art angelegt: trockene Stunden (0,0 mm) bleiben ohne Art, ihr Code folgt derselben Regel, damit das Symbol nicht Regen bei Frost zeigt. Menge, Neuschnee, `thunder_level` und `hail_flag` bleiben unverändert.
- Die Temperatur ist die endgültige nach dem Lückenfüllen, auch wenn sie erst aus dem Ersatzmodell kommt; deshalb läuft die Funktion nach `_enrich_thunder`, nicht in `_parse_response`.
- Idempotent: die Ausgabe bleibt bei erneutem Lauf unverändert (die Regel bildet nur auf Codes ab, die selbst wieder Fixpunkte sind).
- Danach ist `wmo_code` nicht mehr der Rohcode der Quelle (ADR-0139, `decision_matrix.md`).

**Schwellen:** Jennings et al. 2018 (Nature Communications): die Grenze Regen/Schnee liegt an 95 % der Stationen zwischen -0,4 und 2,4 °C; -2 und 5 °C liegen mit Abstand außerhalb, die Regel greift nur bei eindeutigem Widerspruch.

**Verworfene Varianten:**
- B (nur `_parse_precip_type` mit Temperatur): Symbol zeigt weiter Regen bei Frost, und im Ersatzmodell-Weg fehlt dort die Temperatur.
- C (Abruf mit `elevation=nan`): Temperatur am Ort wäre falsch (kippt #1991), Ursache 2 bliebe.
- D (`rain`/`snowfall` zusätzlich abrufen): Parameter-, Cache- und Fixture-Eingriff, und die Quelle liefert in Ursache 2 selbst `snowfall` 0,0.

## Expected Behavior

- **Input:** Zeitreihe nach dem Lückenfüllen mit `t2m_c`, `wmo_code`, `precip_type`.
- **Output:** `wmo_code` und `precip_type` je Stunde gemäß Regel; Tageswert, Wort, Kürzel, Symbol, MCP- und Vergleichsausgabe leiten daraus ab.
- **Side effects:** keine; kein neuer Abrufparameter, kein Cache-Eingriff.

## Test Plan

### Automated Tests (TDD RED)

Kern-Schicht, lokaler HTTP-Server liefert eine OpenMeteo-förmige Antwort an den echten `fetch_forecast` (Muster `tests/tdd/test_fix_3245_niederschlagsart.py`), keine Mocks:

- [ ] GIVEN Code 61 bei -10 °C WHEN `fetch_forecast` THEN Code 71 und SNOW; gleich für 51, 53, 55, 63, 65, 80, 81, 82
- [ ] GIVEN Code 73 bei 8 °C WHEN `fetch_forecast` THEN Code 63 und RAIN; gleich für 71, 75, 77, 85, 86
- [ ] GIVEN Temperaturen -2,0, -2,1, 4,9 und 5,0 °C WHEN `fetch_forecast` THEN nur -2,1 und 5,0 ändern
- [ ] GIVEN Codes 56/57/66/67 bei -30 °C und bei +9 °C WHEN `fetch_forecast` THEN Code und FREEZING_RAIN unverändert
- [ ] GIVEN Code 95/96/99 mit Hagel bei -8 °C WHEN `fetch_forecast` THEN Art SNOW, Code, `thunder_level` und `hail_flag` unverändert
- [ ] GIVEN Stunde ohne Temperatur, Stunde ohne Code WHEN `fetch_forecast` THEN `precip_type`, Code und Mengen unverändert
- [ ] GIVEN Code 61 bei 0,0 mm und -10 °C WHEN `fetch_forecast` THEN keine Art, Menge 0,0, Code 71 (Symbol passt zur Temperatur)
- [ ] GIVEN Primärmodell ohne Temperatur bzw. ohne Wettercode, Ersatzmodell liefert sie WHEN `fetch_forecast` THEN Regel greift mit dem Ersatzwert
- [ ] GIVEN Frostort und Wärmeort, Trip und Orte WHEN Briefing gerendert (Mail DE/EN, Telegram, SMS, Premium-SMS) THEN überall Schnee bzw. Regen, nie der Widerspruch
- [ ] GIVEN Frost-Stunde WHEN MCP-Wetterausgabe und Vergleichs-API THEN `wmo_code` ist ein Schnee-Code
- [ ] GIVEN `gleiche_niederschlagsart_an` zweimal angewandt, und Offline-Datenquelle mit denselben Werten THEN identisches Ergebnis

## Definition of Done

- AC-1 bis AC-10 durch Kern-Tests belegt, Tests vorher rot, danach grün.
- Staging-Nachweis: echt zugestelltes Briefing eines Frostorts in Mail und Telegram, in dem nie „Regen“ als Art steht (Validator laut `mail_validators.md`).
- ADR-0139, Index und `decision_matrix.md` aktualisiert; Hinweis in `fix_3245_niederschlagsart.md` AC-3 eingetragen.

## Acceptance Criteria

- **AC-1:** Given die Quelle meldet bei strengem Frost (z. B. -10 °C) Regen / When das Briefing für diese Stunde erstellt wird / Then steht als Art Schnee und das Wettersymbol ist ein Schneesymbol, nie Regen.
  - Test: lokaler Wetter-Server liefert Regencodes (u. a. 61, 80) bei -10 °C; der Abruf ergibt Schneecode und SNOW, Wort und Symbol im Briefing passen zusammen.

- **AC-2:** Given die Quelle meldet ab 5 °C Schnee / When das Briefing erstellt wird / Then steht als Art Regen und das Symbol ist ein Regensymbol.
  - Test: Schneecodes (u. a. 73, 85, 77) bei 8 °C ergeben Regencode gleicher Stärke und RAIN.

- **AC-3:** Given die Temperatur liegt im Übergangsbereich / When das Briefing erstellt wird / Then gilt die Angabe der Quelle; genau -2,0 °C und 4,9 °C bleiben unverändert, -2,1 °C und genau 5,0 °C werden angeglichen.
  - Test: vier Stunden mit -2,0, -2,1, 4,9 und 5,0 °C und passendem Quellcode; nur die Stunden bei -2,1 und 5,0 ändern Code und Art.

- **AC-4:** Given die Quelle meldet gefrierenden Regen oder gefrierenden Niesel (Code 56, 57, 66, 67) / When das Briefing erstellt wird / Then bleiben Code und Art gefrierender Regen bei jeder Temperatur erhalten, denn die Warnung davor darf nie verschwinden.
  - Test: diese Codes bei -30 °C und +9 °C ergeben unveränderten Code und FREEZING_RAIN.

- **AC-5:** Given ein Gewitter mit Niederschlag (Code 95, 96, 99, auch mit Hagel) bei Frost / When das Briefing erstellt wird / Then ist die Art Schnee, während Gewitterstufe, Hagelhinweis und Gewittersymbol bleiben.
  - Test: Code 96 mit Hagelsignal bei -8 °C ergibt SNOW, Code 96, unveränderte Gewitterstufe und unverändertes `hail_flag`.

- **AC-6:** Given eine trockene Stunde, eine Stunde ohne Temperatur oder eine ohne Wettercode / When das Briefing erstellt wird / Then entsteht nie eine neue Art, alle Mengen bleiben unverändert und es gibt keinen Fehler; ohne Temperatur oder ohne Wettercode bleibt die Stunde ganz unverändert, bei einer trockenen Stunde (0,0 mm) passt sich nur ein vorhandenes Regen- oder Schneesymbol der Temperatur an.
  - Test: Stunden ohne Temperatur bzw. ohne Code ergeben unveränderte Werte; Code 61 bei 0,0 mm und -10 °C ergibt Code 71 ohne Art; eine vorhandene Art ohne Code, z. B. aus der GeoSphere-Reihe, bleibt erhalten.

- **AC-7:** Given Temperatur oder Wettercode fehlen im Hauptmodell und kommen erst aus dem Ersatzmodell / When das Briefing erstellt wird / Then gilt die Regel mit dem endgültigen Wert.
  - Test: Zwei-Modell-Antwort, Hauptmodell ohne Temperatur bzw. Code, Ersatzmodell liefert Frost und Regencode; Ergebnis Schnee.

- **AC-8:** Given ein Frostort und ein Wärmeort im Trip- und im Orte-Briefing / When Mail (Deutsch, Englisch), Telegram, SMS und Premium-SMS erzeugt werden / Then nennen alle vier Kanäle dieselbe passende Art (Wort bzw. Kürzel `PT:S`/`PT:R`); wo ein Kanal ein Wettersymbol zeigt, passt es dazu.
  - Test: gerenderte Ausgabe je Kanal für Trip und Orte; keine Mail- oder Telegram-Zeile mit „Regen“ bei Frost.

- **AC-9:** Given Wetterdaten für eine Frost-Stunde werden über die MCP-Wetterausgabe oder die Vergleichs-API abgefragt / When die Antwort erzeugt wird / Then nennt sie einen zur Temperatur passenden Wettercode.
  - Test: beide Endpunkte liefern für die Frost-Stunde einen Schnee-Code statt des Rohcodes.

- **AC-10:** Given die Angleichung wurde schon einmal angewandt oder die Daten kommen aus der Offline-Datenquelle / When sie erneut angewandt wird bzw. das Briefing erstellt wird / Then ändert sich nichts mehr und die Offline-Quelle verhält sich wie die Live-Quelle.
  - Test: zweimaliger Aufruf liefert identische Zeitreihe; Offline-Fixture mit Frost und Regencode ergibt Schnee wie der Abruf.

## Known Limitations

- Der Go-Provider `internal/provider/openmeteo` bleibt unverändert; Briefings laufen allein über den Python-Provider.
- Zwischen -2 und 5 °C können Quelle und Temperatur leicht auseinanderliegen; dort gilt bewusst die Quelle.
- Gefrierender Regen bei extremer Temperatur (z. B. -50 °C oder +8 °C) bleibt bewusst stehen.
- Die Mengen-Größe heißt weiter „Regen“ (Name der Metrik, nicht die Art).
- Gewitter bei Frost behält das Gewittersymbol, nur die Art wird Schnee (es gibt keinen Schneegewitter-Code).
- AC-3 aus `fix_3245_niederschlagsart.md` („Gewitter ergibt immer Regen“) wird für Frost abgelöst; der Hinweis dort wird als Teil der Umsetzung eingetragen, nicht mit dieser Spec.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0139 (neu, `docs/adr/0139-niederschlagsart-folgt-der-temperatur.md`)
- **Rationale:** `wmo_code` ist nach dem Abruf nicht mehr der Rohcode der Quelle, sondern der an die Ortstemperatur angeglichene; das ist eine Entscheidung über die gemeinsame Datenquelle aller Kanäle und braucht Nachvollziehbarkeit. Ergänzt ADR-0122 (gleiches Muster), ändert ADR-0095 und ADR-0106 nicht.

## Changelog

- 2026-12-15: Initial spec created (Issue #3877)
