# Context: ensemble-kontingent-3834

Issue #3834 — Open-Meteo-Ensemble: Tageskontingent erschöpft (429).
Analyse-Kommentar im Issue vom 12.12.2026. Überwachungsteil: henemm/henemm-infra#648 (nicht hier).

## Messung (Ist, aus `diagnostics/openmeteo_calls.jsonl`)

| Tag | Prod Ensemble | Staging Ensemble (davon 429) | Staging alle Open-Meteo |
|---|---|---|---|
| 30.11. | 6 | 277 (14) | 646 |
| 03.12. | 6 | 339 (57) | 771 |
| 04.12. | 6 | 386 (38) | 834 |
| 05.12. | 6 | 116 (8) | 289 |
| 06.12. | 6 | 112 (7) | 212 |

- Prod ruft das Ensemble nur ~6× am Tag (Ortsvergleich). **Der Verbrauch kommt aus Staging** (Quelle `ensemble` = Trip-Briefing-Anreicherung `_enrich_ensemble_for_trip`, dazu `vergleich`), plus Testläufe in Worktrees (nicht protokolliert) und die Überwachungsprobe (infra#648).
- Bei ~35 Gewichtungseinheiten je Ensemble-Aufruf reichen ~300 Staging-Aufrufe, um das IP-Kontingent (10.000/Tag) zu leeren. Ein leeres Kontingent trifft dann auch Prod (gleiche IP).
- Staging-Journal endet am 06.12. (seither kein Staging-Verkehr).

## Betroffene Stellen

- `src/providers/openmeteo.py:802` `_fetch_ensemble_spread` — **einziger** Netzweg zum Ensemble (Aufrufer: `trip_report_scheduler._enrich_ensemble_for_trip` :2942 und `fetch_forecast(enrich_ensemble=True)` :1269, letzterer über `comparison_engine` :96). Kein Cache, 429 → `{}` + Log, nächster Lauf fragt erneut.
- `src/app/egress_guard.py:35` — Ensemble-Host `TEST_ACCESS` mit falschem Kommentar „kontingentfrei“. **#3348 hat den Host bewusst für Staging freigegeben** (Großwetterlage in Staging-Mails, Spec `fix_3348_ensemble_egress.md`, Test `tests/tdd/test_egress_ensemble_host_freigabe.py`). Staging pauschal zu sperren würde #3348 still zurückdrehen.
- `tests/conftest.py:1312` `_install_mail_riegel` (#3656) — Vorbild für einen Test-only-Riegel über dem Wächter (Kern-Testlauf darf Host X nicht erreichen, Staging schon).
- `src/providers/enrichment_health.py` — Journal degradierbarer Pfade mit Ausgang `self_throttled`; Go-Aggregator `internal/scheduler/enrichment_health.go` gruppiert generisch nach `path` und gibt das über `/api/scheduler/status` → `enrichment_health` aus. Ein neuer Pfad `ensemble` erscheint ohne Go-Änderung; **ein Tageszähler fehlt** im Aggregat.
- `src/services/forecast_budget.py` — Tagesbudget-Muster mit Dateisperre (`services.file_lock`), `sekunden_bis_utc_mitternacht`.
- Python-Core läuft je Instanz als **ein** uvicorn-Prozess (kein `--workers`) → Speicher-Cache reicht; Pause/Zähler gehören in eine Datei (überdauern Neustart).

## Ähnliche Lösungen

- `PATH_THUNDER_BUDGET` (#2554), Radar `OUTCOME_SELF_THROTTLED` (`radar_service.py:753`): Selbstdrosselung im Journal.
- `WeatherCacheService` (In-Memory, TTL) als Cache-Vorbild.

## Risiken

- Spread/Gewitteranteil fehlen bei Pause still (best-effort wie heute) — gewollt.
- Ensemble-Gewitteranteil (#1983) beeinflusst Gewitterstufe; Cache darf keine falschen Zeitfenster liefern (Schlüssel muss Start-/Enddatum enthalten).
- Tests, die das Ensemble über eigenen Netzersatz prüfen (`test_egress_ensemble_host_freigabe.py`, `test_thunder_modelllauf_mehrheit.py`), dürfen vom Test-Riegel und vom Cache nicht verfälscht werden (Cache-Isolation je Test).

## Analysis

**Art:** Bugfix · **Workflow:** ensemble-kontingent-3834 · Stand 12.12.2026 (Bug-Intake + strategische Bewertung).

### Root Cause (belegt)

1. **Mehrfachabruf ohne Cache:** `_enrich_ensemble_for_trip` läuft je Trip-Lauf mehrfach für oft denselben Punkt+Tag: Briefing (`trip_report_scheduler.py:1897`), Trend `_build_stage_trend` (:3154, bis 3 Etappen), Gewitter-Fallback (:3628), Wetterlage-Fallback (:3682), parallel über `_abrufe_fuer_etappen` (:3717). `_fetch_ensemble_spread` (`openmeteo.py:802-848`) hat weder Cache noch Single-Flight. Staging-Journal zeigt Bündel von 6–7 Aufrufen in derselben Sekunde, 20–38 je Minute.
2. **Kein Rückzug bei 429:** `HTTPStatusError` → `warning` + `{}`; jeder folgende Lauf fragt bis 00:00 UTC erneut (03./04.12.: 95× 429 auf dem Ensemble-Host).
3. **Testläufe gehen live:** Egress-Wächter lässt `ensemble-api.open-meteo.com` als `TEST_ACCESS` durch (`egress_guard.py:35`, Kommentar „kontingentfrei" falsch); Kern-Tests mit unverdrahtetem Provider treffen den echten Host, Journal ist im Test isoliert → ungezählt.
4. Gemeinsame IP Prod/Staging/Tests/Überwachungsprobe (Überwachung: henemm-infra#648, nicht hier).

### Varianten

| Variante | Staging Aufrufe/Tag danach | Prod | Tests live | App-Dateien | App-LoC | Risiko |
|---|---|---|---|---|---|---|
| Ist | 112–386 (7–57× 429) | ~6 | ungezählt | – | – | Kontingent leer, trifft Prod |
| **A: Cache+Single-Flight am Provider, Pause bei 429, Test-Riegel, Kommentar, Journal** | ~60–110, nach 429 max. 1 je Instanz | ~4–6 | 0 | 4 | ~170–210 | niedrig–mittel |
| B: nur Pause+Journal | unverändert bis 429 | ~6 | ungezählt | 2–3 | ~50 | wirkt zu spät |
| C: ein Modell | gleiche Aufrufe, ~⅓ Gewicht | ~6 | ungezählt | 1–2 | ~10 | kippt #1983 (Gewitter-Member-Anteil) |
| D: bezahlter Schlüssel | unverändert | ~6 | ungezählt | 2–3 + Secret | ~30 | kippt „kostenfreie Quellen", Symptom statt Ursache |

**Empfehlung: A** (Regelweg, keine Kosten). D bleibt Rückfallebene, falls Staging nach A weiter >50 % des Kontingents braucht.

### Designentscheidungen

- **Cache auf Modul-Ebene im Provider-Pfad** (einziger Netzweg; deckt Trip und Ortsvergleich ab), neue Datei `src/providers/ensemble_cache.py`, `_fetch_ensemble_spread` wird dünner Wrapper.
- **Schlüssel:** (Host, lat/lon auf 3 Dezimalen, `int(round(elevation))`|None, start_date, end_date als `%Y-%m-%d`). Exakte Datumsgleichheit, keine Covers-Regel (Request ist tagesgenau) → keine falschen Zeitfenster (#1983).
- **TTL** 3 h für Erfolg (Ensemble-Läufe ~6-stündlich), Negativ-Cache 10 min für leer/Fehler, max. 256 Einträge. `EnsembleHourStats` ist `NamedTuple` (unveränderlich) → flache Dict-Kopie reicht.
- **Single-Flight** je Schlüssel (Lock-Dict, Double-Check), nötig wegen paralleler Etappen-Abrufe.
- **Pause bei 429:** Body mit „Daily" → bis 00:00 UTC (`forecast_budget.sekunden_bis_utc_mitternacht`); anderes 429 → 15 min. Zustand im Speicher + JSON unter `<Datenwurzel>/diagnostics/` (übersteht Neustart), fail-open, atomares Schreiben (ein uvicorn-Prozess je Instanz, keine Dateisperre nötig). Während Pause `{}` wie heute (best-effort, still).
- **Journal:** neue Konstante `PATH_ENSEMBLE="ensemble"`, `log_enrichment_call(..., OUTCOME_SELF_THROTTLED, detail="429_daily"|"429_short")` nur beim Eintritt in die Pause (entprellt). Erscheint ohne Go-Änderung in `/api/scheduler/status → enrichment_health`. Kein eigener Tageszähler: echte Netzaufrufe zählt bereits `openmeteo_calls.jsonl`.
- **Test-Riegel** in `tests/conftest.py` nach Muster `_install_mail_riegel`: Host `ensemble-api.open-meteo.com` im Kern-Testlauf gesperrt; localhost/Replay-Server/`ENSEMBLE_BASE_HOST`-Patches unberührt; `live`/`staging`-Marker ausgenommen. Egress-Wächter unverändert → Staging-Freigabe aus #3348 bleibt.
- **Testisolation:** autouse-Reset von Cache, Locks, Pause; Datenwurzel ist in Tests bereits je Funktion umgeleitet (`_isolate_data_root`).
- Kommentar `egress_guard.py:35` korrigieren (Tageskontingent je IP, #3834).

### Scope

4 App-Dateien (`ensemble_cache.py` neu, `openmeteo.py`, `enrichment_health.py`, `egress_guard.py`), ~170–210 LoC, dazu `tests/conftest.py` + neue Tests. Passt in eine Änderung. Falls in der Spec zu groß: Schritt 1 Cache+Riegel, Schritt 2 Pause+Journal.

### Nachweis

Staging-`diagnostics/openmeteo_calls.jsonl`: Ensemble-Host je UTC-Tag nach Status zählen, gegen Ausgangstabelle (Staging 112–386, Prod 6). Trip-Lauf mit mehreren Etappen: vorher 4–6 Aufrufe, nachher 1–2 (in der Spec als deterministischer Test mit lokalem Ersatzserver). `self_throttled` ≤1 je Instanz und Tag. Staging hat seit 06.12. keinen Verkehr → Nachher-Messung braucht einen Staging-Lauf mit Trips.

### Offen für die Spec

- Wortlaut des 429-Bodys („Daily API request limit exceeded" laut Issue) für die Tageslimit-Erkennung.
- Gewichtung ~35 Einheiten/Aufruf unbestätigt → Zahlen sind Größenordnungen.
