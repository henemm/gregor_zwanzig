# Adversary Dialog — warn-gesundheit-je-land
Spec: docs/specs/fast/warn-gesundheit-je-land-3835.md
Datum: 2026-12-27 08:25

## Checkliste
- [x] **AC-1:** Given das Journal enthält für `meteoalarm_feed:AT` seit 6 Stunden nur Fehlschläge und für `meteoalarm_feed:IT` vor 5 Minuten einen Erfolg, When `WarnServiceHealth()` gelesen wird, Then hat `meteoalarm_feed:AT` kein `last_success_at` (nil) bei frischem `last_attempt_at`, und `meteoalarm_feed:IT` hat einen frischen `last_success_at`. — Beleg: Mutation gefangen: --- FAIL TestWarnServiceHealth_MeteoalarmFeedUnterdienstGehtInLand
- [x] **AC-2:** Given dieselben Journalzeilen, When die Auswertung von `check-gregor20.sh` über die Antwort läuft, Then meldet sie ausschließlich `meteoalarm_feed:AT` als „kein Erfolg“ und `meteoalarm_feed:IT` nicht. — Beleg: Mutation gefangen: --- FAIL TestWarnServiceHealth_MeteoalarmFeedUnterdienstGehtInLand
- [x] **AC-3:** Given Journalzeilen für `meteoalarm:AT:p1`, `dwd_cap:DE` und `dpc:IT`, When `WarnServiceHealth()` gelesen wird, Then lauten die Schlüssel weiter `meteoalarm`, `dwd_cap` und `dpc`. — Beleg: Mutation gefangen: --- FAIL TestWarnServiceHealth_MeteoalarmFeedUnterdienstGehtInLand
- [x] **AC-4:** Given Zonen-Drift-Zeilen für `meteoalarm_feed:AT` und `meteoalarm_feed:IT`, When `WarnServiceHealth()` gelesen wird, Then stehen die `zone_drift`-Zähler je Land getrennt unter dem jeweiligen Landesschlüssel. — Beleg: Mutation gefangen: --- FAIL TestWarnServiceHealth_MeteoalarmFeedUnterdienstGehtInLand

## Dialog

### Runde 1
Runde 1: go test -count=1 ./internal/scheduler gruen (ok 19.9s). Test TestWarnServiceHealth_MeteoalarmFeedUnterdienstGehtInLand existiert (warn_service_health_test.go:708) und prueft Schluessel meteoalarm_feed:AT sowie Abwesenheit von meteoalarm_feed:AT:p1. Mutation `if idx := strings.IndexByte(rest, ':'); idx >= 0` -> `if idx := -1; idx >= 0` (warn_service_health.go:40, String-Ersetzung, Sicherung im Scratchpad): Test rot (--- FAIL TestWarnServiceHealth_MeteoalarmFeedUnterdienstGehtInLand). Wiederherstellung per diff identisch, danach Suite wieder gruen.

### Runde 2
Runde 2: Diff gegen Produktionscode geprueft (10 Zeilen in canonicalWarnServiceName: CutPrefix meteoalarm_feed:, Unterdienst abgetrennt, ohne Land bleibt meteoalarm_feed:). Andere Dienste (meteoalarm, dwd_cap, dpc) laufen unveraendert ueber den alten Pfad (AC-3). Kein neuer Befund; Rand meteoalarm_feed ohne Doppelpunkt bleibt unveraendert, leeres Land (meteoalarm_feed:) ergibt meteoalarm_feed: - harmlos, kommt nicht vor.

### Runde 3
Runde 3 (Confirmations):
Code reference: internal/scheduler/warn_service_health.go:40
Code reference: internal/scheduler/warn_service_health_test.go:708
Evidenz: Mutation gefangen: --- FAIL TestWarnServiceHealth_MeteoalarmFeedUnterdienstGehtInLand

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Keine Vorbedingungen ausserhalb des Tests: Journalzeilen werden im Test selbst erzeugt (writeWarnServiceCallsJournal), Pruefling ist derselbe Weg WarnServiceHealth().

## Verdict
**VERIFIED**

F001 behoben: Neuer Test faengt die Mutation. Keine neuen Befunde.

## Verdict
**VERIFIED**

F001 behoben, keine neuen Befunde.

## Geprüfte Dateien

- sha256:cda06b6669120993f26e62542ae3a60c59df8647373235f7bbfd627823411275  internal/scheduler/warn_service_health.go
- sha256:60881fc6f572374994120b8a811cd469f6a156cdd790f75bd1cb552a7058a1f3  internal/scheduler/warn_service_health_test.go

## Prüfbasis

- base: aaddcd124eb0b0c0cea85cfe1d46339ebac33267
- blob:3d4b80a8938255264e5a8bbc96c85dfebe312144  internal/scheduler/warn_service_health.go
- blob:f6069397e8aac80dacd348bc3f4820a1d0609cba  internal/scheduler/warn_service_health_test.go
- fp:c42fc49879b38b1a81ad89692ff9b26c8c0f3b6bcddeda346984c96d87fa5687  internal/scheduler/warn_service_health.go
- fp:5b11877732fd14973af7524a082a1fa23e2280432a7350cc05d52a4454c512e8  internal/scheduler/warn_service_health_test.go
