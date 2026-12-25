# Adversary Dialog — fix-3918-ausblick-utc-west
Spec: docs/specs/fast/fix-3918-ausblick-utc-west.md
Datum: 2026-12-25 22:05

## Checkliste
- [x] **AC-1:** Given eine Etappe in UTC−7 (z. B. America/Denver), Ankunft 20 Uhr Ortszeit, die Zeitreihe enthält am Folgetag um 12 Uhr Ortszeit ein Gewitter (thunder_level HIGH) und am Etappentag keines, When `trend_zeile` die Ausblickzeile baut, Then enthält `hourly_thunder` keine Stunde mit Gewitterwert und die Gewitter-Zelle meldet für den Etappentag kein Gewitter. — Beleg: Wirkort: `trend_zeile` ist der echte Aufrufpfad der Tests
- [x] **AC-2:** Given dieselbe Etappe in UTC−7 mit Regen 5 mm am Ortsvortag um 18 Uhr und trockenem Etappentag, When `trend_zeile` die Ausblickzeile baut, Then enthält `hourly_precip` für 18 Uhr keinen Wert größer 0 aus dem Vortag. — Beleg: Wirkort: `trend_zeile` ist der echte Aufrufpfad der Tests
- [x] **AC-3:** Given eine Etappe in Europe/Vienna (östlich von UTC) mit identischer Zeitreihe vor und nach dem Fix, When `trend_zeile` die Ausblickzeile baut, Then sind alle Felder der Zeile wertgleich zum Stand vor dem Fix. — Beleg: Wirkort: `trend_zeile` ist der echte Aufrufpfad der Tests
- [x] **AC-4:** Given ein Gewitter am Etappentag selbst um 15 Uhr Ortszeit in UTC−7, When `trend_zeile` die Ausblickzeile baut, Then bleibt das Gewitter um 15 Uhr in `hourly_thunder` erhalten (Filter entfernt nur fremde Ortstage). — Beleg: Wirkort: `trend_zeile` ist der echte Aufrufpfad der Tests
- [ ] **AC-5 (nachgelagert):** Given der Fix ist auf Staging, When ein Trip-Briefing für einen Trip in einer Zone westlich von UTC zugestellt wird, Then meldet die Ausblickzeile nur Stunden des Etappentags und `briefing_mail_validator.py` endet mit Exit 0 (nachgelagert). — NACHGELAGERT

## Dialog

### Runde 1
**Adversary:** Testlauf tests/tdd/test_3918_ausblick_utc_west.py: 4 passed; Nachbarsuiten (3908, 3762, 2799_s7b2e, 3091, thunder_origin_preview, profil_ampel_kette) plus 3918: 185 passed. Codestelle src/services/trip_report_scheduler.py `_nur_etappentag` (Zeile 433) und Aufruf in `trend_zeile` (Zeile 468). Mutationen (String-Ersetzung, Sicherungskopie im Scratchpad, bytecode-frei wiederholt): (a) Filter entfernt -> AC-1 und AC-2 rot; (b) UTC-Datum statt Ortsdatum -> AC-2 und AC-4 rot; (b2) Bezugstag UTC statt tz -> AC-2/AC-4 rot; (d) `>=` statt `==` -> AC-1 rot; (e) `<=` statt `==` -> AC-2 rot. (c) Bezugstag vom letzten Segment bzw. end_time statt start_time des ersten: 4 passed, KEIN Test rot. (f) fail-soft `getattr` durch direkten Zugriff `seg_weather[0].segment.start_time` ersetzt: 4 passed, KEIN Test rot. Randfaelle per Sonde: ohne .segment 48/48 Punkte (ungefiltert, ok); leere seg_weather 48/48 (ok); naive Zeitstempel als UTC behandelt, identisch zu aware (ok); Start 20 Uhr Ortszeit: 24 Punkte des Ortstags 15.01. 00-23 Uhr, Folgetag entfaellt (Spec: Ende an Ortsmitternacht, ok). Original nach jeder Mutation per diff identisch wiederhergestellt, git diff --stat src leer.
**Implementierer:** (offen, Findings F001/F002 unten)

### Runde 2
**Adversary:** Wirkort: `trend_zeile` ist der echte Aufrufpfad der Tests (kein Mock, SegmentWeatherData konstruiert); die Wirkung auf die Zeile (hourly_thunder, hourly_precip, Gewitter-Zelle) wird am Ergebnis geprueft, nicht nur an der Hilfsfunktion. AC-3 Wien: Referenz ist build_outlook_row ungefiltert, wertgleich geprueft. Nachweis-Luecken: F001 Bezugstag-Quelle (Beginn erstes vs. Ende letztes Segment) ist mit Ein-Segment-Etappen am selben Ortstag nicht unterscheidbar, Mutation ueberlebt; F002 fail-soft-Zweig (Segment ohne start_time, leere Liste) hat keinen Test. Beide Luecken sind Testschwaechen, Produktionscode verhaelt sich nach Sonde spec-konform. AC-5 ist nachgelagert (Staging, briefing_mail_validator), hier nicht beweisbar.
**Implementierer:** (offen)

### Runde 3 (Nachpruefung F001/F002)
**Adversary:** Nach Ergaenzung von 4 Tests: 8 passed. Mutation (c) letztes Segment/end_time -> test_f001_zwei_segmente_ueber_ortsmitternacht_bezug_ist_erster_beginn rot; (c2) end_time des ersten Segments -> derselbe Test rot; fail-soft durch direkten Zugriff -> test_f002_ohne_segment_bleibt_reihe_ungefiltert rot; leere Liste ungeschuetzt -> test_f002_leere_segmentliste_kein_fehler rot. Original per diff identisch, git diff --stat -- src leer. F001 und F002 behoben.
**Implementierer:** Tests ergaenzt, App-Code unveraendert.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict
**VERIFIED** - AC-1 bis AC-4 bewiesen, F001/F002 in Runde 3 geschlossen (Mutationen rot), AC-5 nachgelagert.

## Code-Referenzen

Code reference: src/services/trip_report_scheduler.py:433 (`_nur_etappentag`, Filter auf Ortstag des Etappenbeginns)
Code reference: src/services/trip_report_scheduler.py:468 (Aufruf in `trend_zeile`)

## Geprüfte Dateien

- sha256:b04855a30e02d5e61b07b70f6e35d75c554f3abc9b0238e12c2c0a6fac443f47  src/services/trip_report_scheduler.py

## Prüfbasis

- base: 6529b7417f11489ad3b99a04dcd1eeaa3f77a600
- blob:5928dbf2301a4eaddb32d84b1fd72b3183a8abe4  src/services/trip_report_scheduler.py
- fp:19a3d7191a0c02040e8bf0ba3ca42604a7873e9b09dcc3acbb9469cc96e9e0fb  src/services/trip_report_scheduler.py

## Geprüfte Dateien

- sha256:b04855a30e02d5e61b07b70f6e35d75c554f3abc9b0238e12c2c0a6fac443f47  src/services/trip_report_scheduler.py

## Prüfbasis

- base: 6529b7417f11489ad3b99a04dcd1eeaa3f77a600
- blob:5928dbf2301a4eaddb32d84b1fd72b3183a8abe4  src/services/trip_report_scheduler.py
- fp:19a3d7191a0c02040e8bf0ba3ca42604a7873e9b09dcc3acbb9469cc96e9e0fb  src/services/trip_report_scheduler.py

## Geprüfte Dateien

- sha256:b04855a30e02d5e61b07b70f6e35d75c554f3abc9b0238e12c2c0a6fac443f47  src/services/trip_report_scheduler.py

## Prüfbasis

- base: 5bded1dbd8b35437a76440ae4a7b6e1e44e94e0e
- blob:5928dbf2301a4eaddb32d84b1fd72b3183a8abe4  src/services/trip_report_scheduler.py
- fp:19a3d7191a0c02040e8bf0ba3ca42604a7873e9b09dcc3acbb9469cc96e9e0fb  src/services/trip_report_scheduler.py
