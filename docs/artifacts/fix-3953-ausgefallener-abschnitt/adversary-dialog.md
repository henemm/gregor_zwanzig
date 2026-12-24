# Adversary Dialog — fix-3953-ausgefallener-abschnitt
Spec: docs/specs/fast/fix-3953-ausgefallener-abschnitt.md
Datum: 2026-12-24 12:32

## Checkliste
- [x] **Input:** Alarm-Lauf mit teilweise gescheitertem Abruf und mindestens einem zugestellten Alarm.
- [x] **Output:** Vergleichsstand mit allen Abschnitten der bisherigen Basis.
- [x] **Side effects:** Vergleichsstand-Dateien können je Abschnitt das zusätzliche Feld `stand_at` tragen;
- [x] **AC-1:** Given ein Trip mit Briefing (Nacht am Ziel −1 °C) und ein Alarm-Lauf, in dem der Abruf des Ziels scheitert und Abschnitt 2 wegen Böen alarmiert / When im nächsten Lauf der Abruf wieder klappt und die Nacht am Ziel −9 °C bringt / Then kommt auf allen vier Kanälen ein Alarm zur Nacht am Ziel an.
- [x] **AC-2:** Given derselbe Ausfall wie in AC-1 / When im nächsten Lauf die Böen am Ziel deutlich über den Stand des Briefings steigen / Then meldet der Alarm auch das Ziel, nicht nur Abschnitt 2.
- [x] **AC-3:** Given ein Alarm-Lauf mit ausgefallenem Ziel und frischem Abschnitt 2 / When der Vergleichsstand geschrieben ist / Then trägt Abschnitt 2 den frischen Wert und das Ziel seinen bisherigen Wert, und die zeitliche Reihenfolge der Abschnitte stimmt.
- [x] **AC-4:** Given ein Briefing um 12:00 Uhr und ein Alarm zu Abschnitt 2 um 12:15 Uhr mit ausgefallenem Ziel / When um 12:30 Uhr allein das Ziel einen Alarm auslöst / Then nennen Alarm und Protokoll als Vergleichszeit den Stand des Ziels (12:00 Uhr); löst danach allein Abschnitt 2 aus, nennen sie dessen Stand.
- [x] **AC-5:** Given ein Ziel, das in zwei aufeinanderfolgenden alarmierenden Läufen ausfällt / When es im dritten Lauf wieder abgerufen wird / Then wird es gegen seinen ursprünglichen Stand geprüft und die Vergleichszeit ist die ursprüngliche.
- [x] **AC-6:** Given ein Vergleichsstand mit einem mitgeführten Abschnitt, dessen Stand älter als vier Stunden ist, und ein frischer Abschnitt daneben / When der nächste Lauf die Vergleichsbasis wählt / Then gilt weiter dieser Vergleichsstand und nicht das ältere Briefing; ist auch der jüngste Abschnitt älter als vier Stunden, gilt das Briefing.
- [x] **AC-7:** Given ein Orts-Vergleich mit zwei Orten, bei dem der Abruf des einen Orts scheitert und der andere alarmiert / When im nächsten Lauf der ausgefallene Ort wieder abgerufen wird und seine Werte sich verschlechtert haben / Then kommt ein Alarm für diesen Ort an.
- [x] **AC-8:** Given ein Vergleichsstand aus der Zeit vor dieser Änderung oder ein Lauf ohne Ausfall / When er geladen beziehungsweise geschrieben wird / Then bleiben Werte, Vergleichszeit und Dateiinhalt wie bisher, ohne zusätzliches Feld.
- [x] **AC-9:** Given zwei Nutzer mit gleichem Trip, bei nur einem fällt das Ziel aus / When beide den nächsten Lauf durchlaufen / Then behält jeder nur seinen eigenen Vergleichsstand, und die Werte des einen erscheinen nie beim anderen.

## Dialog

### Runde 1 (BROKEN)
**Adversary:** Was passiert, wenn der Abruf nicht mit einer Ausnahme endet? 26 Mutationen, zwei überlebt (M03 Rückfall der Vergleichszeit, M16 Reihenfolge).
**Implementierer:** F001: Anbieterfehler und Budget-Drossel liefern einen leeren Abschnitt mit `has_error=True`; er überschrieb den Vergleichsstand. F002: Tests nutzten nur `RuntimeError`. F003: Rückfall in `_vergleichszeit` ungetestet. F004: Sortierung nach Startzeit ungetestet. Behoben: solche Einträge zählen als fehlend, Tests für beide Ausfallwege, Budget-Drossel, Rückfall und Reihenfolge ergänzt.

Code reference: src/services/trip_alert.py:216

### Runde 2 (VERIFIED)
**Adversary:** Sind F001 bis F004 wirklich behoben, und halten AC-1 bis AC-9 sowie Input, Output und Side effects?
**Implementierer:** AC-1 bis AC-9 je durch gleichnamige Tests (`test_ac1_…` bis `test_ac9_…`) belegt, AC-1, 2, 5 und 9 mit Ausnahme und Anbieterfehler. Läufe des Prüfers mit benannten Dateien: 82, 315 und 519 bestanden. 19 von 19 Mutationen gefangen: Fehlerfilter, Rückfall, `min`/`max` der Zeiten, Sortierung, `stand_at` schreiben und lesen, Mitführen, Zeitzone, unlesbarer Stand. Quelldateien danach per sha256 unverändert.

Code reference: src/services/weather_snapshot.py:285
Code reference: src/services/trip_alert.py:1593

Der erste Mutationslauf in einer Kopie war ungültig (Prüfskripte fehlten) und zählt nicht; die Zahlen stammen aus dem Lauf im Arbeitsordner.

## Klarstellungen

- **F005 (LOW, kein Fehler laut Spec):** Scheitert der Zielabruf, während der eigene Nachtabruf klappt und alarmiert, behält das Ziel seinen bisherigen Nachtwert. Entscheidung Tech Lead: bleibt so. Der Abschnitt wird „unverändert und mit ihrem alten Stand“ mitgeführt; ein Mischstand aus zwei Zeitpunkten hätte keine richtige Vergleichszeit. Per Probe belegt: Gleiche Nacht bleibt still, die Entwarnung kommt. Nur aus dem Code geschlossen: Eine weitere Verschärfung nennt den Wert des Briefings mit dessen Uhrzeit als Vergleich, nicht den zuletzt gemeldeten.
- **F006 (LOW, theoretisch, nicht nachgestellt):** Haben Kanäle verschieden alte Stände, bekommt der neuere für den ausgefallenen Abschnitt die Werte der ältesten gemeinsamen Basis. Vorher fehlte der Abschnitt dort ganz; Wiederholungen verhindert das Melde-Gedächtnis.

## Herkunft der Vorbedingungen

Vergleichsstand und Briefing entstehen durch echte Briefing- und Alarm-Läufe, Ausfälle durch Fehler am Netzrand oder das echte Budget-Gate. Von Hand gesetzt sind nur: `has_error` im Reihenfolge-Test (durch die Ablauftests gedeckt), beschädigtes `stand_at` (reine Robustheit) und unbekannte Kennungen im Funktionstest des Rückfalls.

## Verdict

**VERIFIED**

## Geprüfte Dateien

- sha256:ea1d8d6e39409ea54b5f7f690323d6b6b8da48786b252b75344855fa26f1c130  src/services/trip_alert.py
- sha256:2dd1f9c82216c5e86419e7e6ddfe282bf1dfbe404efec4f50f99e4e2b55c5dc0  src/services/weather_snapshot.py

## Prüfbasis

- base: 7fe3ff91b578d821e9cf97c29bf44a9019ff5174
- blob:cb93421695c8192feeceb04d74926c7c6f58f4d4  src/services/trip_alert.py
- blob:6dac82c986e98260678ef831d500ce8ca65dc07e  src/services/weather_snapshot.py
- fp:7152005075c6bc1b0913caffd5813d30e5c137bc98d610f8cf3bc2460b8b3dcf  src/services/trip_alert.py
- fp:ca743ee6fc8692bb989bdb18d69c3d981d4e7389aa1475fea164fd02ac1cba48  src/services/weather_snapshot.py
