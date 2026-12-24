# Adversary Dialog — feat-3946-alt-alarmlogik-abbau
Spec: docs/specs/fast/feat-3946-alt-alarmlogik-abbau.md
Datum: 2026-12-24 01:43

## Checkliste
- [ ] **AC-1:** Given ein Bestands-Trip mit `alert_on_changes=False` und ohne Ampel-Alarmquelle / When nach dem Abbau Werte auf Alarmfarbe springen / Then bekommt er weiterhin keinen Wetter-Alarm, beim Einzelaufruf und beim regelmäßigen Prüflauf über alle Trips
- [ ] **AC-2:** Given ein Trip mit `alert_on_changes=False` und mindestens einer aktiven Metrik mit „Alarm ab“ ungleich nie / When nach dem Abbau ein Wert auf Alarmfarbe springt / Then alarmiert er weiterhin, beim Einzelaufruf und beim regelmäßigen Prüflauf
- [ ] **AC-3:** Given ein Trip mit aktivem Gewitter bzw. Regen, für dessen Beginn-Alarm keine Stufe gespeichert ist / When sich der vorhergesagte Beginn um mindestens die Standard-Schwelle verschiebt / Then kommt der Beginn-Alarm wie bisher; bei Stufe „off“ oder abgewählter Metrik kommt keiner
- [ ] **AC-4:** Given die Kombinationen aus gespeicherten Stufen, Metrik-Auswahl und Ergänzungs-Schalter für Trip und Orts-Vergleich / When alte und neue Bildung der Beginn-Regeln verglichen werden / Then liefern beide dieselben Regeln mit denselben Schwellen und Stufen
- [ ] **AC-5:** Given Trips mit Gewitter-Stufe entspannt, standard, sensibel, off, ohne Stufe oder mit abgewähltem Gewitter / When die Nacht-Gewitter-Warnung ihre Schwelle bestimmt / Then warnt sie ab derselben Gewitterstärke wie vor dem Abbau
- [ ] **AC-6:** Given ein Orts-Vergleich mit und ohne gespeicherte Metrik-Auswahl und mit unvollständigen Stufen / When der Nutzer einen Test-Alarm auslöst / Then nennt dieser dieselben Größen in derselben Reihenfolge mit denselben Schwellen wie vor dem Abbau
- [ ] **AC-7:** Given der Code nach dem Abbau / When man nach `_has_active_alert_metric`, `_expanded_rules`, `_select_detector`, `_select_change_detector` und dem Endpunkt `detector-thresholds` sucht / Then gibt es im Produktivcode keinen Treffer mehr und der Endpunkt antwortet mit „nicht gefunden“

## Dialog

### Runde 1
**Adversary:**
**Implementierer:**

### Runde 2
**Adversary:**
**Implementierer:**

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict
