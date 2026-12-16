---
entity_id: fix_3245_niederschlagsart
type: bugfix
created: 2026-11-30
updated: 2026-11-30
status: draft
version: "1.0"
workflow: fix-3245-niederschlagsart
tags: [openmeteo, precip_type, kanal-paritaet]
superseded_by: [fix_3877_niederschlagsart_temperatur (AC-3 für Frost)]
---

# Niederschlagsart aus dem Wettercode der Vorhersage ableiten (#3245)

## Approval

- [ ] Approved

## Purpose

Die Metrik Niederschlagsart (`precip_type`, SMS-Kürzel `PT`) ist wählbar, zeigt aber in jedem Briefing "–", weil die Vorhersagequelle (OpenMeteo) den Wert fest leer lässt. Die Art wird künftig je Stunde aus dem bereits abgerufenen WMO-Wettercode abgeleitet, sodass Trip- und Orte-Briefings in allen vier Kanälen Regen, Schnee oder gefrierenden Regen zeigen.

## Source

- **File:** `src/providers/openmeteo.py`
- **Identifier:** neue Funktion `_parse_precip_type(weather_code, precip_mm)`; Aufrufe in `_parse_response` (Datenpunkt-Bau, bisher `precip_type=None`) und `_derive_thunder_fields` (Fallback-Pfad, via `_merge_fallback`)

Schicht: Python-Core (`src/providers/`, `src/app/`, `src/services/`). Kein Go- und kein Frontend-Code betroffen; der Go-Provider `internal/provider/openmeteo/provider.go` (nur MCP-Wetterwerkzeug) bleibt bewusst ausgenommen, Briefings laufen ausschließlich über den Python-Provider.

### Querschnitts-Prüfpunkte

- **Trip/Ortsvergleich-Teilung:** Trip, Orte, Ausblick und Mehrtages-Briefings holen über `provider.fetch_forecast`. Die Änderung sitzt an dieser einen gemeinsamen Stelle, es gibt kein Pendant und keine Neuanlage einer Komponente; Trip und Orte profitieren identisch.
- **Mandantentrennung:** nicht betroffen. Es werden keine Nutzerdaten bewegt, nur Wetter-Rohdaten pro Ort abgeleitet; kein neuer Endpoint, keine `user_id`-Nutzung.
- **Kanal-Parität (ADR-0095):** Alle vier Kanäle (E-Mail, Telegram, SMS, Premium-SMS) lesen dieselbe Datenquelle (`dp.precip_type` bzw. `precip_type_dominant`) und sind seit #3139 auf Wort bzw. Kürzel eingestellt. Gleicher Inhalt, kanalgerechte Form.

## Scope

- **LoC:** ca. 25-40 Produktiv, dazu eine Testdatei
- **Files:** 5
- **Effort:** low

### Affected Files

| Datei | Change | Beschreibung |
|---|---|---|
| `src/providers/openmeteo.py` | MODIFY | Code-Mengen neben `THUNDER_CODES`; `_parse_precip_type` neben `_parse_hail_flag`; Aufruf in `_parse_response` und im Fallback-Pfad `_derive_thunder_fields` |
| `src/app/metric_catalog.py` | MODIFY | `providers` für `precip_type`: openmeteo auf True (Flagge wird nirgends ausgewertet, Katalog wird wahr) |
| `src/services/weather_metrics.py` | MODIFY (klein) | Rangtabelle der Tagesaggregation um `FREEZING_RAIN` ergänzen, damit gefrierender Regen bei Gleichstand gewinnt |
| `tests/tdd/test_fix_3245_niederschlagsart.py` | CREATE | Kern-Tests, lokaler HTTP-Server nach Muster `tests/tdd/test_hail_flag_wmo_signal.py`, keine Mocks |
| `docs/reference/decision_matrix.md` | MODIFY | Zeile Niederschlagsart: Quelle OpenMeteo-Wettercode, kein Schneeregen |

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `app.models.PrecipType` | enum | Zielwerte RAIN, SNOW, FREEZING_RAIN (MIXED bleibt ungenutzt aus dieser Quelle) |
| `providers.openmeteo` (`weather_code`, `THUNDER_CODES`, `_parse_hail_flag`, `_merge_fallback`) | module | Wettercode je Stunde, Vorbild-Muster, Fallback-Modelle |
| `services.weather_metrics._compute_precip_type` | function | Tageswert: häufigste Art, Gleichstand schlimmste |
| `output.metric_format.precip_type_label` | function | Wort DE/EN (seit #3139) |
| `output.renderers.sms_trip`, `orte_sms`, `output.tokens.builder` | modules | Kürzel R/M/S/G, Token `PT:` |
| `output.renderers.email.helpers`, `compare_html` | modules | Mail-Darstellung Trip und Orte |
| ADR-0095, ADR-0106 | ADR | Kanal-Parität; Niederschlagsart ist reine Anzeigegröße ohne Ampel |

## Implementation Details

Mapping je Stunde aus dem WMO-Wettercode (Open-Meteo-Doku):

- RAIN: 51/53/55 (Niesel), 61/63/65 (Regen), 80/81/82 (Schauer), 95/96/99 (Gewitter, ggf. mit Hagel)
- FREEZING_RAIN: 56/57 (gefrierender Niesel), 66/67 (gefrierender Regen)
- SNOW: 71/73/75 (Schnee), 77 (Schneegriesel), 85/86 (Schneeschauer)
- None: 0-3, 45, 48, unbekannte Codes, fehlender Code

Regeln:

- Trockene Stunde: Ist `precip_1h_mm` bekannt und genau 0,0, ergibt sich None, auch bei nassem Code. Ist die Menge unbekannt (None), entscheidet nur der Code.
- Fallback-Pfad (Primärmodell ohne `weather_code`): `precip_type` wird nur gefüllt, wenn es noch None ist (Fill-only), auf Basis des endgültig gewählten Wettercodes der Stunde.
- Tagesaggregation: bestehende Regel bleibt (häufigste Art, bei Gleichstand die schlimmste). Die Rangtabelle erhält `FREEZING_RAIN` als schlimmste Art.
- Katalog: `providers={"openmeteo": True, "geosphere": True}`.

**Entscheidung Schneeregen (MIXED):** Open-Meteo kennt keinen Mischcode. Eine Ableitung bräuchte entweder drei zusätzliche Abrufparameter (`rain`, `showers`, `snowfall`) mit Eingriff in Modellverfügbarkeits-Cache und Fixtures bei fachlich unscharfer Wirkung, oder eine Temperatur-Heuristik, die unbelegt ist. Das wurde bewusst verworfen. MIXED bleibt der Radar-/GeoSphere-Quelle vorbehalten; aus OpenMeteo entsteht nie Schneeregen. Direkte Ersatzprovider im Totalausfall-Pfad (DWD, MeteoFrance) bleiben außerhalb des Scopes.

## Expected Behavior

- **Input:** OpenMeteo-Antwort mit stündlichem `weather_code` und `precipitation`.
- **Output:** `ForecastDataPoint.precip_type` je Stunde gemäß Mapping; Tageswert `precip_type_dominant`; in allen Kanälen Wort bzw. Kürzel statt "–".
- **Side effects:** keine; kein neuer Abrufparameter, kein Cache-Eingriff, keine Alarme (Enum-Metriken werden in der Änderungserkennung übersprungen).

## Test Plan

### Automated Tests (TDD RED)

Kern-Schicht, deterministisch, lokaler HTTP-Server liefert eine OpenMeteo-förmige Antwort an den echten Provider-Pfad (kein `Mock`/`patch`). Je Szenario eigene Stundenreihe:

- [ ] GIVEN Antwort mit Codes 61, 71, 66 und Menge > 0 WHEN `fetch_forecast` THEN Datenpunkte tragen RAIN, SNOW, FREEZING_RAIN
- [ ] GIVEN Code 0 bzw. Code 61 mit 0,0 mm WHEN `fetch_forecast` THEN `precip_type` ist None
- [ ] GIVEN Code 95 mit Menge > 0 WHEN `fetch_forecast` THEN RAIN
- [ ] GIVEN `weather_code` fehlt WHEN `fetch_forecast` THEN None
- [ ] GIVEN Primärmodell ohne Wettercode, Fallback-Modell liefert 71 WHEN `fetch_forecast` THEN SNOW (Fill-only, bestehender Wert wird nicht überschrieben)
- [ ] GIVEN Stundenreihe gleich viel Regen und gefrierender Regen WHEN Tageszusammenfassung THEN `precip_type_dominant` ist FREEZING_RAIN
- [ ] GIVEN Regenstunde WHEN Trip-Briefing und Orte-Briefing gerendert (Mail DE/EN, Telegram, SMS, Premium-SMS) THEN Wort bzw. `PT:R`/`PT:S`/`PT:G` statt "–"
- [ ] GIVEN Regen- und Schneestunde WHEN `fetch_forecast` THEN nie MIXED

## Definition of Done

- Alle Acceptance Criteria AC-1 bis AC-8 durch Kern-Tests belegt, Tests vorher rot, danach grün.
- Auf Staging zeigt ein Trip- und ein Orte-Briefing mit vorhergesagtem Niederschlag in Mail, Telegram und SMS die Niederschlagsart statt „–“.
- `docs/reference/decision_matrix.md` nennt die Quelle (OpenMeteo-Wettercode) und die Grenze (kein Schneeregen).

## Acceptance Criteria

- **AC-1:** Given die Vorhersage meldet für eine Stunde Regen (z. B. Code 61), Schnee (z. B. Code 73) oder gefrierenden Regen (z. B. Code 66) mit Niederschlagsmenge / When das Briefing für diese Stunde erstellt wird / Then zeigt die Stunde die Art Regen, Schnee bzw. gefrierender Regen statt "–".
  - Test: lokaler Wetter-Server liefert je eine Stunde mit Code 61, 73, 66; der Provider-Abruf ergibt RAIN, SNOW, FREEZING_RAIN.

- **AC-2:** Given eine Stunde ist trocken (Wettercode klar/bewölkt/Nebel oder Niederschlagsmenge 0,0 mm trotz nassem Code) / When das Briefing erstellt wird / Then bleibt die Niederschlagsart leer und es steht nie "Regen" bei 0 mm.
  - Test: Antwort mit Code 0 sowie Code 61 bei 0,0 mm ergibt keine Art; Stunde mit unbekannter Menge und Code 61 ergibt Regen.

- **AC-3:** Given eine Gewitterstunde mit Niederschlag (Code 95, 96 oder 99) / When das Briefing erstellt wird / Then wird als Art Regen angezeigt.
  - Test: Antwort mit Code 95/96/99 und Menge > 0 ergibt RAIN.
  - Hinweis (2026-12-15): für Frost (unter -2,0 °C) durch #3877 / ADR-0139 abgelöst; dort ist die Art Schnee, Code und Gewittersymbol bleiben (`fix_3877_niederschlagsart_temperatur.md`, AC-5).

- **AC-4:** Given für eine Stunde liefert die Quelle keinen Wettercode / When das Briefing erstellt wird / Then bleibt die Niederschlagsart leer, ohne Fehler.
  - Test: Antwort ohne `weather_code`-Wert für die Stunde ergibt None und keinen Abbruch.

- **AC-5:** Given das Hauptmodell liefert keinen Wettercode, ein Ersatzmodell aber schon / When das Briefing erstellt wird / Then füllt die Art aus dem Ersatzmodell die Lücke, ohne einen bereits vorhandenen Wert zu überschreiben.
  - Test: Zwei-Modell-Antwort vom lokalen Server, Hauptmodell leer, Ersatzmodell Code 71 ergibt SNOW; vorhandener Wert bleibt erhalten.

- **AC-6:** Given ein Tag mit Niederschlag in der Vorhersage / When Trip-Briefing und Orte-Briefing in allen vier Kanälen erzeugt werden / Then steht der Tageswert der Art in jedem Kanal: Mail als Wort (Deutsch bzw. Englisch je Nutzersprache), Telegram als Wort bzw. Kurzform, SMS und Premium-SMS als Kürzel `PT:R`, `PT:S` oder `PT:G`.
  - Test: gerenderte Ausgabe je Kanal für Trip und Orte enthält die Art; kein "–" bei Regentag.

- **AC-7:** Given ein Tag hat gleich viele Regen- und gefrierender-Regen-Stunden / When der Tageswert gebildet wird / Then gewinnt gefrierender Regen als schlimmere Art, im Einklang mit der bestehenden Regel "häufigste Art, bei Gleichstand die schlimmste".
  - Test: Tageszusammenfassung aus gleich vielen RAIN- und FREEZING_RAIN-Stunden ergibt `FREEZING_RAIN`; bei klarer Mehrheit Regen bleibt Regen.

- **AC-8:** Given eine Stunde mit Regen und Schnee im selben Tag / When die Art aus der Vorhersagequelle abgeleitet wird / Then entsteht daraus nie Schneeregen; Schneeregen bleibt der Radar-Quelle vorbehalten (bewusste Entscheidung, Begründung unter Implementation Details).
  - Test: Antwort mit Regen- und Schneestunden ergibt je Stunde nur RAIN bzw. SNOW, nie MIXED.

## Known Limitations

- Schneeregen wird aus OpenMeteo nicht erkannt (siehe Entscheidung oben); Mischniederschlag erscheint je nach Stunde als Regen oder Schnee.
- Der Tageswert folgt der Häufigkeit: viele Regenstunden und eine Schneestunde ergeben Regen (bestehende, freigegebene Regel).
- Totalausfall-Ersatzprovider (DWD, MeteoFrance) liefern weiterhin keine Art.
- Metrik bleibt `default_enabled=False`; sie wird nur angezeigt, wenn der Nutzer sie wählt.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Die Provider-Wahl bleibt OpenMeteo; es kommt nur ein weiteres, aus bereits abgerufenen Daten abgeleitetes Feld hinzu (Muster Gewitter/Hagel). ADR-0106 Nr. 5 (Anzeigegröße ohne Ampel) und ADR-0095 (Kanal-Parität) werden eingehalten, nicht geändert.

## Changelog

- 2026-11-30: Initial spec created (Issue #3245)
