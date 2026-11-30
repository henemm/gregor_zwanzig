# Kontext: fix-3245-niederschlagsart (Issue #3245)

## Request Summary

Die Metrik **Niederschlagsart** (`precip_type`, SMS-Kürzel `PT`) ist im Editor wählbar, zeigt in
Trip- und Orte-Briefings aber in jedem Kanal „–“ (Mail, Telegram, SMS `PT:`, Premium-SMS), auch bei
Regen. Ziel: Sobald Niederschlag vorhergesagt ist, zeigt jedes Briefing in allen vier Kanälen die
Art (Regen, Schnee, Schneeregen, gefrierender Regen).

## Ursache (belegt)

- `src/providers/openmeteo.py:1022` setzt `precip_type=None` fest für jeden Datenpunkt.
  OpenMeteo ist die Vorhersagequelle für Briefings und Orte.
- Gefüllt wird `precip_type` nur in `src/providers/geosphere.py:888` (`_precip_type_from_code`,
  NOWCAST-Feld `pt`), und das läuft nur im Radar-Pfad.
- Der Katalog sagt es offen: `src/app/metric_catalog.py:576`
  `providers={"openmeteo": False, "geosphere": True}`. Diese Flagge wird nirgends ausgewertet
  (kein Nutzer außerhalb `src/providers/`, im Frontend auch nicht).

## Related Files

| Datei | Rolle |
|---|---|
| `src/providers/openmeteo.py` (~985–1030) | Datenpunkt-Bau; hat schon `wmo_code=weather_code` je Stunde, `THUNDER_CODES` (Z. 286), `_parse_hail_flag` (Z. 755) als Vorbild für eine Code-Ableitung |
| `src/app/models.py:51` | `PrecipType` (RAIN, SNOW, MIXED, FREEZING_RAIN) |
| `src/services/weather_metrics.py:1134` | `_compute_precip_type`: häufigste Art, Gleichstand → schlimmste; Tageswert `precip_type_dominant` |
| `src/output/renderers/sms_trip.py:180–220, 407` | SMS-Code R/M/S/G, dominante Art |
| `src/output/renderers/orte_sms.py:162` | Orte-SMS, gleiche Funktion |
| `src/output/metric_format.py:478` | `precip_type_label` DE/EN (seit #3139) |
| `src/output/renderers/email/helpers.py:804`, `compare_html.py:274` | Mail-Darstellung |
| `src/output/tokens/builder.py:576` | Token `PT:` |
| `src/app/metric_catalog.py:569` | Katalogeintrag, `providers`-Flagge |

## Existing Patterns

- Ableitung aus dem WMO-Wettercode je Stunde existiert schon für Gewitter (`_parse_thunder_level`)
  und Hagel (`_parse_hail_flag`). Eine `_parse_precip_type(weather_code)` passt genau in dieses Muster.
- WMO-Codes (Open-Meteo-Doku): 51/53/55 Niesel, 61/63/65 Regen, 80/81/82 Schauer → RAIN;
  56/57 gefrierender Niesel, 66/67 gefrierender Regen → FREEZING_RAIN; 71/73/75 Schnee,
  77 Schneegriesel, 85/86 Schneeschauer → SNOW; 95/96/99 Gewitter (Regen, ggf. Hagel) → RAIN.
  Open-Meteo kennt keinen eigenen Mischcode; MIXED wäre nur über die Felder `rain`/`showers`
  und `snowfall` derselben Stunde ableitbar (beide > 0).

## Dependencies / Dependents

- Alle Konsumenten lesen `dp.precip_type` je Stunde bzw. `precip_type_dominant`; sie sind seit
  #3139 auf Worte/Kürzel eingestellt. Wird der Provider befüllt, wirkt das ohne weitere Änderung in
  allen vier Kanälen, für Trip und Orte (eine Datenquelle).
- Alarme: `weather_change_detection.py:642` überspringt Enum-Metriken, kein Alarm-Nebeneffekt.
  ADR-0106: Niederschlagsart ist reine Anzeigegröße ohne Ampel.
- Wettercode-Cache / Modellverfügbarkeit (`PROBE_PARAMS`) bleibt unberührt, wenn nur `weather_code`
  genutzt wird. Für MIXED kämen `rain`, `showers`, `snowfall` als neue Abrufparameter dazu
  (Modellverfügbarkeit, Cache-Schlüssel prüfen).

## Existing Specs / ADRs

- `docs/specs/modules/fix_3139_niederschlagsart_lesbar.md` (Darstellung als Wort).
- ADR-0106 Nr. 5 (Anzeigegröße ohne Ampel), ADR-0095 (Kanal-Parität).
- `docs/reference/decision_matrix.md` erwähnt die Niederschlagsart nicht; Provider-Wahl bleibt
  OpenMeteo, nur ein weiteres abgeleitetes Feld → kein neues ADR nötig, Matrix-Zeile ergänzen.

## Risks

- Trockene Stunden müssen `None` bleiben (Code 0–3, 45, 48), sonst steht „Regen“ bei 0 mm.
- Mehrmodell-Zusammenführung (`_punkt_params`, Fallback-Modelle): `weather_code` kommt je Modell;
  die Ableitung muss auf dem endgültig gewählten Wert je Stunde laufen.
- Tageswert-Häufigkeit: bei vielen Regenstunden und einer Schneestunde gewinnt Regen; das ist die
  bestehende, freigegebene Regel und bleibt.
- Offene Produktfrage aus dem Issue („bis dahin ausblenden?“) entfällt, wenn die Ableitung gebaut wird.

## Analysis

**Type:** Bugfix (Datenlücke im Provider).

### Affected Files (Change Type)

| Datei | Change | Grund |
|---|---|---|
| `src/providers/openmeteo.py` | MODIFY | neue `_parse_precip_type(weather_code, precip_mm)` neben `_parse_hail_flag` (Z. 755), Code-Mengen neben `THUNDER_CODES` (Z. 286); Aufruf in `_parse_response` (Z. 1022) **und** im Fallback-Pfad `_derive_thunder_fields` (Z. 499–512, aufgerufen aus `_merge_fallback` Z. 520) |
| `src/app/metric_catalog.py:576` | MODIFY | `providers` openmeteo → True (Flagge wird nirgends ausgewertet; Wahrheit herstellen) |
| `src/services/weather_metrics.py:~1400` | MODIFY (klein) | Rangtabelle der Tagesaggregation kennt `FREEZING_RAIN` nicht (fällt per `.get(v,0)` hinter RAIN); wird durch die Befüllung erstmals sichtbar |
| `tests/tdd/test_fix_3245_niederschlagsart.py` | CREATE | Kern-Test mit lokalem HTTP-Server nach Muster `tests/tdd/test_hail_flag_wmo_signal.py`, keine Mocks |
| `docs/reference/decision_matrix.md` | MODIFY | Zeile Niederschlagsart: Quelle OpenMeteo-Wettercode, kein Schneeregen |

### Scope / Risk

Ca. 25–40 LoC Produktiv, 1 neue Testdatei. Risiko niedrig: Ableitung aus bereits abgerufenem
`weather_code`, kein neuer Abrufparameter, kein Cache-/Verfügbarkeits-Eingriff. Einzige Falle:
Fallback-Pfad (Primärmodell ohne `weather_code`) bliebe ohne Änderung an `_derive_thunder_fields` leer.
Metrik ist `default_enabled=False`, Konsumenten (SMS R/M/S/G, Token `PT:`, Mail-Wort, Snapshot,
Change-Detection-Skip) sind seit #3139 auf Werte eingestellt.

### Technical Approach (Entscheidung Tech Lead)

- Mapping WMO: 51/53/55/61/63/65/80/81/82/95/96/99 → RAIN; 56/57/66/67 → FREEZING_RAIN;
  71/73/75/77/85/86 → SNOW; 0–3/45/48, unbekannt, None → None.
- Trockene Stunde: `precip_1h_mm == 0.0` (bekannt und null) → None, auch bei nassem Code.
  `precip_1h_mm is None` → nur nach Code.
- Fallback-Pfad: nur füllen, wenn `precip_type is None` (Fill-only).
- **MIXED (Schneeregen) wird aus OpenMeteo nicht abgeleitet** (Variante a). Open-Meteo kennt keinen
  Mischcode; Variante b (`rain`/`showers`/`snowfall` zusätzlich abrufen) kostet 3 neue Abrufparameter,
  Verfügbarkeits-Cache-Invalidierung und Fixture-Umbau bei fachlich unscharfer Wirkung; Variante c
  (Temperatur-Heuristik) ist unbelegt. MIXED bleibt der Radar-/GeoSphere-Quelle vorbehalten.
- Go-Provider `internal/provider/openmeteo/provider.go` (nur MCP-Wetterwerkzeug, Orts-Suche) bleibt
  bewusst ausgenommen; Briefings laufen ausschließlich über den Python-Provider.
- Direkte Ersatzprovider im Totalausfall-Pfad (DWD, MeteoFrance …) bleiben außerhalb des Scopes.

### Dependencies

Alle Briefing-Pfade (Trip, Orte, Ausblick, Mehrtages) holen über `provider.fetch_forecast`
(`segment_weather.py:260`, `trip_forecast.py:156`, `forecast.py:85`) → eine Stelle wirkt überall.

### Open Questions

Keine für den PO. Die Issue-Frage „bis dahin als ‚ohne Daten‘ kennzeichnen?“ entfällt, weil die
Ableitung gebaut wird.
