# Kontext: fix-3891-cache-unveraenderlich (#3891)

## Auftrag
Gleiche Wetterdaten ergeben denselben Gewittervermerk, egal wie oft verschickt wird.

## Betroffen
- `src/services/segment_weather.py`: `SegmentWeatherService._aggregate_for_segment` reicht die Cache-Zeitreihe als dasselbe Objekt weiter. Alle Wege (frischer Abruf, Cache-Treffer, Mitwartende des Single-Flight) laufen hier durch.
- `src/services/weather_cache.py`: `put`/`get` speichern und liefern dieselbe Referenz; einziger Nutzer ist `SegmentWeatherService`.
- `src/services/trip_report_scheduler.py`: `_apply_ensemble_spreads` ändert Punkte in-place (Stufe, Träger, Wahrscheinlichkeit, Streuung, Verlässlichkeit).

## Prüfung aller Stellen, die Wetterobjekte verändern (AST-Suche über `src/` und `api/`)
| Stelle | Wann | Cache-Punkt betroffen? |
|---|---|---|
| `trip_report_scheduler._apply_ensemble_spreads` | nach dem Cache (Versand, Ausblick) | **ja, einzige Stelle** |
| `openmeteo`, `geosphere`, `merge`, `thunder_enrichment` (inkl. Radar-Anhebung), `cloud_cover`, `precip_consistency` | im Provider, vor `put` | nein |
| `fallback_notice.select_fallback_meta` | Anzeige | nein, arbeitet auf Kopie |
| Orte-Bericht, Orte-Alarm, Trip-Alarm, Etappenwetter, Nacht | nach dem Cache | lesen nur, **erben** aber die vom Trip-Versand veränderten Werte, wenn Punkt, Höhe, Modell und Schalter übereinstimmen |
| Radar-Cache (`_merge_convective`) | vor `put` | nein |
| Ensemble-Cache | unveränderliche Tupel | nein |

## Verwandte Specs / ADRs
`fix_1329_forecast_cache_budget.md` (Cache hält Rohwerte), `feat_1983_gewitter_modelllauf_mehrheit.md`, ADR-0018. „Fehlende Signale als fehlend erkennbar“ ist seit #3879 (ADR-0140) gelöst; die Markierung steht in `meta` und überlebt den Cache.

## Risiken
Gemeinsame Listen (`thunder_level_signals`) und `meta` müssen mitkopiert werden; der Cache-Schlüssel und die Anzahl der Abrufe dürfen sich nicht ändern. #3874 (parallel) arbeitet an den Zusatzabrufen im Provider.

## Analysis

**Typ:** Bugfix. **Ursache (belegt, Issue-Kommentar 16.12.2026):** `_apply_ensemble_spreads` stuft `thunder_level` relativ zum vorhandenen Wert ab, die Punkte gehören aber dem Cache. Zweiter Versand: LOW statt gleichbleibend, dritter: NONE.

Nebenwirkung desselben Fehlers: Zwei Segmente eines Trips, die dieselbe Cache-Reihe bekommen, werden schon in EINEM Versand doppelt abgeschwächt. Auch das behebt die Kopie je Abruf.

### Varianten
| Variante | Deckt Cache-Treffer | Deckt Mitwartende | Deckt Doppel-Segment | Aufwand |
|---|---|---|---|---|
| **A: tiefe Kopie am Anfang von `_aggregate_for_segment`** | ja | ja | ja | ca. 5 Zeilen, 1 Datei |
| B: Kopie in `WeatherCacheService.get/put` | ja | nein | nur über Cache | bricht Identitätstests |
| C: Rohstufe am Punkt merken | nur Gewitterstufe | nur Gewitterstufe | ja | neues Feld, übrige Werte sickern weiter durch |

**Empfehlung: A.** Kosten gemessen: rund 1,9 ms je 72 Stundenpunkte. Keine ADR kippt; ADR-0018 und die Cache-Spec (#1329: „Cache hält Rohwerte“) werden damit erst eingehalten.

### Umfang
- `src/services/segment_weather.py` MODIFY (ca. +8 Zeilen)
- Neue Testdatei unter `tests/tdd/`
- Schlüssel, Frist und Abrufzahl des Caches bleiben unverändert.

**Risiko:** niedrig. Offene Fragen: keine.

### Auftrag der Leitung (gilt bis zum Schluss, an jede Nachfolgerin)
- Testfälle: Versand 1/2/3 gleiche Stufe (auch Anhebung, Wahrscheinlichkeit, Verlässlichkeit), Mitwartender, zwei Segmente mit derselben Cache-Reihe in einem Versand, Orte-Abruf nach Trip-Versand sieht Rohwerte, `meta.thunder_unavailable` bleibt erhalten, Abrufzahl unverändert.
- Nur im Worktree arbeiten, Server-Checkout nicht anfassen. #3874 läuft inzwischen in wJR (vorher wJP): bei gemeinsamen Dateien abstimmen. Keinen Volllauf starten, während ein anderer läuft (#3884).
- Durchziehen bis Auslieferung und Issue-Schluss, danach Ergebnis an die Leitung wAQ (Agent `gzleitung`) melden und den eigenen Bereich zeitversetzt schließen.
