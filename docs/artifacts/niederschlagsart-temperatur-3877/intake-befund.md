# Intake-Befund #3877 (Messung 15.12.2026, Open-Meteo live, 14 Tage zurück + 7 Tage voraus)

**Ergebnis: echter Fehler, nicht nur künstliche Testorte.** 18 echte Gipfel und 15 Talorte mit ihrer Ortshöhe abgefragt, gezählt sind Modellstunden mit Menge > 0. Skripte: `messung_gipfel.py`, `messung_taeler.py` (gleicher Ordner).

## Regen-Code bei Frost (Beispiele, Modell ECMWF, wenn nicht anders genannt)
| Ort | Regenstunden | kälteste (Temperatur, Code, Menge, `rain`, `snowfall`) |
|---|---|---|
| Everest 8848 m | 12 | -51,7 °C, 51, 0,07 mm, 0,07, 0,0 |
| Denali 6190 m | 15 | -57,6 °C, 51, 0,03 mm, 0,03, 0,0 |
| Matterhorn 4478 m | 6 | -23,4 °C, 51, 0,03 mm, 0,03, 0,0 |
| Großglockner 3798 m | 9 | -21,9 °C, 51, 0,03 mm, 0,03, 0,0 |
| Zugspitze 2962 m | 6 | -11,2 °C, 51, 0,07 mm, 0,07, 0,0 |
| Kebnekaise 2097 m | 33 | -25,0 °C, 51, 0,03 mm, 0,03, 0,0 |
| Monte Cinto 2706 m (GR20) | 93 (90 unter -2 °C); AROME 16; ICON 6 | ECMWF -8,5 °C, 51, 0,2 mm; AROME -5,4 °C, 51, 0,1 mm |
| Kilimanjaro 5895 m | 417 | -11,1 °C, 51, 0,03 mm |
| Mont Blanc 4808 m (ICON) | 1 | -19,4 °C, Code 96 (Gewitter), 4,0 mm, `rain` 0,0, `snowfall` 2,8 cm |

## Gegenrichtung: Schnee-Code bei Wärme (Talorte unter der Gitterhöhe)
Geiranger (ICON) 27 Stunden ab 5 °C, wärmste 7,5 °C Code 85; Flåm (ICON) bis 6,1 °C; Heiligenblut (ICON) bis 5,5 °C; Lauterbrunnen (ECMWF) bis 5,3 °C; Münster (ECMWF) bis 5,8 °C (bei Münster erklärt die Höhe nichts, Ursache ungeklärt).

## Ursache
- Belegt: `_parse_precip_type` (`src/providers/openmeteo.py:779`) liest nur Code und Menge, nie die Temperatur. 95/96/99 gelten immer als Regen.
- Belegt: Die Quelle liefert selbst widersprüchliche Stunden (Regen-Code, `snowfall` 0,0, tiefer Frost).
- Vermutung, nicht belegt: bei Spurenmengen (0,03 bis 0,07 mm) wird der Schneeanteil auf 0,0 gerundet und der Rest als Regen gezählt; beim Monte Cinto und in Tälern passt die Temperatur zur Ortshöhe, der Code aber zur Gitterhöhe. Prüfbar durch Abruf mit `elevation=nan` (ohne Höhenumrechnung).
- Rohwerte von „Frostheim Nord“ nicht nachgemessen: Koordinaten und Höhe des Testorts nicht gefunden.

## Schwelle
Jennings et al. 2018 (https://www.nature.com/articles/s41467-018-03629-7): Regen und Schnee gleich wahrscheinlich im Mittel bei 1,0 °C, 95 % der Stationen zwischen -0,4 und 2,4 °C. Regen-Codes zwischen -2 und 0 °C waren in der Talmessung selten (11 Stunden).

## Für Analyse und Spec
- Vorschlag: im Provider Regen- und Gewitter-Codes unter einer Frostschwelle (Vorschlag -2 °C) als Schnee führen, Schnee-Codes deutlich im Plus (Vorschlag ab 5 °C) als Regen. Gefrierender Regen (56/57/66/67) bleibt. Fehlende Temperatur: wie bisher nur der Code.
- Beide Aufrufstellen: `_parse_response` und der Ersatzmodell-Weg `_derive_thunder_fields`.
- Zu klären: Das Wettersymbol in den Stundentabellen kommt aus demselben Code (`get_weather_emoji`, `src/services/weather_metrics.py:62`) und zeigt dann ebenso Regen bei Frost. Alternative: den Code selbst in der Quelle berichtigen, dann stimmen Wort und Symbol; vorher `api/routers/mcp_wetter.py` prüfen (Rohwerte) und `_WMO_SEVERITY`.
- „Regen 0.1 mm“ ist der Name der Mengen-Metrik (Gesamtniederschlag), nicht die Art; im Issue nicht als Soll genannt.
- Spec `docs/specs/modules/fix_3245_niederschlagsart.md` verwarf eine Temperatur-Heuristik nur für Schneeregen; ihr AC-3 (Gewitter ergibt immer Regen) würde geändert.
