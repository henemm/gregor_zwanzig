# Adversary Dialog — fix-3968-alarm-stunde-im-abschnitt
Spec: docs/specs/fast/fix-3968-alarm-stunde-im-abschnitt.md
Datum: 2026-12-25 15:50

## Checkliste
- [x] **AC-1:** Reihe mit hoeherem Wert nachts ausserhalb, Abschnitt nachmittags: die Ereigniszeit des Alarms ist die Stunde des Abschnittswerts, nicht die Nacht.
- [x] **AC-2:** Ohne `fenster` (Orts-Anker, alte Punkte) bleibt das Verhalten unveraendert; vorhandene Alarm-Tests bleiben gruen.
- [x] **AC-3:** Gilt fuer Trip und Orte-Vergleich und fuer beide Aufrufer des Shims (`ampel_changes`, `_detect_all_changes`).

## Dialog

### Runde 1
**Adversary:** AC-1: Beweis? Mutationen M1-M5 (Fenster ignorieren, Tupel vertauscht, end/start None, getattr ausgehebelt) muessen rot werden.
**Implementierer:** Shim setzt start/end aus `fenster`); T-1 ueber echten Einstieg check_and_send_alerts: event_at 14:00 UTC statt 01:00. Alle 5 Mutationen: T-1, T-2, T-3 rot, per diff zurueckgespielt.

### Runde 2
**Adversary:** AC-2/AC-3: ohne fenster unveraendert? beide Aufrufer, Trip und Orte? Randfaelle?
**Implementierer:** Rueckfall auf Reihe); T-4 beide Aufrufer erwartet 01:00. Code reference: src/services/ampel_alarm.py:322 und src/services/deviation_alert_engine.py:215 beide ueber `_SegmentIdShim`; T-2 (Orte), T-3 (`_detect_all_changes`). Randfaelle naiv/aware/leer/invertiert: Rueckfall auf Reihe, kein Absturz (F001 LOW, Altverhalten, kein Blocker). Regression 3944/816/cooldown/3708 gruen.

## Belege
Code reference: src/services/deviation_alert_engine.py:91
Code reference: src/services/deviation_alert_engine.py:96
Code reference: src/services/ampel_alarm.py:322
Code reference: src/services/deviation_alert_engine.py:215

## Herkunft der Vorbedingungen

Keine Vorbedingungen mit Herkunftsfrage (reiner Rechenweg im Shim).

## Verdict

VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:70bf3a06625bff50f59995846207f3abf6d0fff8e4d8eecdd2f2935edd4204da  src/services/ampel_alarm.py
- sha256:542f13c6c920eefe4d681ac0ec6f3edff631ec8a0c0e632cc95adb02d0afabfd  src/services/deviation_alert_engine.py

## Prüfbasis

- base: 0e29620fe6136c17470342f04b757ad96f2ecde0
- blob:5753546db6c75e89bfa52564d11f02504a4cd1f6  src/services/ampel_alarm.py
- blob:c676466ab6a24dfa1983d4b1d015d4762e2724d7  src/services/deviation_alert_engine.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/services/ampel_alarm.py
- fp:4c12cd0041840cde6627fa457b7f896af4aee20e8015a53df786a3a3d8b7723d  src/services/deviation_alert_engine.py
