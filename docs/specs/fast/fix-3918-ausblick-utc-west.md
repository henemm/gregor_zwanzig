---
entity_id: fix_3918_ausblick_utc_west
type: fast
created: 2026-12-25
status: draft
supersedes: []
---

# Mini-Spec: Trip-Ausblick westlich von UTC auf den Ortstag der Etappe begrenzen

- **Status:** Draft
- **created:** 2026-12-25
- **Workflow:** fix-3918-ausblick-utc-west (Bug fast-track, Issue #3918, Epic #2733)

## Ursache

`trend_zeile` (`src/services/trip_report_scheduler.py`) reicht die ungefilterte
Segment-Zeitreihe als flache Punktliste an `build_outlook_row`
(`src/output/renderers/email/outlook.py`). Der Abruf läuft tageweise in UTC; in
Zonen weit westlich von UTC (z. B. UTC−7) reicht die Antwort deshalb in den
Ortsvortag (ab 17 Uhr) und in den Ortsfolgetag (bis 16 Uhr). `build_outlook_row`
bildet je Punkt nur die Ortsstunde (`local_hour`), kein Datum: Stunden fremder
Ortstage überlagern die Stunden des Etappentags (Gewitter, Regen, Wind, Böen,
Hagel-Stunden, Gewitter-Signale der Ausblickzeile).

Nicht betroffen: das Tagesaggregat (`aggregate_stage`, segmentgefenstert) und die
Temperatur-Extrema (`build_day_window_points`, segmentgefenstert).

## Scope

- Datei: `src/services/trip_report_scheduler.py` (`trend_zeile`), ca. 10–20 Zeilen App-Code.
- Neue Testdatei unter `tests/` (Kern-Schicht).
- Kein Frontend, kein Datenmodell, keine neue Abhängigkeit.

## Was ändert sich

- `trend_zeile` begrenzt die flache Punktliste vor `build_outlook_row` auf den
  **Ortskalendertag der Etappe**: nur Punkte, deren Ortsdatum (in derselben Zone
  `tz`, mit der `build_outlook_row` die Ortsstunde bildet) gleich dem Ortsdatum
  des Etappenbeginns (Startzeit des ersten Segments in `tz`) ist. Ende damit an
  Ortsmitternacht, analog `_ortsmitternacht` aus #3904.
- Fehlt eine Segment-Startzeit (Test-Doubles ohne `.segment`), bleibt die Liste
  ungefiltert (fail-soft, heutiges Verhalten).

## Was darf sich NICHT ändern

- Zonen östlich von UTC und UTC selbst: Ausblickzeile wertgleich zu heute
  (Abruf-Tag = Ortstag, Filter entfernt nichts aus dem Etappentag).
- Tagesaggregat, Temperatur-/gefühlte-Temperatur-Spanne, `note`, `date`, Konfidenz.
- Compare-Ausblick (eigener Aufruf von `build_outlook_row`, nicht `trend_zeile`).
- Keine Änderung an Abruf oder Provider (`_kappe_mitgezogenes_ende` bleibt).

## Acceptance Criteria

- **AC-1:** Given eine Etappe in UTC−7 (z. B. America/Denver), Ankunft 20 Uhr Ortszeit, die Zeitreihe enthält am Folgetag um 12 Uhr Ortszeit ein Gewitter (thunder_level HIGH) und am Etappentag keines, When `trend_zeile` die Ausblickzeile baut, Then enthält `hourly_thunder` keine Stunde mit Gewitterwert und die Gewitter-Zelle meldet für den Etappentag kein Gewitter.
- **AC-2:** Given dieselbe Etappe in UTC−7 mit Regen 5 mm am Ortsvortag um 18 Uhr und trockenem Etappentag, When `trend_zeile` die Ausblickzeile baut, Then enthält `hourly_precip` für 18 Uhr keinen Wert größer 0 aus dem Vortag.
- **AC-3:** Given eine Etappe in Europe/Vienna (östlich von UTC) mit identischer Zeitreihe vor und nach dem Fix, When `trend_zeile` die Ausblickzeile baut, Then sind alle Felder der Zeile wertgleich zum Stand vor dem Fix.
- **AC-4:** Given ein Gewitter am Etappentag selbst um 15 Uhr Ortszeit in UTC−7, When `trend_zeile` die Ausblickzeile baut, Then bleibt das Gewitter um 15 Uhr in `hourly_thunder` erhalten (Filter entfernt nur fremde Ortstage).
- **AC-5 (nachgelagert):** Given der Fix ist auf Staging, When ein Trip-Briefing für einen Trip in einer Zone westlich von UTC zugestellt wird, Then meldet die Ausblickzeile nur Stunden des Etappentags und `briefing_mail_validator.py` endet mit Exit 0 (nachgelagert).

## Test Plan

- Kern-Schicht: echter `trend_zeile`-Aufruf mit konstruierten `SegmentWeatherData`
  (kein Mock), AC-1/AC-2 rot vor dem Fix, AC-3/AC-4 grün davor und danach.
- Mutationsprobe: Filter entfernen bzw. Datum am falschen Ende (UTC statt Ortszeit)
  muss AC-1 oder AC-2 rot machen.

## Definition of Done

- AC-1 bis AC-4 als Kern-Tests grün (AC-1/AC-2 vorher rot nachgewiesen).
- Betroffene bestehende Ausblick-Tests grün.
- Staging-Briefing zugestellt, `briefing_mail_validator.py` Exit 0 (AC-5).
- Issue #3918 mit Nachweis geschlossen.
