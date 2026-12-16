# Context: Gewitterdaten fehlen still, wenn Open-Meteo ganz ausfällt (#3892)

## Request Summary
Fällt Open-Meteo komplett aus und liefert `de_direct` oder `fr_direct` die Grundvorhersage, fehlen Gewitterdaten ohne Hinweis, ohne Ersatzquelle und ohne Journalzeile. Danach gilt: Gewittersignale werden auch dann abgefragt; fehlen sie, erscheint der Hinweis aus #3879.

## Related Files
| Datei | Rolle |
|---|---|
| `src/providers/openmeteo.py:1233-1245` | einzige Produktivstelle, die `bereits_befragt` setzt (Totalausfall-Weiche) |
| `src/providers/openmeteo.py:1356-1390` | `_abschliessen`/`_enrich_thunder` reichen den Parameter durch |
| `src/providers/thunder_enrichment.py` (`_fetch_lightning_density`, `_primaerquelle_bereits_gefuellt`, `_fetch_primaerquelle`) | überspringt die Hauptquelle bei Namensgleichheit; Füll-Wächter verhindert Doppelabruf |
| `src/providers/dwd.py:934` | `fetch_forecast` fragt keine Gewittersignale ab |
| `src/providers/meteofrance.py:924` | `fetch_forecast` fragt Blitzdichte/Hagel selbst ab, schluckt `ThunderSourceUnavailableError` |
| `src/output/renderers/fallback_notice.py` | Hinweistexte; unverändert |
| `tests/helpers/gewitterquellen.py`, `tests/tdd/test_issue_1141_cross_provider_fallback.py` | Testnähte (drei Gewitterdienste lokal, Open-Meteo 503) |

## Nachstellung (2026-12-16, echte Anbieter gegen lokale HTTP-Server, Open-Meteo 503)
Grunddaten kommen in jedem Fall vollständig. „Kandidat“ = `bereits_befragt` nicht mehr gesetzt.

| Fall | Heute: Signale / Journal / Gewitterhinweis | Kandidat |
|---|---|---|
| Berlin, DWD liefert | keine (0 Abrufe) / leer / keiner | 22 Stunden, `ok` |
| Berlin, `de` tot, `eu` liefert | keine (0 Abrufe) / leer / keiner | Werte aus `eu`, `fallback`, Ersatzquellen-Hinweis |
| Berlin, beide tot | keine / leer / keiner | `unavailable`, Hinweis „Gewitterdaten fehlen“ |
| Korsika, `fr` liefert | 24 Stunden, 48 Abrufe / leer / keiner | gleich, 48 Abrufe (kein Doppelabruf) |
| Korsika, `fr` tot, `eu` liefert | keine (52 Abrufe) / leer / keiner | Werte aus `eu`, `fallback`, Ersatzquellen-Hinweis |
| Korsika, beide tot | keine / leer / keiner | `unavailable`, Hinweis „Gewitterdaten fehlen“ |

**Befund trifft zu, in Deutschland schärfer als im Issue:** Die Signale fehlen dort bei jedem Open-Meteo-Ausfall, auch wenn die Gewitterquelle gesund ist.

## Existing Patterns
- EIN Anschluss `enrich_thunder` für alle Rückgabewege (#1457 S2a); Ausfall → `thunder_vertretung_for` → `_melde_ausfall`.
- `at_direct` und Straßburg (Grund `de_direct`, Gewitter `fr_direct`) werden schon heute abgefragt: Gegenprobe.

## Dependencies
- Upstream: `region_routing.direct_provider_for`, `thunder_routing.thunder_providers_for`.
- Downstream: Trip-Briefing, Ortsvergleich, Alarme lesen dieselbe Reihe; Journal `enrichment_calls.jsonl`.

## Existing Specs / ADR
`feat_1457_s2a*` (gemeinsamer Anschluss), `fix_3879_dwd_totalausfall.md` (nennt den Fall als Known Limitation), ADR-0047, ADR-0140, ADR-0018.

## Risks & Considerations
- Bei totem `fr_direct` ein zweiter Versuch (hier 24 zusätzliche Abrufe), im Hängefall zusätzliche Wartezeit bis zum Anreicherungsbudget.
- Liefert `fr_direct` selbst, entsteht weiterhin keine Journalzeile (heute auch so).
- Alternative: `fr_direct` reichert nicht mehr selbst an. Sauberer, ändert aber Verhalten und Tests aus #1457/#1507.
- Parameter `bereits_befragt` in `enrich_thunder` hätte keinen Produktiv-Aufrufer mehr, mehrere Tests nutzen ihn.
- Kein Volllauf, solange #3891 oder der Beweislauf #3884 läuft.

## Analysis

### Type
Bug (Root Cause belegt, sechs Fälle nachgestellt, Gegenprüfung durch `analysis-challenger`)

### Root Cause
`openmeteo.py:1244` übergibt `bereits_befragt=direct_name` mit der Annahme, der Direktanbieter habe seine Reihe selbst angereichert. Das stimmt für `de_direct` nie und für `fr_direct` nur, wenn der eigene Abruf gelang. `_fetch_lightning_density` überspringt daraufhin Abruf, Vertretung, Journal und Ausfallmarkierung.

### Varianten
| Variante | Änderung | Folge |
|---|---|---|
| **A (empfohlen)** `bereits_befragt` an der Ausfallstelle nicht setzen | 1 Datei, unter 10 Zeilen | alle sechs Fälle richtig, kein Doppelabruf bei Lieferung; totes `fr_direct` wird zweimal versucht |
| B `fr_direct` reichert nicht mehr selbst an | 2 Dateien und Tests aus #1457/#1507 | kein Zweitversuch, aber Rohwert `hail_potential_mf` entfällt; kippt #1457 S2a AC-5 und #1507 S5c AC-2 |
| C `fr_direct` meldet den eigenen Ausfall, dann direkt `eu_direct` | 3 Dateien, neues Meta-Feld | kein Zweitversuch, dafür zweiter Vertretungsweg neben dem gemeinsamen Anschluss |

### Affected Files
| File | Change | Beschreibung |
|---|---|---|
| `src/providers/openmeteo.py` | MODIFY | Ausfallstelle ohne `bereits_befragt`; ungenutztes Durchreichen in `_abschliessen`/`_enrich_thunder` entfernen |
| `tests/unit/test_gewitter_bei_openmeteo_ausfall.py` | CREATE | sechs Fälle, Gegenproben, Hängefall |
| `docs/specs/modules/fix_3879_dwd_totalausfall.md` | MODIFY | Known Limitation als behoben markieren |

`enrich_thunder(bereits_befragt=…)` bleibt: Vertrag des Anschlusses mit mehreren Tests; kein Drive-by-Umbau.

### Scope
±25 Zeilen App-Code. Risiko niedrig: wirkt nur bei komplettem Open-Meteo-Ausfall.

### Geprüfte Einwände
- **Nur Hagel von `fr_direct`, Blitzdichte tot:** `hail_potential_mf` gehört nicht zu `_bekannte_felder()`, der Füll-Wächter lässt den Abruf also zu. Kein stiller Rest.
- **Hängendes `fr_direct`:** bis 45 s zusätzlich für den Zweitversuch, dazu bis 25 s Vertretung. Begrenzt, nur beim Doppelausfall. Wird Known Limitation und Test.
- **Deutschland:** neuer Abruf mit bis 150 s Budget, dasselbe wie im Regelbetrieb.
- **Hinweise:** `fallback_model`/`fallback_reason` des Totalausfalls bleiben, `fallback_metrics` und `thunder_unavailable` kommen hinzu.
- **Andere Regionen:** `at_direct`, Straßburg unverändert (Gegenprobe).
- **Bestandstests mit Totalausfall** (`test_dwd_direct_fallback.py`, `test_issue_1141_cross_provider_fallback.py`) fragen künftig die Gewitterquelle an: vor dem Ausliefern gezielt laufen lassen, auf fehlende lokale Server achten.

### Open Questions
Keine Produktfrage offen.
