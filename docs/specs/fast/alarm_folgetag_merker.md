---
entity_id: alarm_folgetag_merker
type: fast
created: 2026-12-25
status: implemented
supersedes: []
---

# Mini-Spec: Alarm-Merker gilt nur für den Etappentag, für den er gemeldet wurde

**Issue #3952** (Bezug #3945, #2799, ADR-0106). Hat ein Trip nur das Abend-Briefing, bleibt der Merker `alert_state["<Feld>:<Abschnitt>"]["last_reported_value"]` vom Vortag stehen. `ampel_alarm._bezug()` vergleicht dann gegen den Vortagswert statt gegen den Briefing-Wert des neuen Etappentags; der Farb-Alarm bleibt aus.

## Änderung

1. `trip_alert.py` schreibt beim Merken zusätzlich `stage_date` (ISO-Datum des Etappentags = `trip_local_today(trip, now_utc)`).
2. `AlertEvaluationConfig` bekommt das optionale Feld `stage_date`; `trip_alert.py` setzt es für den Lauf.
3. `ampel_changes(..., tag=None)` reicht den Tag an `_bezug()` weiter; `DeviationAlertEngine.evaluate()` übergibt `config.stage_date`. `_bezug()` ignoriert einen Merker, dessen Tag vom Lauf-Tag abweicht (Bezug = Anker).
4. Merker ohne `stage_date` (Altbestand): Tag = Ortsdatum von `reported_at` in `config.zone`. Ein Merker vom selben Tag gilt weiter (kein Doppel-Alarm am Umstellungstag), ein älterer entfällt. Fehlt auch `reported_at`, gilt der Merker wie bisher.
5. `tag=None` (Ortsvergleich-Pfad, kein Etappentag) verhält sich unverändert.

Berührt: `src/services/ampel_alarm.py`, `src/services/deviation_alert_engine.py`, `src/services/trip_alert.py`. Keine neue Abhängigkeit, keine Schlüssel-Änderung außer dem zusätzlichen Feld `stage_date` im Merker (Read-Modify-Write bleibt: bestehende Einträge werden nicht gelöscht).

## Acceptance Criteria

- **AC-1:** Given ein Trip nur mit Abend-Briefing, das für Tag 2 eine Nacht von −1 °C nennt, und ein Alarm an Tag 1 um 18:30 (Nacht −4 °C) hat den Merker geschrieben, When an Tag 2 um 08:00 die Nacht −4 °C beträgt, Then löst der Alarm für die Nacht aus (Bezug ist der Briefing-Wert, nicht der Vortags-Merker).
- **AC-2:** Given derselbe Ablauf mit Böen am Abschnitt „Ziel“, When an Tag 2 der Wert gegenüber dem Briefing-Wert die Farbgrenze überschreitet, Then löst der Alarm für Böen aus.
- **AC-3:** Given ein Alarm wurde an Tag 2 gemeldet, When derselbe Wert am selben Etappentag erneut geprüft wird, Then bleibt der Alarm aus (Entdopplung innerhalb des Etappentags wie bisher).
- **AC-4:** Given ein vorhandener Merker ohne `stage_date` mit `reported_at` am heutigen Ortstag, When der Lauf prüft, Then gilt der Merker (kein Fehler, kein Doppel-Alarm); mit `reported_at` an einem früheren Ortstag gilt er nicht.
- **AC-5:** Given der Ortsvergleich-Alarm (ohne Etappentag), When er prüft, Then ist sein Verhalten unverändert.

## Scope

Nur die drei genannten Dateien (App-Code geschätzt unter 40 Zeilen). Nicht dabei: Prüfer-Änderungen, Stunden-Anzeige im Alarm (#3968), Ortsvergleich-Verhalten.

## Test Plan

Ende-zu-Ende-Test nach dem Muster `tests/tdd/test_3945_alarm_nacht.py` (echtes Abend-Briefing, Alarm 18:30 Tag 1, Alarm 08:00 Tag 2), je für Nacht und Böen (AC-1, AC-2), plus Tests für Entdopplung am selben Tag (AC-3), Altmerker mit/ohne Datum (AC-4) und unveränderten Ortsvergleich (AC-5). Zuerst rot, dann grün; danach die betroffenen Alarm-Tests.

## Definition of Done

Neue Tests grün, vorher rot nachgewiesen; betroffene Alarm-Tests grün; PR mit allen CI-Checks grün gemerged, auf Staging verifiziert, deployt, Issue #3952 geschlossen.
