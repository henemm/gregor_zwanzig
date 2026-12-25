# Adversary Dialog — alarm-folgetag-merker
Spec: docs/specs/fast/alarm_folgetag_merker.md
Datum: 2026-12-25

## Checkliste
- [x] **AC-1:** Given ein Trip nur mit Abend-Briefing, Alarm an Tag 1 um 18:30 hat den Merker geschrieben / When an Tag 2 um 08:00 die Nacht -4 °C beträgt / Then löst der Alarm für die Nacht aus.
- [x] **AC-2:** Given derselbe Ablauf mit Böen am Abschnitt Ziel / When an Tag 2 die Farbgrenze gegenüber dem Briefing-Wert überschritten wird / Then löst der Alarm für Böen aus.
- [x] **AC-3:** Given ein Alarm an Tag 2 gemeldet / When derselbe Wert am selben Etappentag erneut geprüft wird / Then bleibt der Alarm aus.
- [x] **AC-4:** Given ein Merker ohne stage_date mit reported_at am heutigen Ortstag / When der Lauf prüft / Then gilt der Merker; bei früherem Ortstag gilt er nicht.
- [x] **AC-5:** Given der Ortsvergleich-Alarm ohne Etappentag / When er prüft / Then ist sein Verhalten unverändert.

## Dialog

### Runde 1
**Adversary:** Lauf tests/tdd/test_3952_alarm_folgetag_merker.py und test_3945_alarm_nacht.py: alle grün (adversary-test-output.txt). Diff gelesen: tag wird von trip_alert (stage_date aus trip_local_today) über AlertEvaluationConfig und ampel_changes an _bezug gereicht; Ortsvergleich setzt stage_date nicht (None) und bleibt unverändert; sonstige Aufrufer von ampel_changes (deviation_alert_engine.py:277, 285) übergeben dieselbe Config. Frage: Wirken die Zusicherungen dort, wo der Nutzer sie erreicht?
**Implementierer:** (Beweis vom Adversary selbst erhoben.) Die Tests laufen über TripAlertService.check_all_trips mit echtem Briefing, also am Nutzerpfad.

### Runde 2
**Adversary:** Mutationen per Zeichenersetzung mit Sicherung (adversary-mutations.txt). Gefangen: M1 (stage_date der Config entfernt: 6 rot), M3 (None-Merkertag gilt nicht: AC-4 ohne Datum rot), M5 (tag nicht weitergereicht: 5 rot), sowie falscher stage_date im Merker (rot). Überlebt: M4 (zone ignoriert, UTC statt Ortszeit; Testzeit 18:30 liegt am selben UTC-Tag), M6 (stage_date im Merker ignoriert, Rückfall auf reported_at; im Test gleiches Datum), M7 (except auf KeyError verengt; ValueError/TypeError ungetestet), M8 (Tagesvergleich entfernt, Merker eines gesetzten Tages immer verworfen: AC-3 und AC-4 selber Tag bleiben trotzdem grün, die Entdopplung am selben Tag wird also nicht allein vom Merker-Tagesvergleich gehalten). Nach jedem Lauf wurde die Datei zurückgesetzt; zwischenzeitlich stapelten sich durch einen Skriptfehler (fehlende Sicherung) Mutationen, die Dateien wurden danach aus HEAD wiederhergestellt, git diff HEAD zeigt keine Abweichung in src.
**Implementierer:** (Beweis vom Adversary selbst erhoben.) Überlebende berühren die ACs nicht widersprüchlich; M8 und M4 sind Testlücken, keine Spec-Verletzung.

### Runde 3
**Adversary:** Nach drei ergänzten Tests (Commit 35a076643) M4, M6, M7, M8 erneut per Zeichenersetzung mit externer Sicherung geprüft (adversary-mutations-runde3.txt). Jetzt rot: M4 (zone ignoriert: test_altmerker_ortsdatum_zaehlt_in_der_zone), M7 (except verengt: test_altmerker_mit_unlesbarem_zeitstempel_gilt_wie_bisher), M8 (Tagesvergleich weg: test_merker_desselben_tages_ist_bezug und test_altmerker_ortsdatum_zaehlt_in_der_zone). Weiter überlebt M6 (stage_date im Merker ignoriert, Rückfall auf reported_at): wirkungsgleich, solange stage_date und Ortsdatum von reported_at übereinstimmen, was der Normalfall ist; nur als LOW-Restlücke geführt. Nach der Prüfung Dateien aus Sicherung wiederhergestellt, git diff HEAD für src leer.
**Implementierer:** (Beweis vom Adversary selbst erhoben, Herkunft: adversary-mutations-runde3.txt.) F001 und die Zonen- und Fehlerfall-Teile von F002 sind behoben; M6 bleibt als LOW.

### Runde 4
**Adversary:** Commit 05f2b2729 ergänzt test_stage_date_geht_dem_zeitstempel_vor; M6 (stage_date im Merker ignoriert) wird damit rot (vom Koordinator per Mutation nachgewiesen, Original wiederhergestellt, 12 Tests grün). Keine neue Mutation von mir; F002 damit vollständig behoben, keine Restlücke.
**Implementierer:** (Herkunft: Mutationsnachweis des Koordinators, nicht von mir erneut erhoben.) M4, M6, M7, M8 sind jetzt alle durch Tests gefangen.

## Findings und Confirmations

Confirmation: AC-1
Code reference: src/services/ampel_alarm.py:267
Evidence: _bezug verwirft Merker mit abweichendem Tag; M1 und M5 machen den AC-1-Test rot.  Status: CONFIRMED

Confirmation: AC-2
Code reference: src/services/ampel_alarm.py:337
Evidence: Böen-Fall am Abschnitt Ziel läuft über denselben Pfad; M1 und M5 machen ihn rot.  Status: CONFIRMED

Confirmation: AC-3
Code reference: src/services/trip_alert.py:1097
Evidence: Merker trägt stage_date, zweiter Lauf am selben Tag bleibt still; Test grün (Entdopplung siehe F001).  Status: CONFIRMED

Confirmation: AC-4
Code reference: src/services/ampel_alarm.py:250
Evidence: _merker_tag fällt auf reported_at im Ortsdatum zurück; Fälle selber Tag, Vortag und ohne beides sind getestet, M3 macht den dritten rot.  Status: CONFIRMED

Confirmation: AC-5
Code reference: src/services/ampel_alarm.py:267
Evidence: tag=None lässt den Merker gelten; Test ac5 prüft _bezug direkt mit altem stage_date.  Status: CONFIRMED

Finding:
  ID: F001
  Severity: LOW
  Category: edge_case
  Code reference: src/services/ampel_alarm.py:267
  Description: BEHOBEN in Runde 3 (Test test_merker_desselben_tages_ist_bezug fängt M8). Ursprünglich: Mutant M8 (Tagesvergleich entfernt, Merker bei gesetztem Tag immer verworfen) überlebt; AC-3 und AC-4 (selber Tag) bleiben grün, weil die Wiederholung offenbar anderweitig entdoppelt wird.
  Spec requirement: AC-3, AC-4 — Merker desselben Etappentags gilt weiter
  Conflict: Der Zweig "Merker gilt am selben Tag" ist im Test nicht an der Wirkstelle belegt.
  Remediation: Test, der _bezug direkt mit gleichem Tag aufruft und den Merker als Bezug erwartet.

Finding:
  ID: F002
  Severity: LOW
  Category: edge_case
  Code reference: src/services/ampel_alarm.py:256
  Description: VOLLSTÄNDIG BEHOBEN (M4, M7 in Runde 3, M6 in Runde 4 durch test_stage_date_geht_dem_zeitstempel_vor). Ursprünglich: Mutanten M4 (zone ignoriert), M6 (stage_date ignoriert), M7 (except verengt) überleben; kein Test mit Ortszeit nahe Mitternacht oder ungültigem reported_at.
  Spec requirement: AC-4 — Ortstag von reported_at in config.zone
  Conflict: Zeitzonen-Zusicherung ungeschützt.
  Remediation: Fall mit reported_at 23:30 UTC (Ortsdatum Folgetag) und Fall mit kaputtem reported_at.

## Herkunft der Vorbedingungen

- precondition_origins.default_lang: kein Sprachprofil konfiguriert

## Verdict

**VERIFIED**

## Geprüfte Dateien

- sha256:0a171115616752bfc2840b9d7f41e6349e3f1056883cf052f2c3dc79c9eff792  src/services/ampel_alarm.py
- sha256:177c6a0d2919c949998611b006ec1e40f5b278a4a57b0c019596d48f0f62a22b  src/services/trip_alert.py
- sha256:35fa9bd6d03ab1bb6ea7636c56cab94d752c3b911b1045ef67001dd2f18a32bc  tests/tdd/test_3952_alarm_folgetag_merker.py

## Geprüfte Dateien

- sha256:0a171115616752bfc2840b9d7f41e6349e3f1056883cf052f2c3dc79c9eff792  src/services/ampel_alarm.py
- sha256:177c6a0d2919c949998611b006ec1e40f5b278a4a57b0c019596d48f0f62a22b  src/services/trip_alert.py

## Prüfbasis

- base: 021e25371491b6efeaa4ea6774634baef3788747
- blob:c99c32be5b1b6ef8b0d7ecbf191e4c097e547d6b  src/services/ampel_alarm.py
- blob:63aa262a7f1d3374c2aa9511ed6d1048e5764e09  src/services/trip_alert.py
- fp:03451790cd7b3da9c2ce0bd93e8090ca95ac2737ee8dae364a69c1d45be5a7c8  src/services/ampel_alarm.py
- fp:d7f3680d3127e97810d210d1fba0047de599c8e7b919ca06681e1172e2912382  src/services/trip_alert.py

## Geprüfte Dateien

- sha256:0a171115616752bfc2840b9d7f41e6349e3f1056883cf052f2c3dc79c9eff792  src/services/ampel_alarm.py
- sha256:177c6a0d2919c949998611b006ec1e40f5b278a4a57b0c019596d48f0f62a22b  src/services/trip_alert.py

## Prüfbasis

- base: 021e25371491b6efeaa4ea6774634baef3788747
- blob:c99c32be5b1b6ef8b0d7ecbf191e4c097e547d6b  src/services/ampel_alarm.py
- blob:63aa262a7f1d3374c2aa9511ed6d1048e5764e09  src/services/trip_alert.py
- fp:03451790cd7b3da9c2ce0bd93e8090ca95ac2737ee8dae364a69c1d45be5a7c8  src/services/ampel_alarm.py
- fp:d7f3680d3127e97810d210d1fba0047de599c8e7b919ca06681e1172e2912382  src/services/trip_alert.py
