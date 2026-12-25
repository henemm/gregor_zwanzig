---
entity_id: fix_3968_alarm_stunde_im_abschnitt
type: fast
created: 2026-12-25
status: draft
issue: 3968
supersedes: []
---

# Mini-Spec: Alarm nennt als staerkste Stunde nur eine Stunde im Abschnitt

**Issue #3968** (Teil von #2261, gesehen bei der Staging-Abnahme von #3953).

## Problem

Alarm-Mails nennen als „staerkste Stunde“ eine Uhrzeit ausserhalb des Abschnitts
(Beispiel: 01:00, Abschnitte 14:48–16:48 und 16:09–20:00). Wert und Uhrzeit
stammen aus verschiedenen Fenstern: Der Wert kommt aus dem Abschnitt, die Uhrzeit
aus der ganzen Tagesreihe.

## Ursache

`_SegmentIdShim` (`src/services/deviation_alert_engine.py`) setzt
`start_time`/`end_time` auf den ersten und letzten Zeitstempel der **ganzen**
Reihe. `_peak_occurred_at()` filtert damit nicht auf den Abschnitt. Das
Abschnittsfenster liegt bereits auf `PointWeatherData.fenster`
(`TripSegmentWeatherAdapter.to_points`, Orte: Tagesfenster), wird aber nur in
`ampel_alarm._werte` fuer Seite „beide“ benutzt. Beide Aufrufer des Shims
(`ampel_alarm.ampel_changes`, `DeviationAlertEngine._detect_all_changes`)
sind betroffen.

## Loesung

`_SegmentIdShim.__init__`: Hat der Punkt ein `fenster` (Start, Ende), werden
`start_time`/`end_time` daraus gesetzt, sonst wie bisher aus der Reihe. Eine
Stelle, beide Aufrufer, alle vier Kanaele (Ereigniszeit entsteht vor der
Kanal-Aufteilung). Keine Aenderung an `ampel_alarm.py` selbst (parallel baut
#3952 dort).

**Alternative (verworfen):** Fenster in `ampel_changes` an den Shim durchreichen.
Verworfen: laesst den zweiten Aufrufer (`_detect_all_changes`) unrepariert und
kollidiert mit #3952 in derselben Datei.

## Scope

Nur die Ereigniszeit (staerkste Stunde) im Alarm. Nicht Teil: Wertberechnung,
Merker-Logik (#3952), Pruefer (eigenes Issue).

## Acceptance Criteria

- **AC-1:** Reihe mit hoeherem Wert nachts ausserhalb, Abschnitt nachmittags: die Ereigniszeit des Alarms ist die Stunde des Abschnittswerts, nicht die Nacht.
- **AC-2:** Ohne `fenster` (Orts-Anker, alte Punkte) bleibt das Verhalten unveraendert; vorhandene Alarm-Tests bleiben gruen.
- **AC-3:** Gilt fuer Trip und Orte-Vergleich und fuer beide Aufrufer des Shims (`ampel_changes`, `_detect_all_changes`).

## Test Plan

`tests/tdd/test_3968_alarm_stunde_im_abschnitt.py`, je Test ohne Fix rot, mit Fix gruen:

- **T-1 (AC-1):** echter Einstieg `TripAlertService.check_and_send_alerts`, Tagesreihe mit Nachtwert hoeher als der Abschnittswert; Protokoll-Eintrag `event_at` ist die Nachmittagsstunde.
- **T-2 (AC-3, Orte):** `ampel_changes` mit Punkten wie im Orte-Vergleich (Fenster = Tagesfenster, Nachtstunde davor/danach ausserhalb); `occurred_at` liegt im Tagesfenster.
- **T-3 (AC-3, zweiter Aufrufer):** `DeviationAlertEngine._detect_all_changes` mit Fenster-Punkt; `occurred_at` liegt im Fenster.
- **T-4 (AC-2):** Punkt ohne `fenster`: `occurred_at` unveraendert (Spitze der ganzen Reihe).

Dazu betroffene Alarm-Tests (3944, 3556, Engine) als Regression.

## Definition of Done

Test rot dann gruen, betroffene Tests gruen, Validierung, Auslieferung bis Produktion.

## Betroffene Dateien

- `src/services/deviation_alert_engine.py` (ca. 5 Zeilen)
- `tests/tdd/test_3968_alarm_stunde_im_abschnitt.py` (neu)
