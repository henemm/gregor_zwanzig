---
entity_id: feat_2244_staging_wetter_anker
type: feature
created: 2026-11-29
updated: 2026-11-29
status: draft
workflow: feat-2244-wetter-anker
version: "1.0"
tags: [staging, test-infrastruktur, alarm, abweichungsalarm, validator]
---

# Staging-Wetter-Anker setzen (Validator-Endpunkt für echte Alarm-Detektor-Läufe) (#2244)

## Approval

- [ ] Approved

## Purpose

Auf Staging lässt sich heute nur die Ausgabe-Hälfte der Alarme prüfen (die Alarm-Vorschau rendert fertige Objekte, entscheidet aber nichts); der eigentliche Abweichungs-Detektor lief dort nie gegen einen bekannten Vorzustand (Beleg #1468: 8 von 12 AC-Teilen SKIPPED). Diese Spec führt einen **nur auf Staging** und **nur für das eigene Konto** wirkenden Endpunkt ein, der für einen Trip bzw. einen Ort eines Ortsvergleichs einen Anker schreibt, der um definierte Deltas von den frischen Wetterwerten abweicht. Danach löst der Validator den echten Scheduler-Lauf aus und kann Alarm bzw. Nicht-Alarm deterministisch belegen.

## Entscheidungen (Tech-Lead, verbindlich)

| # | Frage | Entscheidung |
|---|---|---|
| E1 | Variante | C aus der Analyse: relativer Anker (frisch minus Delta) plus optionaler Zustands-Reset. Verworfen: A (absolute Werte, nicht deterministisch), D (eigener Einzel-Detektor-Lauf, kein Prod-Pendant). |
| E2 | Lauf-Auslösung | Über die vorhandenen Scheduler-Endpunkte (`/api/scheduler/alert-checks`, `/api/scheduler/compare-alert-checks`), also derselbe Pfad wie Produktion. Kein neuer Detektor-Pfad. |
| E3 | Frische Werte | Exakt derselbe Abruf wie im Detektor (geteilter 10-Minuten-Cache; Staging-Core = ein Uvicorn-Worker, geprüft). Anker = frisch − Delta, sodass der Detektor „frisch" um Delta höher sieht. |
| E4 | Schreiben | Nur über die vorhandenen Serialisierer/Dienste (`WeatherSnapshotService.save_dated`, `CompareWeatherSnapshotService.save`), kein eigenes JSON-Format. |
| E5 | Sperre | Doppelsperre wie `staging-seed` (#2423): Go-Route nur bei `GZ_ENV=staging` registriert; Core-Route prüft `GZ_ENV` zur Laufzeit (exakter Vergleich `== "staging"`). |
| E6 | Nutzer | `user_id` ausschließlich aus dem Auth-Kontext (Go: Session; Core: von Go gesetzt), Nutzerfelder im Body werden ignoriert, nie `"default"`. |
| E7 | Gates | Ruhezeit, Briefing-steht-an, pausierter Trip, stummes Preset werden **diagnostiziert (`warnings`), nicht umgangen**. Der Produktionspfad bleibt unverändert. |
| E8 | Datenschutz des Nutzers | Nutzerdaten (Trip-Etappen, Presets) werden nie verändert oder verschoben. Trip ohne Etappe heute ⇒ Abbruch 409. |

## Source

- **File:** `src/services/staging_weather_anchor.py` (neu), `api/routers/internal.py`, `internal/handler/staging_weather_anchor.go` (neu), `internal/router/router.go`, `scripts/staging_pruefkonto_mockupdaten.py`
- **Identifier:** `set_weather_anchor(user_id, surface, entity_id, location_id, deltas, reset)`; Go-Route `POST /api/auth/staging-weather-anchor`; Core-Route `POST /api/_internal/staging/weather-anchor`

> **Schicht-Hinweis:** Go-API (`internal/`) für Anmeldepflicht, Nutzer aus Session und Staging-Registrierung; Python-Core (`api/`, `src/services/`) für Abruf, Delta, Schreiben, Reset und Diagnose, weil Anker-Serialisierer, Cache und Zustands-Dienste dort leben. Keine Frontend-Änderung. Route liegt bewusst unter `/api/auth/` (anmeldepflichtig), nicht unter `/api/debug/`.
>
> **Trip/Ortsvergleich-Teilung:** Ein Endpunkt, ein Service mit `surface="trip"|"compare"`; kein Pendant-Doppel. Es entsteht keine UI-Komponente.
>
> **Mandantentrennung:** Zwei-Nutzer-Test Pflicht (AC-5). **Kanäle:** Der Endpunkt erzeugt keinen Alarm-Inhalt selbst; der folgende echte Lauf stellt über die konfigurierten Kanäle des Nutzers zu (Nachweis im Staging-E2E per Mail im Stalwart-Test-Postfach; Telegram/SMS/Premium-SMS laufen über dieselbe Kanal-Auflösung des Laufs).

## Scope

**Im Umfang:** Staging-Endpunkt „Wetter-Anker setzen" auf zwei Ebenen (Go-Route mit Session-Nutzer, Core-Route mit Laufzeitsperre) für den Abweichungsalarm in Trip und Ortsvergleich; relativer Anker (frisch − Delta); Reset von Cooldown, Alarm-Gedächtnis und Tageszähler; Diagnose-`warnings`; Alarm-Prüf-Trip im Seed-Skript; Validator-Ablauf in Runbook und staging-validator-Anleitung; Inventarzeile in `api_contract.md`.

**Nicht im Umfang:** Radar-Alarm und amtliche Warnungen; jede Änderung an Detektor, Engine, Serialisierern oder Scheduler; Umgehen von Ruhezeit oder „Briefing steht an"; jeder Pfad in Produktion.

## Estimated Scope

- **LoC:** ca. 450 produktiv (Tests und Doku zählen nicht)
- **Files:** 6 produktiv (Service, Core-Route, Go-Handler, Router, Seed-Skript, Docs) + 3 Testdateien
- **Effort:** medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `docs/specs/modules/staging_seed_endpoint.md`, `internal/handler/staging_seed.go`, `internal/router/router.go:192-198` | pattern | Vorbild für Doppelsperre, Auth-Kontext, Proxy zum Core |
| `api/routers/internal.py:300-307` | pattern | Laufzeitprüfung `GZ_ENV` → 404 |
| `src/services/weather_snapshot.py` (`save_dated`, `load_dated`, `save_alarm_anchor`, `_serialize_summary`) | module | Trip-Anker schreiben, rollierende Kanal-Anker entfernen |
| `src/services/compare_weather_snapshot.py` (`save`, `save_alarm_anchor`, `load`) | module | Vergleichs-Anker schreiben, Kanal-Merker entfernen |
| `src/services/alert_briefing_anchor.py` (`write_anchor_and_reset_memory`) | module | Referenz für Reihenfolge Anker → Gedächtnis-Reset |
| `src/services/trip_alert.py` (`_fetch_fresh_weather`, `_get_cached_weather`, `check_and_send_alerts`) | module | derselbe frische Abruf; Lesepfad der Schema-Treue |
| `src/services/compare_alert.py` (`CompareLocationWeatherSource.fetch`, `resolve_compare_anchor`) | module | derselbe Abruf; Lesepfad der Schema-Treue |
| `src/services/weather_change_detection.py:35-60` | module | Quelle der erlaubten Delta-Felder (numerische Felder der Feld-Map) |
| `src/services/alert_state.py` (`AlertStateService.reset`), `ThrottleStore.clear`, Tageszähler `alert_daily_count.json` | module | Reset des Unterdrückungs-Zustands |
| `api/routers/scheduler.py` (`/alert-checks`, `/compare-alert-checks`) | module | Auslösung des echten Laufs |
| `tests/tdd/_compare_channel_anchor_fixtures.py`, `tests/helpers/alert_log_fixtures.py`, `GZ_TEST_FIXTURE_DIR`-FixtureProvider | test-fixture | deterministische frische Quelle ohne Mock-Theater |
| `scripts/staging_pruefkonto_mockupdaten.py` | module | Alarm-Prüf-Trip mit Etappen heute/morgen |

## Implementation Details

Routen und Body (siehe Datei-Referenzen für Details, hier nur das Vertragsgerüst):

```
POST /api/auth/staging-weather-anchor        (Go; nur registriert wenn GZ_ENV=="staging"; hinter Auth)
  Body: {
    "surface":     "trip" | "compare",
    "entity_id":   "<trip_id | preset_id>",
    "location_id": "<Ort im Preset>",          # nur bei compare, Pflicht dort
    "deltas":      { "<SegmentWeatherSummary-Feld>": <Zahl>, ... },
    "reset":       true                         # optional, Default true
  }
  user_id = middleware.UserIDFromContext(ctx); Body-Nutzerfelder ignoriert
  -> Proxy an Core POST /api/_internal/staging/weather-anchor?user_id=<Session-User>

POST /api/_internal/staging/weather-anchor   (Python; GZ_ENV zur Laufzeit exakt "staging", sonst 404)

  Antwort 200: { "surface", "entity_id", "target_date",
                 "fresh":   { Feld: frischer Referenzwert },
                 "anchor":  { Feld: geschriebener Ankerwert },
                 "reset":   { "throttle", "alert_state", "daily_count": bool },
                 "warnings": [ "quiet_hours_active" | "briefing_due" | "trip_paused" | "preset_muted" ] }
```

Erlaubte Delta-Felder: die **numerischen** Summary-Felder aus der Change-Detection-Feld-Map (`weather_change_detection.py:35-60`, z. B. `gust_max_kmh`, `precip_sum_mm`, `temp_min_c`, `temp_max_c`, `thunder_level_max`, `freezing_level_m`, `snow_new_sum_cm`, `cape_max_jkg`, `visibility_min_m`). Die Zeitpunkt-Felder (`thunder_onset_utc`, `precip_heavy_onset_utc`) sind **nicht** erlaubt (eigene Beginn-Weiche, kein Zahlendelta).

Ablauf Trip (`surface="trip"`):

1. Trip des Nutzers laden; unbekannt/fremd ⇒ 404. Keine Etappe am Trip-lokalen heutigen Tag bzw. Trip abgelaufen ⇒ 409 `trip_not_active_today`, nichts geschrieben.
2. Frische Werte über `_fetch_fresh_weather(priority="alert_check")` wie der Detektor holen.
3. Anker je Feld = frisch − Delta; über die vorhandenen Serialisierer als **datierten Anker** (`save_dated`, Trip-lokaler Tag = `target_date`) schreiben.
4. Rollierende Kanal-Anker (`{trip_id}_alarm_anchor_{channel}.json`) dieses Trips entfernen, damit der datierte Anker in `_get_cached_weather` gewinnt.
5. Bei `reset`: Throttle-Scope `trip` für den Trip, `alert_state` der Entität, Tageszähler des Nutzers zurücksetzen.
6. Diagnose zusammenstellen (Ruhezeit, Briefing steht an, Trip pausiert).

Ablauf Vergleich (`surface="compare"`): Preset und Ort prüfen (404 bei unbekannt/fremd, 400 ohne `location_id`), frische Werte über `CompareLocationWeatherSource.fetch`, Briefing-Anker `{preset}__{loc}.json` mit `fetched_at=now` und `target_date` (Ortstag) schreiben, Kanal-Merker dieses Ortes entfernen, bei `reset` Throttle-Scope `compare_preset`, `alert_state` (`"{preset}:{loc}"`) und Tageszähler zurücksetzen, Diagnose (Ruhezeit, Preset stumm).

Validierung vor jedem Schreiben: unbekannte Metrik, nicht-numerisches/nicht-endliches Delta, unbekanntes `surface`, fehlende `location_id` bei compare ⇒ 400 mit Fehlerkennung (`unknown_metric`, `invalid_delta`, `invalid_surface`, `location_id_required`); es wird nichts geschrieben.

**Validator-Ablauf (Doku):** (1) Seed-Skript ausführen, damit der Alarm-Prüf-Trip Etappen heute/morgen hat; (2) Anker mit Delta ≥ 2× Schwelle setzen; (3) `warnings` und `target_date` aus der Antwort lesen; (4) Lauf über `/api/scheduler/alert-checks` bzw. `/compare-alert-checks` für das Prüfkonto auslösen (Go-Cron überspringt Prüfkonten); (5) Alarm-Mail im Stalwart-Test-Postfach und den Alert-Log prüfen; (6) Gegenprobe mit Delta 0 ⇒ kein Alarm. Dokumentiert in `docs/runbooks/staging_pruefkonto_seed.md` (Ablauf und Beispiel-Aufrufe) und `.claude/agents/staging-validator.md` (Verweis: Alarm-ACs nicht mehr SKIPPED, sondern über diesen Ablauf prüfen).

Seed-Skript: legt im Prüfkonto zusätzlich einen Alarm-Prüf-Trip mit Etappen **heute und morgen** an (relativ zum Laufdatum; erneuter Lauf frischt die Daten auf, idempotent; bestehende Seed-Daten wie `gz2967-gr221-mallorca` und Preset „Münsterland" bleiben unverändert).

## Expected Behavior

- **Input:** angemeldeter Aufruf mit JSON-Body (siehe oben).
- **Output:** 200 mit Referenz- und Ankerwerten, `target_date`, `warnings`; 400 (Validierung), 401 (ohne Login), 404 (Prod, fremde/unbekannte ID), 409 (`trip_not_active_today`), 502 (Core nicht erreichbar).
- **Side effects:** nur Anker-Dateien, Kanal-Anker/Merker und (bei `reset`) Throttle-/alert_state-/Tageszähler-Einträge des Ziels beim eigenen Konto. Kein anderes Konto, keine Nutzerdaten (Trips, Presets) werden verändert.

## Acceptance Criteria

- **AC-1:** Given der Server läuft in Produktionslage (`GZ_ENV` nicht `staging`) / When ein eingeloggter Nutzer `POST /api/auth/staging-weather-anchor` bzw. jemand den Core-Pfad `POST /api/_internal/staging/weather-anchor` (auch mit gültigem Core-Auth-Header) aufruft / Then antwortet Go mit 404 (Route nicht registriert), der Core mit 404 (Laufzeitprüfung mit exaktem Vergleich `== "staging"`, auch bei `GZ_ENV="Staging"`/`"staging "`), und es wird keine Datei geschrieben; die Gegenprobe mit `GZ_ENV=staging` liefert denselben Aufruf mit 200.
  - Test: Go-Test gegen den echten Router in beiden Umgebungslagen; Python-Test gegen die echte FastAPI-App in beiden Lagen inkl. Schreibweisen-Varianten; danach Anker-Verzeichnis unverändert.

- **AC-2:** Given ein Prüfkonto-Trip mit Etappe heute und ein gesetztes Delta von mindestens der doppelten Schwelle (z. B. `gust_max_kmh` +40) / When der Anker gesetzt und danach der echte Lauf über `/api/scheduler/alert-checks` ausgelöst wird / Then wird ein Abweichungsalarm für diesen Trip zugestellt und im Alarm-Protokoll festgehalten, mit dem gesetzten Delta als erkannter Änderung.
  - Test: Python-Test mit echten Diensten und deterministischer frischer Quelle (FixtureProvider), echter Detektor-Lauf, Zustellung über die Test-Kanal-Senke und Alarm-Log lesen; Staging-E2E: Alarm-Mail im Stalwart-Test-Postfach.

- **AC-3:** Given derselbe Trip und ein Delta von 0 für alle gesetzten Felder / When der Anker gesetzt und der echte Lauf ausgelöst wird / Then löst der Lauf keinen Alarm aus und protokolliert `no_significant_changes`, und es wird keine Alarm-Nachricht zugestellt.
  - Test: Python-Test mit echtem Lauf; Zustell-Senke bleibt leer, Alarm-Log enthält den Grund `no_significant_changes`.

- **AC-4:** Given ein Preset mit mehreren Orten, davon ein Anker mit Delta über der Schwelle nur für Ort X gesetzt / When `/api/scheduler/compare-alert-checks` ausgelöst wird / Then entsteht ein Alarm genau für Ort X, und die übrigen Orte des Presets lösen keinen Alarm aus.
  - Test: Python-Test mit Preset aus drei Orten, echter Compare-Lauf; ausgewertet wird die Zustellung je Ort.

- **AC-5:** Given zwei Nutzer A und B, B mit eigenem Trip, Preset, Snapshots, `alert_state`, Throttle-Eintrag und Tageszähler / When A eine Trip- oder Preset-ID von B bzw. eine unbekannte ID sendet / Then antwortet die API mit 404 und keine Datei bei B ändert sich; und When A einen gültigen Aufruf für den eigenen Trip macht (auch mit `user_id`/`username` von B im Body) / Then bleiben bei B Snapshots, `alert_state`, Throttle und Tageszähler byte-identisch, und es entsteht kein Verzeichnis `default`.
  - Test: Python- und Go-Test mit zwei Nutzern, Datei-Hashes von B vor und nach den Aufrufen; `user_id` stammt nur aus dem Auth-Kontext.

- **AC-6:** Given ein Trip ohne Etappe am heutigen Tag oder ein bereits abgelaufener Trip / When der Anker gesetzt werden soll / Then antwortet die API mit 409 und der Fehlerkennung `trip_not_active_today`, es wird keine Datei geschrieben, und Etappen/Daten des Trips bleiben unverändert.
  - Test: Python-Test mit Trip in der Vergangenheit und Trip, dessen Etappen nur morgen liegen; Anker-Verzeichnis und Trip-Datei unverändert.

- **AC-7:** Given ein Ziel, bei dem bereits ein Alarm samt Cooldown, Dedup-Gedächtnis und Tageszähler wirkt / When mit Default `reset=true` direkt nach einem ersten Anker-und-Lauf-Durchgang erneut Anker gesetzt und der Lauf ausgelöst wird / Then löst der zweite Lauf erneut einen Alarm aus (kein Cooldown, kein Dedup, Tageszähler zurückgesetzt); und When `reset=false` gesetzt ist / Then bleiben Throttle, `alert_state` und Tageszähler unverändert bestehen und der zweite Lauf wird unterdrückt.
  - Test: Python-Test mit zwei aufeinanderfolgenden echten Läufen in beiden Reset-Varianten; Zustellungen und Zustandsdateien werden ausgewertet.

- **AC-8:** Given ein gültiger Aufruf bei aktiver Ruhezeit, anstehendem Briefing, pausiertem Trip bzw. stummem Preset / When die Antwort gelesen wird / Then enthält sie in `warnings` die jeweils zutreffende Kennung (`quiet_hours_active`, `briefing_due`, `trip_paused`, `preset_muted`) und immer `target_date`, die frischen Referenzwerte (`fresh`) und die geschriebenen Ankerwerte (`anchor`) je Delta-Feld, wobei `anchor` = `fresh` − Delta gilt.
  - Test: Python-Test mit gesteuerter Uhr/Konfiguration je Warnung; Gegenprobe ohne Gate ⇒ `warnings` leer.

- **AC-9:** Given ein vom Endpunkt geschriebener Anker und vorher vorhandene rollierende Kanal-Anker bzw. Kanal-Merker des Ziels / When die Produktions-Lesepfade `_get_cached_weather(tagesgleicher_anker_noetig=True)` (Trip) bzw. `resolve_compare_anchor` (Vergleich) den Anker laden / Then liefern sie den gesetzten Anker als gültigen Anker (nicht einen älteren Kanal-Anker), und die Kanal-Anker des Ziels sind entfernt.
  - Test: Python-Test ruft die echten Lesepfade nach dem Setzen auf und vergleicht die gelesenen Werte mit der Antwort; Gegenprobe mit zuvor angelegten Kanal-Ankern.

- **AC-10:** Given das Prüfkonto auf Staging / When das Seed-Skript läuft (auch ein zweites Mal an einem späteren Tag) / Then existiert ein Alarm-Prüf-Trip mit Etappen heute und morgen relativ zum Laufdatum, der erneute Lauf frischt die Daten auf ohne Duplikate, und die bisherigen Seed-Daten (Trip `gz2967-gr221-mallorca`, Preset „Münsterland") bleiben unverändert erhalten.
  - Test: Python-Test des Seed-Skripts mit fixiertem Datum, zweimal und an zwei Tagen ausgeführt; Trip-Etappen und Idempotenz werden gelesen.

- **AC-11:** Given ein gültig angemeldeter Nutzer in Staging-Lage / When er eine unbekannte Metrik in `deltas`, ein nicht-numerisches Delta, ein unbekanntes `surface` oder bei `surface=compare` keine `location_id` sendet / Then antwortet die API mit 400 und einer klaren Fehlerkennung (`unknown_metric`, `invalid_delta`, `invalid_surface`, `location_id_required`), und es wird nichts geschrieben (weder Anker noch Zustand).
  - Test: Go- und Python-Test mit Tabelle der Fehlfälle; Verzeichnisinhalt vor und nach dem Aufruf identisch; gültige Grenzfälle (Delta 0, negatives Delta) liefern 200.

- **AC-12:** Given ein Aufruf ohne gültige Anmeldung oder ein nicht erreichbarer Python-Core in Staging-Lage / When der Endpunkt aufgerufen wird / Then antwortet die Go-API mit 401 bzw. 502 `core_unavailable`, ohne stilles 200 und ohne geschriebene Datei.
  - Test: Go-Test gegen den echten Router ohne Session-Cookie und mit auf einen toten Port zeigendem Core.

## Known Limitations

- Nur Abweichungsalarm (Trip und Ortsvergleich) wird abgedeckt.
- **Nicht-Ziele:** Radar-Alarm (hat eigenen Staging-Auslöser `POST /api/debug/trigger-radar-alert`, kein Abweichungs-Anker) und amtliche Warnungen (Live-Quellen gegen `alert_state`, Anker nur für Geometrie) sind ausdrücklich außerhalb des Umfangs. Keine Änderung an Detektor, Engine, Serialisierern oder Scheduler.
- Ruhezeit und Briefing-Gate werden nur gemeldet, nicht umgangen; der Validator wählt Zeitpunkt bzw. Konfiguration des Prüfkontos entsprechend.
- Determinismus beruht auf dem geteilten 10-Minuten-Cache und einem einzigen Staging-Core-Worker; ein Cache-Ablauf zwischen Anker und Lauf kann eine kleine Streuung der frischen Werte bringen, weshalb ein Delta von mindestens 2× Schwelle empfohlen wird.
- Der Alarm-Prüf-Trip im Seed liegt nur am Laufdatum; ein Lauf an einem späteren Tag ohne erneutes Seed endet mit 409.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Reine Test-Infrastruktur nach etabliertem Muster (`staging-seed`, #2423, Doppelsperre über `GZ_ENV=staging`); keine Änderung an Kanälen, Datenmodell, Auth-Paradigma oder Alarm-Logik. Der Lauf nutzt den Produktionspfad unverändert.

## Test Plan

### Automated Tests (TDD RED)

- [ ] `tests/tdd/test_staging_weather_anchor.py`: echte Dienste, deterministische frische Quelle über `GZ_TEST_FIXTURE_DIR`/FixtureProvider und `_compare_channel_anchor_fixtures.py` (kein Mock-Theater); deckt AC-1 (Core-Seite), AC-2 bis AC-9, AC-11 (Core-Seite) ab, inkl. Zwei-Nutzer-Test.
- [ ] `internal/router/staging_weather_anchor_route_test.go` (Modell `staging_seed_route_test.go`): AC-1 (Go-Seite), AC-5 (Auth-Kontext), AC-11, AC-12.
- [ ] Seed-Skript-Test (Erweiterung der Tests zu `staging_pruefkonto_mockupdaten.py`): AC-10.
- [ ] `docs/reference/api_contract.md`: Inventarzeile für `/api/auth/staging-weather-anchor` und angepasste Staging-Routenzählung (Drift-Test `tests/test_api_contract_drift.py` bleibt grün).
- [ ] Staging-E2E (`/e2e-verify`): Anker auf Prüfkonto setzen, Lauf auslösen, Alarm-Mail im Stalwart-Test-Postfach prüfen; Gegenprobe Delta 0.

## Definition of Done

- AC-1 bis AC-12 durch automatisierte Tests belegt (Python-TDD, Go-Route-Test, Seed-Skript-Test), alle grün; Drift-Test für `api_contract.md` grün.
- Adversary-Verdict VERIFIED inklusive Mutations-Gegenprobe; Zwei-Nutzer-Test vorhanden.
- Staging-E2E: auf dem Prüfkonto Anker gesetzt, echter Lauf ausgelöst, Alarm-Mail im Stalwart-Testpostfach zugestellt; Gegenprobe mit Delta 0 ohne Alarm.
- Produktion: Route antwortet 404 (Selftest bzw. Gegenprobe nach Deploy).
- Runbook und staging-validator-Anleitung beschreiben den Ablauf.

## Changelog

- 2026-11-29: Initial spec created (Issue #2244)
