---
entity_id: fix_3948_alarm_pruefer_hoehengrenzen
type: fast
created: 2026-12-26
status: draft
supersedes: []
---

# Mini-Spec: Alarm-Mail-Prüfer – Einheit und Etappenhöhe bei Nullgrad-/Schneefallgrenze (#3948)

**Issue #3948**, Gegenprüfung zu #3944 (Befund F007). Betroffen nur das Prüfwerkzeug
`.claude/hooks/deviation_alert_mail_validator.py`; kein Produktcode, keine Kundenwirkung.

## Ist

1. Die Zahlen-Regex der Kopfzeile (`_WERTE`) überspringt alles zwischen Zahl und Pfeil.
   Eine Mail mit „2,5 km → 2,3 km“ oder „2.500 °C → 2.300 °C“ statt „2.500 m → 2.300 m“
   besteht.
2. Im Trip gilt als Bezugshöhe der relativen Grenzen die höchste Stelle **jeder** Etappe
   (`_bezuege`); passt eine davon, besteht die Mail. Das Produkt rechnet dagegen mit der
   Etappe des Ortstags der Alarmprüfung (`trip_alert`: `get_stage_for_date(trip_local_today)`).
3. „Stufe `off`“ entfällt: alte Alarm-Stufen wirken seit #3960/#3964 weder im Alarm noch im
   Prüfer (Kommentar in #3948). Keine Änderung.

## Scope

Eine Datei Prüfwerkzeug (`.claude/hooks/deviation_alert_mail_validator.py`, ca. 20 Zeilen) plus neue Testdatei. Keine Produkt-, Schema- oder Berechtigungsänderung.

## Soll

- **Einheit:** Bei Nullgrad- und Schneefallgrenze muss die Kopfzeile beide Werte mit
  Einheit `m` tragen; jede andere Einheit ist ein Befund.
- **Etappe (Trip):** Der Prüfer nimmt aus der Einstellung nur die Etappe(n), deren Datum dem
  Ortstag der Mail entspricht (Datum der Mail, UTC-Tag; ab 21:00 UTC zusätzlich der Folgetag
  für Zonen östlich von UTC). Die Höhe einer anderen Etappe passt nicht mehr. Hat keine Etappe
  dieses Datum, bleibt es beim bisherigen Verhalten (alle Etappen), weil das Produkt dann gar
  nicht alarmiert und die Einstellung nichts Genaueres hergibt.
- Orte-Vergleich unverändert.

## Acceptance Criteria

- **AC-1:** Given eine echt erzeugte Trip-Alarm-Mail zu Nullgrad- oder Schneefallgrenze (DE und EN),
  When in der Kopfzeile die Einheit `m` durch `km` oder `°C` ersetzt wird, Then meldet
  `validate_message` einen Befund zur Einheit (Exit rot); die unverfälschte Mail besteht weiter.
- **AC-2:** Given eine Trip-Einstellung mit zwei Etappen (heutige 2.400 m, morgige 4.500 m) und eine Mail,
  deren Farbpaar nur zur Höhe der morgigen Etappe passt, When der Prüfer läuft, Then meldet er
  die Kopfzeilen-Ampel als falsch; zur heutigen Etappe passende Mails bestehen weiter.
- **AC-3:** Given eine Einstellung, in der keine Etappe das Datum der Mail trägt, When der Prüfer läuft,
  Then verhält er sich wie bisher (jede Etappenhöhe darf passen), damit bestehende Prüfläufe ohne
  Etappendatum nicht kippen.
- **AC-4:** Given die bestehenden Prüfer-Tests zu Alarm-Mails (#3944, #3954, Validator-Test),
  When sie nach der Änderung laufen, Then bleiben sie grün.

## Definition of Done

Neue Tests erst rot, dann grün; bestehende Prüfer-Tests grün; Mutations-Gegenprobe (Einheit-Prüfung bzw. Etappenfilter entfernen → Test rot).

## Test Plan

Siehe „Tests“ unten: je AC ein Test mit echter Mail aus dem Produktpfad, verfälscht per String-Ersetzung; AC-3 mit Etappen ohne passendes Datum.

## Nicht dabei

„Stufe off“ (entfallen, siehe oben); Beginn-Alarme im Prüfer (eigener Befund in #3948-Kommentaren,
gesondert zu führen); Orte-Vergleich.

## Tests

`tests/tdd/test_3948_alarm_pruefer_hoehengrenzen.py`: Rig und echte Mail aus
`tests/tdd/test_3944_alarm_hoehengrenzen.py`, Verfälschung per String-Ersetzung.
