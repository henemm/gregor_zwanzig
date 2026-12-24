---
entity_id: feat_3946_alt_alarmlogik_abbau
type: refactor
created: 2026-12-24
updated: 2026-12-24
status: implemented
supersedes: []
version: "1.0"
workflow: feat-3946-alt-alarmlogik-abbau
---

# Mini-Spec: Reste der alten Änderungs-Alarmlogik abbauen (#3946, S7d)

Umsetzung von AC-20 der freigegebenen Gesamt-Spec `docs/specs/modules/feat_2799_s7_ampel_weitere.md`. Reiner Abbau: Kein Nutzer bekommt dadurch mehr, weniger oder andere Alarme.

## Zweck

Alarme richten sich nach dem Farbwechsel der Ampel. Von der früheren Logik („Wert hat sich um X geändert“) lebt nur noch der Alarm „Gewitter bzw. Starkregen beginnt früher oder später“. Trotzdem baut der Code weiter das volle alte Regelwerk auf und wirft fast alles weg. Das wird entfernt.

## Scope

- `src/services/deviation_alert_engine.py`: `_expanded_rules`, `_has_active_alert_metric`, `_select_detector`, `_filter_significant_changes` entfallen; eine kleine Funktion bildet nur noch die beiden Beginn-Regeln.
- `src/services/alert_preset.py`: Der #961-Backfill für Trips entfällt. Es bleibt eine einzige Ergänzung fehlender Stufen, die nur der Test-Alarm der Orts-Vergleiche einschaltet.
- `src/services/trip_alert.py`: ungenutzte Methoden entfallen (`_select_change_detector`, `_detect_all_changes`, `_filter_significant_changes`); die zwei wortgleichen Blöcke „Hat dieser Trip eine aktive Alarmquelle?“ werden eine Funktion mit denselben vier Bedingungen.
- `src/services/trip_alert_night.py`: Die Gewitter-Stufe wird direkt aus den Einstellungen gelesen.
- `api/routers/validator.py`, `internal/router/router.go`, `internal/handler/proxy.go`: Der reine Prüf-Endpunkt `detector-thresholds` (zeigt nur alte, wirkungslose Schwellen; kein Nutzer, keine Oberfläche) entfällt.
- `hubUebersichtModell.ts`: Regel bleibt gleich, nur der Verweis im Kommentar wird aktualisiert.

## Acceptance Criteria

- **AC-1:** Given ein Bestands-Trip mit `alert_on_changes=False` und ohne Ampel-Alarmquelle / When nach dem Abbau Werte auf Alarmfarbe springen / Then bekommt er weiterhin keinen Wetter-Alarm, beim Einzelaufruf und beim regelmäßigen Prüflauf über alle Trips
- **AC-2:** Given ein Trip mit `alert_on_changes=False` und mindestens einer aktiven Metrik mit „Alarm ab“ ungleich nie / When nach dem Abbau ein Wert auf Alarmfarbe springt / Then alarmiert er weiterhin, beim Einzelaufruf und beim regelmäßigen Prüflauf
- **AC-3:** Given ein Trip mit aktivem Gewitter bzw. Regen, für dessen Beginn-Alarm keine Stufe gespeichert ist / When sich der vorhergesagte Beginn um mindestens die Standard-Schwelle verschiebt / Then kommt der Beginn-Alarm wie bisher; bei Stufe „off“ oder abgewählter Metrik kommt keiner
- **AC-4:** Given die Kombinationen aus gespeicherten Stufen, Metrik-Auswahl und Ergänzungs-Schalter für Trip und Orts-Vergleich / When alte und neue Bildung der Beginn-Regeln verglichen werden / Then liefern beide dieselben Regeln mit denselben Schwellen und Stufen
- **AC-5:** Given Trips mit Gewitter-Stufe entspannt, standard, sensibel, off, ohne Stufe oder mit abgewähltem Gewitter / When die Nacht-Gewitter-Warnung ihre Schwelle bestimmt / Then warnt sie ab derselben Gewitterstärke wie vor dem Abbau
- **AC-6:** Given ein Orts-Vergleich mit und ohne gespeicherte Metrik-Auswahl und mit unvollständigen Stufen / When der Nutzer einen Test-Alarm auslöst / Then nennt dieser dieselben Größen in derselben Reihenfolge mit denselben Schwellen wie vor dem Abbau
- **AC-7:** Given der Code nach dem Abbau / When man nach `_has_active_alert_metric`, `_expanded_rules`, `_select_detector`, `_select_change_detector` und dem Endpunkt `detector-thresholds` sucht / Then gibt es im Produktivcode keinen Treffer mehr und der Endpunkt antwortet mit „nicht gefunden“

## Was darf sich nicht ändern

- Welche Trips und Orts-Vergleiche alarmieren, wann, mit welchem Text und auf welchen Kanälen.
- Gespeicherte Nutzerdaten: keine Migration, kein Schreiben, kein Feld entfällt.
- Anzeige „Wetter-Alarm aktiv“ in der Trip-Übersicht.
- Amtliche Warnungen, Radar-Alarme, Ruhezeiten und Sperrzeiten.

## Test Plan

- Kerntests über den echten Prüfweg (`check_and_send_alerts`, `check_all_trips`, `engine.evaluate`) für AC-1 bis AC-3 und AC-5.
- Vorher/Nachher-Vergleich gegen den Stand von `origin/main` für AC-4 und AC-6; feste Sollwerte daraus bleiben als Kerntest.
- Tests, die nur tote Regeln prüfen, werden auf den echten Prüfweg umgestellt oder mit Begründung gelöscht. Keine noch wirksame Zusicherung geht verloren.
- AC-7: Aufruf des Endpunkts liefert 404 (Python und Go); Suche im Produktivcode ohne Treffer.
- Frontend-Modelltest zu „Wetter-Alarm aktiv“ (`tripWetterAlarmAktiv`) für die beiden Trips aus AC-1 und AC-2, gleiches Ergebnis wie im Backend.
- Test-Alarm und Beginn-Alarm nach Auslieferung auf Staging geprüft.

## Definition of Done

- AC-1 bis AC-7 mit Tests belegt, alle CI-Prüfungen grün.
- Unabhängige Gegenprüfung mit gezielten Verfälschungen ohne offenen Befund.
- Schnittstellen-Doku (`docs/reference/api_contract.md`) nennt den entfernten Endpunkt nicht mehr.
- Auf Staging geprüft, live, Issue geschlossen.

## Alternative (verworfen)

Nur die Aufrufe entfernen und das alte Regelwerk stehen lassen: weniger Umbau, aber AC-20 verlangt den Abbau, und die toten Teile blieben Fehlerquelle. Keine frühere Architektur-Entscheidung (ADR) wird gekippt.
