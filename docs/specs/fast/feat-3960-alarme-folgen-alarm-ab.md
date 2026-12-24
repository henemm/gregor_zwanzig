---
entity_id: feat_3960_alarme_folgen_alarm_ab
type: bugfix
created: 2026-12-24
updated: 2026-12-24
status: implemented
supersedes: []
version: "1.0"
workflow: feat-3960-alarme-folgen-alarm-ab
---
# Mini-Spec: Alle Alarme folgen „Alarm ab“ (#3960, mit #3961)

Epic #2791, Rest von #2799. Setzt ADR-0106 Nr. 4 und 7 um; dessen Übergangsregel D4 (Beginn-Alarme und
Nullgradgrenze auf der alten Logik) galt nur bis S7 und endet hiermit. #3961 läuft im selben Durchlauf mit:
PO-Entscheidung vom 24.12.2026, Variante 1.

## Problem

Steht Gewitter oder Niederschlag auf „Alarm ab: Nie“, kommen trotzdem „Gewitter früher/später“ und „Starkregen
früher/später“ (nachgestellt am 24.12.2026 mit dem echten Auswertungskern). Ursache: Diese Alarme lesen nur die
alte Empfindlichkeit `metric_alert_levels`, die in der Oberfläche nicht mehr einstellbar ist. Auch die Schwelle
der Nacht-Gewitter-Warnung hängt noch daran.

## Was ändert sich

| Alarmpfad | Heute | Neu |
|---|---|---|
| Beginn-Alarme Gewitter, Starkregen | alte Stufe, sonst „standard“; „Nie“ wirkt nicht | nur wenn die Größe gewählt ist und „Alarm ab“ nicht „Nie“ ist; immer Standard: ab 1 h früher, ab 3 h später |
| Nullgradgrenze | alte Stufe „off“ schaltet ab | nur Auswahl und „Alarm ab“ |
| „Hat der Trip eine Alarmquelle?“ (Server und Trip-Übersicht) | alte Stufen zählen mit | alte Stufen zählen nicht mehr |
| Test-Alarm eines Orte-Abos | Beispiele nach alten Stufen | Beispiele der gewählten Größen mit Standardschwelle |
| Nacht-Gewitter-Warnung (#3961) | „sensibel“ weckt ab „mittel“ | immer ab „hoch“, unabhängig von „Alarm ab“; das Häkchen je Etappe ist die einzige Einstellung |

Die Farbe hinter „Alarm ab“ (Orange oder Rot) ändert den Beginn-Alarm nicht, denn eine Uhrzeit hat keine Farbe; nur „Nie“
schaltet ihn ab.

## Scope

- `src/services/deviation_alert_engine.py`: `beginn_regeln` liest die aufgelöste Ampel statt der Stufen; die Größe
  hinter dem Beginn kommt aus der vorhandenen Zuordnung `_ALERT_METRIC_TO_CATALOG_ID`.
- `src/services/ampel_alarm.py`, `trip_alert.py`, `compare_alert.py`, `alert_test_service.py`, `point_weather.py`:
  Parameter bzw. Feld für die alten Stufen entfällt.
- `src/services/trip_alert_night.py`: feste Schwelle `ThunderLevel.HIGH`.
- `frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts`: Spiegel der Alarmquellen-Regel.
- `.claude/hooks/` (Prüfer der Alarm-Mail): dieselbe Alarmquellen-Regel, ohne alte Stufen.
- Doku: Nachträge in ADR-0106 (D4 beendet) und ADR-0133 (Schwelle fest), `docs/reference/api_contract.md`,
  `docs/reference/mail_validators.md`.

Schätzung: rund 80 Zeilen App-Code, überwiegend Wegfall. Es sind mehr als fünf Dateien, weil jede nur wenige Zeilen Lesezugriff
verliert; aufgeteilt bliebe zwischenzeitlich ein Teil der Alarme auf der alten Einstellung.

## Acceptance Criteria

- **AC-1:** Given ein Trip und ein Orte-Abo mit gewähltem Gewitter und „Alarm ab: Nie“ bei Gewitter / When sich der vorhergesagte Gewitterbeginn von 16 auf 12 Uhr verschiebt / Then kommt bei beiden kein Alarm „Gewitter früher“; dasselbe gilt für Niederschlag und „Starkregen früher/später“
- **AC-2:** Given dieselben Abos mit „Alarm ab: Orange“ oder „Rot“, eigens gesetzt oder aus der Vorlage / When sich der Beginn um mindestens 1 Stunde nach vorn oder 3 Stunden nach hinten verschiebt / Then kommt der Beginn-Alarm wie bisher, bei kleinerer Verschiebung keiner
- **AC-3:** Given Gewitter auf „Nie“ und Niederschlag auf „Orange“ / When sich der Beginn von Gewitter und Starkregen verschiebt / Then kommt nur der Starkregen-Alarm, umgekehrt nur der Gewitter-Alarm; eine im Reiter Wetter abgewählte Größe meldet nie einen Beginn
- **AC-4:** Given ein Trip und ein Orte-Abo mit gespeicherten alten Stufen („off“, entspannt, sensibel) / When der Alarm-Lauf Beginn-Alarme, Nullgradgrenze und die übrigen Größen prüft / Then kommen genau dieselben Alarme wie bei demselben Abo ohne alte Stufen
- **AC-5:** Given ein Trip mit „Wetteränderungen“ aus, der als einzige mögliche Quelle alte Stufen trägt / When der Alarm-Lauf und die Trip-Übersicht prüfen, ob Wetter-Alarme aktiv sind / Then sagen beide nein; mit einer gewählten Größe, deren „Alarm ab“ nicht „Nie“ ist, sagen beide ja
- **AC-6:** Given ein Orte-Abo mit alten Stufen, darunter „off“ / When der Nutzer einen Test-Alarm auslöst / Then nennt dieser dieselben Größen und Schwellen wie bei demselben Abo ohne alte Stufen
- **AC-7:** Given ein Trip mit gesetztem Nacht-Häkchen und beliebiger alter Gewitter-Stufe oder „Alarm ab“, auch „Nie“ / When für die Nacht Gewitter der Stufe „mittel“ bzw. „hoch“ vorhergesagt ist / Then warnt er bei „mittel“ nie und bei „hoch“ immer; ohne Häkchen kommt keine Nacht-Warnung
- **AC-8:** Given ein Trip und ein Orte-Abo zweier verschiedener Nutzer mit gespeicherten alten Stufen / When jeder sein Abo lädt und mit einer anderen Änderung speichert / Then stehen die alten Stufen danach unverändert in seiner eigenen Datei

## Was darf sich nicht ändern

- Texte, Dringlichkeit, Ruhezeiten, Sperrzeiten und Kanäle der Alarme (alle vier Kanäle, ein gemeinsamer Auswertungskern).
- Farbwechsel-Alarme, amtliche Warnungen und Radar-Alarme.
- Gespeicherte Daten: keine Migration, kein Feld entfällt; Laden, Speichern und Durchreichen der alten Stufen bleiben.
- Ein Abo mit leerer Metrik-Auswahl bekommt keine neuen Beginn-Alarme.

## Bestand Produktion (24.12.2026, nur gelesen, 21 Briefings)

Vier Briefings tragen alte Stufen, alle vier haben auch die Ampel; keines enthält eine Stufe für die Beginn-Alarme, keines
„off“ bei der Nullgradgrenze, keines das Nacht-Häkchen. Kein Bestands-Abo verliert durch die Umstellung einen Alarm.

## Nicht dabei

- Der Test-Alarm wertet „Alarm ab“ weiterhin nicht aus: Er zeigt Beispiele, um die Kanäle zu prüfen.
- Löschen der gespeicherten Altwerte.

## Test Plan

- Kerntests über den echten Prüfweg für Trip und Orte (AC-1 bis AC-4), Alarm-Lauf und Frontend-Modelltest mit
  denselben Fällen (AC-5), Test-Alarm (AC-6), Nacht-Prüfung (AC-7), Speichern mit zwei Nutzern (AC-8).
- Bestehende Tests, die die Wirkung alter Stufen zusichern, werden auf „Alarm ab“ umgestellt; keine noch gültige Zusicherung entfällt.
- Nach Auslieferung auf Staging: Beginn-Alarm mit „Orange“ kommt an, mit „Nie“ nicht, bei Trip und Orten.

## Definition of Done

- AC-1 bis AC-8 mit Tests belegt, alle CI-Prüfungen grün.
- Unabhängige Gegenprüfung mit gezielten Verfälschungen ohne offenen Befund.
- ADR-Nachträge und Schnittstellen-Doku stimmen mit dem Verhalten überein.
- Auf Staging geprüft, live, #3960 und #3961 geschlossen.

## Alternative (verworfen)

Beim Setzen von „Nie“ zusätzlich die alte Stufe auf „off“ schreiben: kleiner Eingriff, aber zwei Einstellungen für eine
Frage blieben bestehen. Das würde ADR-0106 Nr. 7 kippen. Für die Nacht verworfen: Sie folgt „Alarm ab“; ab Werk hätte dann schon
„mittel“ geweckt.

## Klarstellungen

- 24.12.2026: Der Prüfer der Alarm-Mail (Scope-Punkt Prüfer samt `mail_validators.md`) wird in #3964 mit eigenem Workflow
  geliefert, weil ein Prüfer nie im selben Workflow geändert wird, dessen Ergebnis er prüft. #3964 ist Voraussetzung für
  die gemeinsame Staging-Abnahme. AC-1 bis AC-8 bleiben unverändert.
- 24.12.2026, zu AC-5 (F001): „Alarm ab“ macht einen Trip nur dann zur Alarmquelle, wenn seine Ampel gespeichert ist
  (Bestandsregel #2794 AC-29); Server und Übersicht entscheiden gleich.
