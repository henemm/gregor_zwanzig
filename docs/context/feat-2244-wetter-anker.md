# Context: feat-2244-wetter-anker (Issue #2244)

## Request Summary

Staging-only Validator-Endpunkt „Wetter-Anker setzen": schreibt für einen Test-Trip bzw. ein Test-Preset (Ortsvergleich) einen Anker mit definierten Werten, damit auf Staging ein **echter Detektor-Lauf** gegen einen bekannten Vorzustand möglich wird. Heute prüft Staging nur die Ausgabe-Hälfte (Alarm-Vorschau rendert fertige Objekte, entscheidet nichts). Beleg #1468: 8 von 12 AC-Teilen SKIPPED.

## Related Files

### Anker-Speicher
- `src/app/loader.py:1393` `get_data_dir(uid)`, `:1423` `get_snapshots_dir(uid)`
- `src/services/weather_snapshot.py` (Trip):
  - `{trip_id}.json` undatiert (`save` :84, `briefing_backed`)
  - `{trip_id}_{YYYY-MM-DD}.json` datierter Briefing-Anker (`save_dated` :122, `load_dated` :152)
  - `{trip_id}_alarm_anchor_{channel}.json` rollierend je Kanal (`save_alarm_anchor` :246, `load_alarm_anchor` :287; ADR-0056)
  - Schema `{trip_id, target_date, snapshot_at, provider, [briefing_backed], segments:[…aggregated, hourly…]}`; Serialisierer `_serialize_segment` :490, `_serialize_summary` :426; Alter = `snapshot_at`
- `src/services/compare_weather_snapshot.py` (Vergleich):
  - `{preset_id}__{location_id}.json` Briefing-Anker (`save` :58, `load` :128)
  - `{preset_id}__{location_id}__alarm_{channel}.json` (`save_alarm_anchor` :62)
  - Schema `{id, name, lat, lon, fetched_at, provider, aggregated, [target_date], [hourly]}`; Alter = `fetched_at`, Grenze 26 h (`alarm_anchor_basis.py:65`)

### Weiterer Zustand, den der Detektor liest (kann Lauf unterdrücken)
- `alert_state/{entity}.json` (`alert_state.py:74-104`; entity `trip.id` bzw. `"{preset}:{loc}"`)
- `briefing_anchor.json`, `throttle_state.json` (Scopes trip/radar/compare_preset/compare_radar), `alert_daily_count.json`, `alert_last_checked.json`
- Gemeinsamer Schreib-Baustein: `write_anchor_and_reset_memory()` `src/services/alert_briefing_anchor.py:295` (Briefing-Zeit → Anker → Gedächtnis-Reset)

### Detektoren
- Trip: `check_all_trips()` `trip_alert.py:1138` → `_get_cached_weather(tagesgleicher_anker_noetig=True)` :1355 (Priorität: datiert heute → rollierend je Kanal → undatiert briefing_backed) → `check_and_send_alerts` :665 (Ruhezeit :719, Briefing-steht-an :734, Cooldown :745) → `DeviationAlertEngine.evaluate` (`deviation_alert_engine.py:297`)
- Vergleich: `check_all_compare_presets()` `compare_alert.py:218` → `resolve_compare_anchor()` :68 → `_bewerte_ort` :764
- Radar: kein Abweichungs-Anker; nur `load_dated` zur Unterdrückung (`_briefing_precip_for_onset` :1898). Live-Nowcast. Staging-Pfad existiert: `POST /api/debug/trigger-radar-alert`.
- Amtliche Warnungen: Live-Quellen gegen `alert_state` `official_alert:*`; Anker nur für Geometrie.
- ⇒ **Anker nötig nur für Abweichungsalarm** (Trip + Vergleich).

### Endpunkte / Schutz
- Core-Middleware `enforce_core_auth` `api/main.py:149-238` (Shared Secret + localhost); `user_id` als Query, Go überschreibt mit Session-User (`internal/handler/proxy.go:142-182`).
- Muster staging-only, doppelt geschützt:
  - `POST /api/auth/staging-seed` (#2423): Go registriert nur bei `GZ_ENV=staging` (`internal/router/router.go:194-198`, Handler `internal/handler/staging_seed.go:44`), nur eigenes Konto; Core `api/routers/internal.py:300-307` prüft `GZ_ENV` zur Laufzeit → 404. Spec `docs/specs/modules/staging_seed_endpoint.md`. Tests `internal/router/staging_seed_route_test.go`.
  - `POST /api/debug/trigger-radar-alert` (router.go:420, `requireAdmin`; `api/routers/debug.py:46-81`).
- Scheduler-Trigger: `POST /api/scheduler/alert-checks` / `compare-alert-checks` (`api/routers/scheduler.py:101/128`) – je Nutzer, kein Trip-Filter; Go nur Admin; Tools rufen Core direkt (`.claude/tools/staging_mail_pruefen.py:228-240`).
- Go-Cron überspringt Prüfkonten (`internal/scheduler/scheduler.go:671-686`) ⇒ Lauf muss explizit ausgelöst werden.

## Existing Patterns
- Test-Fixtures, die Anker bauen: `tests/helpers/alert_log_fixtures.py` (`segment` :96, `weather` :109, `gust_alert_trip` :122), `tests/tdd/_compare_channel_anchor_fixtures.py` (`punkt`, `briefing_anker`, `kanal_merker`, `FesteQuelle`), `tests/tdd/test_alert_anchor_day_boundary.py`.
- Seed-Skript `scripts/staging_pruefkonto_mockupdaten.py` (Prüfkonto: Trip `gz2967-gr221-mallorca` mit Etappen in der Vergangenheit, Preset „Münsterland").
- Prüfstrecke `tests/helpers/alarm_pruefstrecke.py` (Spec `alarm_pruefstrecke.md`).

## Dependencies / Dependents
- Abhängig: WeatherSnapshotService, CompareWeatherSnapshotService, AlertStateService, ThrottleStore, Go-Router/Proxy, Staging-Env-Flag.
- Nutzer: staging-validator / `/e2e-verify` für alle Alarm-Tickets; Seed-Tooling.

## Existing Specs / ADRs
- Specs: weather_snapshot.md, trip_alert.md, fix_1987_kanal_anker.md, fix_1987_s2_compare_kanal_anker.md, staging_seed_endpoint.md, issue_221_validator_observability_endpoints.md, alarm_testeinspeisung.md, alarm_pruefstrecke.md, issue_1329_staging_scheduler_gate.md, feat_2967_pruefkonto_mockupdaten.md
- ADRs: 0009, 0021, 0056 (rollierender Anker), 0086, 0006, 0094, 0072/0113 (Prüfkonto-Flag)

## Risks
- **Produktions-Leck:** Endpunkt darf in Prod nicht existieren (Go-Registrierung nur staging + Core-Laufzeitprüfung, wie staging-seed).
- **Mandantentrennung:** Anker nur für eigenes Konto (user_id aus Auth-Kontext); Test mit zwei Nutzern Pflicht.
- **Detektor-Vorbedingungen** machen einen Lauf leicht wirkungslos: Trip abgelaufen (Seed-Trip in Vergangenheit), `target_date` ≠ Ortstag, Segmente nicht in der Zukunft, Ruhezeit, Briefing-steht-an, Cooldown, Tageslimit, `alert_state`-Gedächtnis. Endpunkt muss das sichtbar machen oder optional zurücksetzen (Gedächtnis/Cooldown), sonst „kein Alarm" ohne Aussage.
- **Schema-Drift:** Endpunkt muss die vorhandenen Serialisierer nutzen, nicht eigenes JSON schreiben.
- Ein echter Lauf vergleicht gegen *frische Live-Daten*: die Anker-Werte müssen so gewählt werden, dass die Abweichung deterministisch über/unter der Schwelle liegt (z. B. Anker = frische Werte ± Delta, statt absolute Werte).

## Analysis

### Type
Feature (Verifikations-Infrastruktur, nur Staging).

### Entscheidung: Variante C, beide Ebenen
Bewertete Varianten (Plan-Agent):

| Variante | Determinismus | Staging-Nutzen | Risiko | Umfang |
|---|---|---|---|---|
| A absolute Werte aus Body | niedrig (Live-Openmeteo) | gering | niedrig | ~230 LoC |
| B relativ: frisch ± Delta | hoch (Cache-Treffer) | gut | mittel | ~330 LoC |
| **C B + Reset Throttle/alert_state/Tageszähler** | hoch | sehr gut, wiederholbar | mittel | ~420 LoC |
| D C + synchroner Einzel-Detektor-Lauf | hoch | maximal | hoch, neuer Detektor-Pfad ohne Prod-Pendant | 550+ |

D verworfen: Lauf wird über die vorhandenen Scheduler-Endpunkte ausgelöst (`/api/scheduler/alert-checks`, `compare-alert-checks`), also über denselben Pfad wie Prod.

### Technical Approach
- **Relativer Anker:** Der Core-Endpunkt holt die frischen Werte über **exakt denselben Abruf wie der Detektor** (Trip: `_fetch_fresh_weather` trip_alert.py:2998, `priority="alert_check"`; Vergleich: `CompareLocationWeatherSource.fetch`), wendet Deltas je `SegmentWeatherSummary`-Feld an und schreibt über die vorhandenen Serialisierer. Der geteilte Wetter-Cache (10 min TTL, prozessweit) sorgt dafür, dass der folgende Detektor-Lauf dieselben frischen Werte sieht. **Geprüft:** Staging-Core läuft mit einem einzigen Uvicorn-Worker (`gregor-python-staging`, kein `--workers`) ⇒ ein Cache.
- Deltas mit Marge (Empfehlung im Validator-Ablauf: ≥ 2× Schwelle); Delta 0 ⇒ „unter Schwelle, kein Alarm" belegbar.
- **Trip:** schreibt den **datierten** Anker (`save_dated`, Ortstag des Trips) — höchste Priorität in `_get_cached_weather`; entfernt die rollierenden Kanal-Anker dieses Trips, damit kein widersprüchlicher älterer Anker gewinnt.
- **Vergleich:** schreibt Briefing-Anker `{preset}__{loc}.json` mit `fetched_at=now`, `target_date` = Ortstag, und entfernt die Kanal-Merker dieses Ortes (sonst nimmt `aelteste_basis` evtl. einen älteren).
- **Reset (Default an):** `ThrottleStore.clear` (Scope trip bzw. compare_preset), `AlertStateService.reset(entity)`, Tageszähler des Nutzers. Abschaltbar.
- **Diagnose statt Schweigen:** Antwort enthält `warnings` für Ruhezeit jetzt aktiv, Briefing steht an, Trip pausiert / Preset stumm — nicht per Datei entschärfbar.
- **Abbruch statt Anpassen:** Trip abgelaufen bzw. keine Etappe heute ⇒ 409 `trip_not_active_today`; Nutzerdaten werden nie verschoben.
- **Prüfkonto braucht einen Trip mit Etappe heute:** Seed-Trip `gz2967-gr221-mallorca` liegt in der Vergangenheit. Das Seed-Skript `scripts/staging_pruefkonto_mockupdaten.py` legt zusätzlich einen Alarm-Prüf-Trip mit Etappen relativ zum Lauf-Datum an (heute/morgen; erneuter Seed-Lauf frischt auf). Vergleich: Preset „Münsterland" genügt (kein Datumsbezug).
- **Zwei Ebenen wie staging-seed (#2423):** Go-Route `POST /api/auth/staging-weather-anchor` nur bei `GZ_ENV=staging` registriert, Nutzer aus Session; Core-Route `POST /api/_internal/staging/weather-anchor` prüft `GZ_ENV` zur Laufzeit (404). Fremde/unbekannte Trip- oder Preset-ID ⇒ 404.

### Affected Files (Change Type)
| Datei | Art |
|---|---|
| `src/services/staging_weather_anchor.py` | CREATE (Kernlogik: Abruf, Delta, Schreiben, Reset, Diagnose) |
| `api/routers/internal.py` | MODIFY (Core-Route, GZ_ENV-Laufzeitprüfung) |
| `internal/handler/staging_weather_anchor.go` | CREATE (Go-Handler nach `staging_seed.go`) |
| `internal/router/router.go` (:192-198) | MODIFY (Registrierung im Staging-Block) |
| `internal/router/staging_weather_anchor_route_test.go` | CREATE |
| `tests/tdd/test_staging_weather_anchor.py` | CREATE (inkl. Zwei-Nutzer, echter Detektor-Lauf mit fester Quelle) |
| `docs/reference/api_contract.md` (:242, Zählung :314) | MODIFY (Drift-Test) |
| `scripts/staging_pruefkonto_mockupdaten.py` (+ Test) | MODIFY (Alarm-Prüf-Trip heute/morgen) |
| `.claude/agents/staging-validator.md` bzw. Runbook `docs/runbooks/staging_pruefkonto_seed.md` | MODIFY (Ablauf: Anker setzen → Lauf auslösen → Postfach/Alert-Log prüfen) |
| `docs/specs/modules/feat_2244_staging_wetter_anker.md` | CREATE |

### Scope / Risk
~10 Dateien, ~450 LoC. Risiko mittel: neue schreibende Route; Schutz durch doppelte Staging-Sperre + Mandantentrennung. Keine Änderung an Detektor, Engine oder Serialisierern.

### Open Questions
Keine Produktfrage offen. Ruhezeit/Briefing-Gate werden diagnostiziert, nicht umgangen (bewusst: Prod-Pfad bleibt unverändert).
