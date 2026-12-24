---
entity_id: fix_3953_ausgefallener_abschnitt
type: bugfix
created: 2026-12-24
updated: 2026-12-24
status: implemented
issue: 3953
epic: 2791
parent_issue: 2799
workflow: fix-3953-ausgefallener-abschnitt
adr: [ADR-0009, ADR-0021, ADR-0056]
supersedes: []
version: "1.0"
tags: [alarm, anker, trip]
---

# Ein Abruffehler macht einen Abschnitt nicht mehr stumm (#3953)

## Approval

- [x] Approved (automatisch, PO-Briefing-Ampel grün, 2026-12-24)

## Purpose

Scheitert in einem Alarm-Lauf der Wetterabruf eines Abschnitts, während ein anderer Abschnitt alarmiert, fehlt der
ausgefallene Abschnitt danach im Vergleichsstand und wird bis zum nächsten Briefing weder abgerufen noch geprüft.
Künftig behält er seinen letzten bekannten Stand und wird im nächsten Lauf wieder geprüft.

## Sichtbare Änderung

Kein neuer Text und keine neue Alarmart. Ein Alarm, der bisher ausblieb, kommt jetzt an. Seine Zeitangabe zum
Vergleichsstand nennt den Stand des gemeldeten Abschnitts, nicht den des letzten Alarms zu einem anderen Abschnitt.

## Source

- **File:** `src/services/trip_alert.py`: `check_and_send_alerts` (Trigger (a), Vergleichszeit),
  `_kanal_anker_kandidat`, `_write_rolling_alarm_anchor`
- **File:** `src/services/weather_snapshot.py`: `save_alarm_anchor`, `load_alarm_anchor`
- **Schicht:** Python-Core. Frontend und Go-API unverändert.

**Trip/Ortsvergleich:** Der Orts-Vergleich speichert je Ort eine eigene Datei und schreibt nur Orte mit ausgelöstem
Alarm (`compare_alert._schreibe_alarm_anker`). Ein ausgefallener Ort behält damit seinen Stand; das belegt AC-7 ohne
Codeänderung. **Kanäle:** Der Vergleichsstand wird je Kanal geführt, alle vier Kanäle laufen über denselben Weg.

## Scope

- **Dabei:** Vergleichsstand der Trip-Abweichungs-Alarme bei teilweisem Abrufausfall; Nachweis für den Orts-Vergleich.
- **Nicht dabei:** neue Alarmarten, andere Schwellen, amtliche Warnungen, Regen-Radar, neue Texte.

## Estimated Scope

- **LoC:** ~50 App-Code
- **Files:** 2 App-Dateien, 1 neue Testdatei, 1 angepasster Bestandstest
- **Effort:** medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `ampel_alarm.mit_bisherigem_wert` | Funktion | behält einzelne fehlende Größen frischer Abschnitte (#3945), unverändert |
| `utils.timezone.format_reference_at` | Funktion | Zeitangabe des Vergleichsstands, unverändert |
| `trip_alert._fetch_fresh_weather` | Methode | ruft nur Abschnitte ab, die im Vergleichsstand stehen, unverändert |

## Implementation Details

1. **Mitführen:** Beim Schreiben des rollierenden Vergleichsstands kommen zu den frischen Abschnitten alle Abschnitte
   der bisherigen Vergleichsbasis (`cached_weather`) hinzu, die im frischen Ergebnis fehlen, unverändert und mit
   ihrem alten Stand. Danach stabil nach `segment.start_time` sortieren. Beendete Abschnitte werden ebenso
   mitgeführt; der Zeitfilter in `_fetch_fresh_weather` überspringt sie weiter.
2. **Stand je Abschnitt:** `save_alarm_anchor` erhält die Kennungen der mitgeführten Abschnitte und schreibt für diese
   zusätzlich `stand_at` (Zeitpunkt ihres bisherigen Stands). `load_alarm_anchor` liefert als `fetched_at` den Wert
   aus `stand_at`, sonst wie bisher `snapshot_at`. Ein unlesbares `stand_at` zählt als fehlend. Das vorhandene Feld
   `fetched_at` bleibt dafür ungenutzt: Es weicht auch bei frischen Abschnitten um Minuten ab und würde deren
   Zeitangabe verschieben.
3. **Alter des Vergleichsstands:** `_kanal_anker_kandidat` misst am jüngsten Abschnitt statt am ersten. Sonst verfiele
   der Stand wegen eines alten mitgeführten Abschnitts zu früh (4-Stunden-Grenze) oder verlöre gegen das Briefing.
4. **Vergleichszeit im Alarm und im Protokoll:** ältester Stand der Abschnitte, zu denen tatsächlich gemeldet wird.
   Ist keiner davon in der Vergleichsbasis auffindbar, gilt wie bisher der erste Abschnitt. Die Zeitzone kommt weiter
   vom ersten Abschnitt.

**Alternative (verworfen):** nur Schritt 1. Kleiner, aber der nachgeholte Alarm nennt eine falsche Vergleichszeit und
der Stand kann zu früh verfallen. Es kippt keine frühere Entscheidung.

## Expected Behavior

- **Input:** Alarm-Lauf mit teilweise gescheitertem Abruf und mindestens einem zugestellten Alarm.
- **Output:** Vergleichsstand mit allen Abschnitten der bisherigen Basis.
- **Side effects:** Vergleichsstand-Dateien können je Abschnitt das zusätzliche Feld `stand_at` tragen;
  Bestandsdateien bleiben ohne Umstellung lesbar.

## Acceptance Criteria

- **AC-1:** Given ein Trip mit Briefing (Nacht am Ziel −1 °C) und ein Alarm-Lauf, in dem der Abruf des Ziels scheitert und Abschnitt 2 wegen Böen alarmiert / When im nächsten Lauf der Abruf wieder klappt und die Nacht am Ziel −9 °C bringt / Then kommt auf allen vier Kanälen ein Alarm zur Nacht am Ziel an.
  - Test: echter Briefing- und Alarm-Lauf mit Ausfall nur am Netzrand; geprüft werden die zugestellten Texte je Kanal.

- **AC-2:** Given derselbe Ausfall wie in AC-1 / When im nächsten Lauf die Böen am Ziel deutlich über den Stand des Briefings steigen / Then meldet der Alarm auch das Ziel, nicht nur Abschnitt 2.
  - Test: zugestellter Alarmtext nennt das Ziel mit dem neuen Böenwert.

- **AC-3:** Given ein Alarm-Lauf mit ausgefallenem Ziel und frischem Abschnitt 2 / When der Vergleichsstand geschrieben ist / Then trägt Abschnitt 2 den frischen Wert und das Ziel seinen bisherigen Wert, und die zeitliche Reihenfolge der Abschnitte stimmt.
  - Test: Vergleichsstand über den echten Ladeweg lesen und Werte je Abschnitt vergleichen.

- **AC-4:** Given ein Briefing um 12:00 Uhr und ein Alarm zu Abschnitt 2 um 12:15 Uhr mit ausgefallenem Ziel / When um 12:30 Uhr allein das Ziel einen Alarm auslöst / Then nennen Alarm und Protokoll als Vergleichszeit den Stand des Ziels (12:00 Uhr); löst danach allein Abschnitt 2 aus, nennen sie dessen Stand.
  - Test: Zeitangabe aus der zugestellten Mail und aus dem Protokolleintrag lesen, beide Fälle.

- **AC-5:** Given ein Ziel, das in zwei aufeinanderfolgenden alarmierenden Läufen ausfällt / When es im dritten Lauf wieder abgerufen wird / Then wird es gegen seinen ursprünglichen Stand geprüft und die Vergleichszeit ist die ursprüngliche.
  - Test: drei Alarm-Läufe nach einem Briefing, zugestellter Text und Vergleichszeit des dritten.

- **AC-6:** Given ein Vergleichsstand mit einem mitgeführten Abschnitt, dessen Stand älter als vier Stunden ist, und ein frischer Abschnitt daneben / When der nächste Lauf die Vergleichsbasis wählt / Then gilt weiter dieser Vergleichsstand und nicht das ältere Briefing; ist auch der jüngste Abschnitt älter als vier Stunden, gilt das Briefing.
  - Test: beide Seiten der Grenze über die echte Auswahl der Vergleichsbasis.

- **AC-7:** Given ein Orts-Vergleich mit zwei Orten, bei dem der Abruf des einen Orts scheitert und der andere alarmiert / When im nächsten Lauf der ausgefallene Ort wieder abgerufen wird und seine Werte sich verschlechtert haben / Then kommt ein Alarm für diesen Ort an.
  - Test: echter Briefing- und Alarm-Lauf des Orts-Vergleichs; Bestandsverhalten, darf von Anfang an grün sein.

- **AC-8:** Given ein Vergleichsstand aus der Zeit vor dieser Änderung oder ein Lauf ohne Ausfall / When er geladen beziehungsweise geschrieben wird / Then bleiben Werte, Vergleichszeit und Dateiinhalt wie bisher, ohne zusätzliches Feld.
  - Test: Datei ohne `stand_at` laden; Lauf ohne ausgefallenen oder beendeten Abschnitt schreiben und Felder prüfen.

- **AC-9:** Given zwei Nutzer mit gleichem Trip, bei nur einem fällt das Ziel aus / When beide den nächsten Lauf durchlaufen / Then behält jeder nur seinen eigenen Vergleichsstand, und die Werte des einen erscheinen nie beim anderen.
  - Test: zwei echte Nutzerkennungen, Vergleichsstände und zugestellte Alarme getrennt geprüft.

## Test Plan

Neue Datei `tests/tdd/test_3953_ausgefallener_abschnitt.py`, Aufbau aus `test_3945_alarm_nacht.py` und
`test_3945_alarm_schneehoehe.py`. Der Bestandstest `test_fehlt_der_ziel_abschnitt_gibt_es_keinen_nachtabruf` hält
das Fehlverhalten fest und wird auf den Erhalt des Ziels geändert.
`test_ac10_trip_anker_uebernimmt_den_frischen_wert_des_eigenen_abschnitts` bleibt grün.

## Definition of Done

- Alle Akzeptanzkriterien durch Tests belegt, die vorher rot waren (Ausnahme: AC-7 und AC-8, Bestandsverhalten).
- Bestandstests zu Alarmen und Vergleichsstand grün, unabhängige Gegenprüfung ohne offenen Befund.
- Auf Staging geprüft, nach Produktion ausgeliefert, Selbsttest bestanden, Issue #3953 geschlossen.

## Known Limitations

- Fällt der Abruf dauerhaft aus, wird der Abschnitt weiter nicht bewertet; geändert ist nur, dass er wieder geprüft
  wird, sobald ein Abruf gelingt.
- Meldet ein Alarm mehrere Abschnitte mit verschiedenem Stand, steht dort eine Zeit: die älteste.
- Im Orts-Vergleich nennt ein Alarm zu mehreren Orten weiter die Zeit des ersten Orts (Bestand, nicht Teil).

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue
- **Rationale:** ADR-0056 (Vergleichsstand je Kanal, fortgeschrieben nur nach Zustellung) bleibt; der Stand wird nur
  vollständig statt lückenhaft geschrieben.

## Changelog

- 2026-12-24: Initial spec created
