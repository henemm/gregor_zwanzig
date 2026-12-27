---
entity_id: warn_gesundheit_je_land_3835
type: fast
created: 2026-12-27
status: draft
supersedes: []
---

# Mini-Spec: Warn-Wächter führt MeteoAlarm-Gesundheit je Land (#3835)

## Problem

`canonicalWarnServiceName` (`internal/scheduler/warn_service_health.go`) schneidet alles hinter dem ersten `:` ab. Die Journal-Dienste `meteoalarm_feed:AT`, `:IT`, `:FR` … landen dadurch in einem einzigen Eintrag `meteoalarm_feed`. Ein Erfolg irgendeines Landes setzt „letzter Erfolg“ zurück, der Dauerausfall eines einzelnen Landes bleibt unbemerkt. Deutschland ist seit #3842 über `dwd_cap` getrennt (DE-Fall erledigt, bleibt unverändert); die übrigen Länder sind offen.

## Änderung

Nur `canonicalWarnServiceName`: Für Dienste mit Präfix `meteoalarm_feed:` bleibt das Land im Schlüssel (`meteoalarm_feed:AT`). Alle anderen Dienste (`meteoalarm:AT:p1` → `meteoalarm`, `dwd_cap:DE` → `dwd_cap`, `dpc …`) bleiben wie bisher. Ein Journal-Eintrag ohne Land (`meteoalarm_feed`) bleibt unter `meteoalarm_feed`.

Die Auswertung in henemm-infra (`check-gregor20.sh`) läuft generisch über alle Schlüssel und nennt den Schlüssel im Meldetext („meteoalarm_feed:AT: kein Erfolg seit 5h …“); dort ist keine Änderung nötig. Einmaliger Übergang: Zustandsdateien der Entprellung laufen unter neuem Namen neu an.

- **Files:** 1 App-Datei (`internal/scheduler/warn_service_health.go`), ca. 6 Zeilen; Tests in `internal/scheduler/warn_service_health_test.go`
- **Nebenwirkungen:** JSON-Schlüssel von `warn_service_health` ändern sich (`meteoalarm_feed` → `meteoalarm_feed:<Land>`); keine neuen Berechtigungen, keine Speicherformate.
- **Alternative (verworfen):** nur Meldetext ändern – verdeckt Länderausfälle weiter.

## Acceptance Criteria

- **AC-1:** Given das Journal enthält für `meteoalarm_feed:AT` seit 6 Stunden nur Fehlschläge und für `meteoalarm_feed:IT` vor 5 Minuten einen Erfolg, When `WarnServiceHealth()` gelesen wird, Then hat `meteoalarm_feed:AT` kein `last_success_at` (nil) bei frischem `last_attempt_at`, und `meteoalarm_feed:IT` hat einen frischen `last_success_at`.
- **AC-2:** Given dieselben Journalzeilen, When die Auswertung von `check-gregor20.sh` über die Antwort läuft, Then meldet sie ausschließlich `meteoalarm_feed:AT` als „kein Erfolg“ und `meteoalarm_feed:IT` nicht.
- **AC-3:** Given Journalzeilen für `meteoalarm:AT:p1`, `dwd_cap:DE` und `dpc:IT`, When `WarnServiceHealth()` gelesen wird, Then lauten die Schlüssel weiter `meteoalarm`, `dwd_cap` und `dpc`.
- **AC-4:** Given Zonen-Drift-Zeilen für `meteoalarm_feed:AT` und `meteoalarm_feed:IT`, When `WarnServiceHealth()` gelesen wird, Then stehen die `zone_drift`-Zähler je Land getrennt unter dem jeweiligen Landesschlüssel.

## Scope

- **Files:** 1 App-Datei (`internal/scheduler/warn_service_health.go`), ca. 6 Zeilen; Tests in `internal/scheduler/warn_service_health_test.go`.
- **Nicht dabei:** Meldetext-Unterscheidung „zu langsam/abgebrochen“ vs. „nicht erreichbar“ (Journal führt keine Ursache), Änderungen in henemm-infra.

## Definition of Done

- [ ] Go-Tests rot, dann grün; Auswertung `check-gregor20.sh` gegen echte Antwort belegt AC-2
- [ ] Bestehende Warn-Health-Tests grün
- [ ] CI grün, auf Staging geprüft, Prod-Deploy mit Selftest

## Test Plan

- [ ] Test 1: GIVEN Journal AT nur Fehlschläge, IT frischer Erfolg WHEN WarnServiceHealth THEN getrennte Schlüssel (AC-1)
- [ ] Test 2: GIVEN dieselbe Antwort WHEN Auswertungs-Python von check-gregor20.sh läuft THEN nur AT gemeldet (AC-2)
- [ ] Test 3: GIVEN meteoalarm:AT:p1, dwd_cap:DE, dpc:IT THEN Schlüssel unverändert (AC-3)
- [ ] Test 4: GIVEN Drift-Zeilen AT und IT THEN zone_drift je Land (AC-4)
