# Adversary Dialog — feat-3946-alt-alarmlogik-abbau
Spec: docs/specs/fast/feat-3946-alt-alarmlogik-abbau.md
Datum: 2026-12-24 01:43

## Checkliste
- [x] **AC-1:** Given ein Bestands-Trip mit `alert_on_changes=False` und ohne Ampel-Alarmquelle / When nach dem Abbau Werte auf Alarmfarbe springen / Then bekommt er weiterhin keinen Wetter-Alarm, beim Einzelaufruf und beim regelmäßigen Prüflauf über alle Trips
- [x] **AC-2:** Given ein Trip mit `alert_on_changes=False` und mindestens einer aktiven Metrik mit „Alarm ab“ ungleich nie / When nach dem Abbau ein Wert auf Alarmfarbe springt / Then alarmiert er weiterhin, beim Einzelaufruf und beim regelmäßigen Prüflauf
- [x] **AC-3:** Given ein Trip mit aktivem Gewitter bzw. Regen, für dessen Beginn-Alarm keine Stufe gespeichert ist / When sich der vorhergesagte Beginn um mindestens die Standard-Schwelle verschiebt / Then kommt der Beginn-Alarm wie bisher; bei Stufe „off“ oder abgewählter Metrik kommt keiner
- [x] **AC-4:** Given die Kombinationen aus gespeicherten Stufen, Metrik-Auswahl und Ergänzungs-Schalter für Trip und Orts-Vergleich / When alte und neue Bildung der Beginn-Regeln verglichen werden / Then liefern beide dieselben Regeln mit denselben Schwellen und Stufen
- [x] **AC-5:** Given Trips mit Gewitter-Stufe entspannt, standard, sensibel, off, ohne Stufe oder mit abgewähltem Gewitter / When die Nacht-Gewitter-Warnung ihre Schwelle bestimmt / Then warnt sie ab derselben Gewitterstärke wie vor dem Abbau
- [x] **AC-6:** Given ein Orts-Vergleich mit und ohne gespeicherte Metrik-Auswahl und mit unvollständigen Stufen / When der Nutzer einen Test-Alarm auslöst / Then nennt dieser dieselben Größen in derselben Reihenfolge mit denselben Schwellen wie vor dem Abbau
- [x] **AC-7:** Given der Code nach dem Abbau / When man nach `_has_active_alert_metric`, `_expanded_rules`, `_select_detector`, `_select_change_detector` und dem Endpunkt `detector-thresholds` sucht / Then gibt es im Produktivcode keinen Treffer mehr und der Endpunkt antwortet mit „nicht gefunden“

AC-1 und AC-2 waren nach Runde 2 offen (F001) und sind mit der Nachprüfung (Commit 380ef23e2) abgehakt.

## Dialog

### Runde 1
**Adversary:** Prüfung je AC mit eigenem Beweis.

Eigener Vergleich alt (Basis 39bf2d41a, per `git archive` in den Scratch-Ordner) gegen neu, eigenes Skript mit Zufallskombinationen (nicht das Artefakt des Implementierers):
Beginn-Regeln als fertiger Detektor-Zustand 60000 (25 verschiedene), Nacht-Schwelle 60000, `expand_per_metric_levels` 34606 (10130 verschiedene), Test-Alarm Vergleich 20000 (4069 verschiedene). 0 Abweichungen, 0 Ausnahmen.

Testlauf (`adversary-test-output.txt`): 510 bestanden, Go `internal/router` und `internal/handler` ok. Frontend-Modelltest nicht ausgeführt (nur Node 18 vorhanden; im Diff nur Kommentare).

Confirmation:
  AC: AC-1 / AC-2 (Verhalten)
  Code reference: src/services/trip_alert.py:258
  Evidence: dieselben vier Bedingungen wie die beiden alten Blöcke; Aufrufer Zeile 742 (Einzelaufruf) und 1233 (Prüflauf). Eigene Probe mit abgeschaltetem amtlichem Schalter: alle Quellen alarmieren, "keine" nicht.
  Status: CONFIRMED (Verhalten), Testabdeckung siehe F001

Confirmation:
  AC: AC-3
  Code reference: src/services/deviation_alert_engine.py:38
  Evidence: `beginn_regeln`; Leer-Guard Zeile 49, Ergänzung Zeile 52-55; Aufruf in `evaluate` Zeile 280. 0 Abweichungen im Vergleich.
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: src/services/deviation_alert_engine.py:52
  Evidence: 60000 Kombinationen inklusive Reihenfolge, Schwellen, Stufen identisch.
  Status: CONFIRMED

Confirmation:
  AC: AC-5
  Code reference: src/services/trip_alert_night.py:57
  Evidence: Stufe direkt aus den Einstellungen, Aktiv-Prüfung Zeile 63; 60000 Kombinationen gleich.
  Status: CONFIRMED

Confirmation:
  AC: AC-6
  Code reference: src/services/alert_preset.py:307
  Evidence: Ergänzung nur mit Schalter; einziger Aufrufer `alert_test_service.py:146` setzt ihn. 20000 Test-Alarm-Kombinationen identisch.
  Status: CONFIRMED

Confirmation:
  AC: AC-7
  Code reference: internal/router/router.go:355
  Evidence: Route entfernt; `git grep` ohne Treffer im Produktivcode; Go-Test (frisch, -count=1) und Python-404-Test grün.
  Status: CONFIRMED

Confirmation:
  AC: AC-7 (Python/Go-Reste)
  Code reference: api/routers/validator.py:113
  Evidence: nur noch format-metric und die Vorschau-Endpunkte; Import von TripAlertService entfernt.
  Status: CONFIRMED

Confirmation:
  AC: AC-7 (Proxy)
  Code reference: internal/handler/proxy.go:365
  Evidence: DetectorThresholdsProxyHandler entfernt, Nachbar-Handler unverändert.
  Status: CONFIRMED

Nebenstellen ohne Logikänderung geprüft:
Code reference: src/services/compare_alert.py:131 (Schalter gesetzt, nur Kommentar entfernt)
Code reference: src/services/point_weather.py:81 (Default False, nur Kommentar)
Code reference: src/app/models.py:850 (nur Kommentar)
Code reference: frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts:181 (Regel unverändert, Kommentar Zeile 176)

**Implementierer:** (keine Antwort in dieser Runde)

### Runde 2
**Adversary:** Nachhaken an den schwächsten Stellen: Mutations-Gegenprobe und Randfälle (siehe Tabelle). Vier Mutationen überlebten die Tests; drei davon sind nicht gleichwertig (F001 bis F003), eine ist gleichwertig (C10). P2 überlebte die engere Testmenge, wird aber von `test_onset_shift_alert.py` gefangen. P8 überlebte, ist gleichwertig (gesetzte Größen belegen ihre Felder selbst, die Vollkollisions-Prüfung greift).

Finding:
  ID: F001
  Severity: HIGH
  Category: spec_violation
  Code reference: src/services/trip_alert.py:1233
  Description: Mutation "im Prüflauf gilt nie eine aktive Alarmquelle" (`not trip_alarmquelle_aktiv(trip)` durch `True`) lässt alle Tests grün. `test_ac1_ac2_prueflauf` (Stand Runde 2; heute tests/tdd/test_3946_alt_alarmlogik_abbau.py:85) erreicht die Zusicherung nie: die Trip-Fixtur lässt den Briefing-Schalter für amtliche Warnungen an, dadurch ist `official_trigger_possible` immer True.
  Spec requirement: AC-1, AC-2 ("beim Einzelaufruf und beim regelmäßigen Prüflauf")
  Conflict: Mit `official_alerts_enabled=False` und abgeschaltetem Alarm-Schalter verliert jeder Trip mit `alert_on_changes=False` unter der Mutation seinen Alarm (Probe: ampel, stufen, preset, regel von 1 auf 0 Alarme).
  Remediation: in `_nur()` bzw. im Prüflauf-Test zusätzlich `trip.official_alerts_enabled = False` setzen (`trip.official_alert_triggers_enabled = False` ist schon gesetzt). Probe damit: Original grün, Mutation rot.

Finding:
  ID: F002
  Severity: MEDIUM
  Category: edge_case
  Code reference: src/services/deviation_alert_engine.py:282
  Description: Mutation "Melde-Gedächtnis für Beginn-Alarme umgangen" (`+ beginn` statt `+ self._filter_against_alert_state(beginn, alert_state)`) lässt auch die erweiterte Testmenge grün. Unter der Mutation käme derselbe Beginn-Alarm bei jedem Lauf erneut.
  Spec requirement: "Was darf sich nicht ändern": welche Trips alarmieren und wann
  Conflict: kein Fehler im Code, aber unbewachte Zusicherung an der umgebauten Stelle (Lücke vermutlich schon vor dem Abbau).
  Remediation: Test: `evaluate` mit `alert_state`, das die verschobene Beginnzeit bereits als gemeldet führt, erwartet keine Meldung.

Finding:
  ID: F003
  Severity: LOW
  Category: edge_case
  Code reference: src/services/alert_preset.py:320
  Description: Mutation `blocked = set()` statt `set(explicitly_disabled)` lässt alle Tests grün. Nicht gleichwertig: Auswahl `["temp_max_c"]` mit Teil-Stufen `{"wind_gust": "standard"}` nennt der Test-Alarm dann `temp_min_c` statt `temp_max_c`.
  Spec requirement: AC-6 ("mit unvollständigen Stufen ... dieselben Größen")
  Conflict: kein Fehler im Code, aber der Fall fehlt in den festen Sollwerten.
  Remediation: diesen Fall in `test_ac6_test_alarm_feste_sollwerte` aufnehmen.

Finding:
  ID: F004
  Severity: LOW
  Category: anti_pattern
  Code reference: tests/tdd/test_compare_alert_metric_gating.py:7
  Description: Docstring nannte noch `DeviationAlertEngine._select_detector()` (Stand Runde 2; Zeile 7 ff. ist heute neu gefasst).
  Spec requirement: AC-7 (nur Produktivcode, daher kein AC-Verstoß)
  Conflict: veralteter Verweis in lebendem Test.
  Remediation: Verweis nachziehen.

Gelöschte Tests: keine verlorene wirksame Zusicherung gefunden. MINOR-Durchreichung (#638) und Zuordnung der Abschnitte: neuer Test Zeile 203. Scharfstellen aus dem Reiter Wetter: AC-3-Tests (Mutationen E6, E9, E12 werden gefangen). Verbleibende Erwähnungen in ADR-0021/0077 und in der Vorher-Spalte von api_contract.md sind historisch.

**Implementierer:** (offen)

### Nachprüfung
**Adversary:** Unabhängig geprüft an Commit 380ef23e2 (nur zwei Testdateien). Je Mutation ein eigener Lauf von `test_3946_alt_alarmlogik_abbau.py`, String-Ersetzung mit externer Kopie, danach byte-identisch zurückgespielt.

| Befund | Mutation | Rot, und warum | Status |
|---|---|---|---|
| F001 | C9 | `test_ac1_ac2_prueflauf` für ampel, stufen, preset, regel: keine Mail | BEHOBEN |
| F002 | E13 | `test_ac3_bereits_gemeldeter_beginn_wird_nicht_wiederholt[9-False]`: Beginn erneut gemeldet | BEHOBEN |
| F003 | P6 | `test_ac6_test_alarm_feste_sollwerte[auswahl4]`: `temp_min_c` statt `temp_max_c` | BEHOBEN |
| F004 | keine | Docstring gegen den Code geprüft, siehe unten | BEHOBEN |

Gegenprobe wegen geänderter Fixtur `_nur()`: C7 macht 8 Fälle rot (Einzelaufruf und Prüflauf, aktive Quellen), C8 macht 3 Fälle rot (Einzelaufruf keine, preset_aus, regel_aus). Im Prüflauf fangen die Negativfälle C8 nicht mehr, weil solche Trips jetzt schon vor der inneren Prüfung ausscheiden; die innere Prüfung ist derselbe Code und über den Einzelaufruf bewacht. Keine Zusicherung geschwächt.

Confirmation:
  AC: AC-1 / AC-2 (Prüflauf)
  Code reference: tests/tdd/test_3946_alt_alarmlogik_abbau.py:47
  Evidence: amtlicher Briefing-Schalter aus; der Prüflauf (Zeile 85) erreicht damit die Bedingung in `trip_alert.py:1233`.
  Status: CONFIRMED

Docstring F004: `vergleich_alarm_groessen()` (compare_alert.py:119) liefert `display_config`, `_build_eval_config` übernimmt es (Zeile 996), `ampel_changes` filtert über `alarmfaehige_felder` (ampel_alarm.py:301), dazu `beginn_regeln`. Sachlich richtig.

Gezielter Lauf auf unverändertem Stand: 514 bestanden, Go `internal/router` und `internal/handler` ok (`adversary-test-output.txt`). `git diff --stat -- src tests` leer.

**Implementierer:** Nachbesserung in Commit 380ef23e2.

## Mutationstabelle

| ID | Mutation | Ergebnis |
|---|---|---|
| E1-E12 | `beginn_regeln`: Guard, gespeicherte Stufen, Ergänzungs-Bedingung (3 Varianten), Default-Stufe (2), Aktiv-Filter, Starkregen, Reihenfolge, Aufruf entfernt | alle gefangen |
| E13 | Melde-Gedächtnis für Beginn umgangen | Runde 2 überlebt (F002), Nachprüfung gefangen |
| P1, P2 | Stufe an Beginn- bzw. Gewitter-Regel | gefangen (P2 nur durch test_onset_shift_alert.py) |
| P3-P5, P7, P9-P13, P15 | Ergänzungs-Schalter, Aktiv-Prüfung, Vollkollision, Feld-Sperre, Reihenfolge, Opt-out, Abwahl-Filter | gefangen |
| P6 | explizit abgewählte Felder nicht gesperrt | Runde 2 überlebt (F003), Nachprüfung gefangen |
| P8 | gesetzte Größen nicht übersprungen | überlebt, gleichwertig |
| C1-C6 | jede der vier Bedingungen, "deaktiviert", ausgeschaltete Regel | gefangen |
| C7, C8 | Einzelaufruf nie / immer aktiv | gefangen |
| C9 | Prüflauf nie aktiv | Runde 2 überlebt (F001), Nachprüfung gefangen |
| C10 | Prüflauf immer aktiv | überlebt, für Alarme gleichwertig (innere Prüfung Zeile 742 greift; nur zusätzlicher Abruf) |
| N1-N3 | Gewitter-Stufe ignoriert, Aktiv-Prüfung weg, Rückfall sensibel | gefangen |
| T1, T2 | Ergänzungs-Schalter beim Test-Alarm / Vergleichsalarm | gefangen |

Alle Mutationen per String-Ersetzung mit externer Kopie zurückgespielt. Ein Zeitlimit brach einen Lauf mit angewandter P2 ab; die Datei wurde aus der Kopie wiederhergestellt und per `cmp` geprüft. Endstand: `git diff --stat` ohne Quell- und Testdateien (geändert ist nur dieses Protokoll).

## Herkunft der Vorbedingungen

| Vorbedingung im Test | Produktiver Weg | Bedingung davor | Test für diesen Weg |
|---|---|---|---|
| `alert_on_changes=False` | Trip-Einstellungen, `loader.py` | keine | AC-1/AC-2 |
| `alert_preset`, `metric_alert_levels`, `alert_rules`, `ampel` | Editor bzw. Bestandsdaten | keine | AC-1/AC-2 |
| `official_alert_triggers_enabled=False` | Bestandsfeld | wirkt nur zusammen mit `official_alerts_enabled=False` | AC-1/AC-2 Prüflauf (seit 380ef23e2) |
| `alert_state` mit gemeldetem Beginn | `AlertStateService` nach Versand | vorheriger Alarm | `test_ac3_bereits_gemeldeter_beginn_wird_nicht_wiederholt` |
| `display_config=None` mit Ergänzungs-Schalter | Orts-Vergleich ohne Metrik-Auswahl | nur Vergleich | AC-3/AC-4 |

## Verdict

**VERIFIED** (nach Nachprüfung; das BROKEN aus Runde 2 ist damit abgelöst). F001 bis F004 behoben, alle nicht gleichwertigen Mutationen werden gefangen, P8 und C10 sind gleichwertig. Am Produktivcode wurde kein Verhaltensunterschied gefunden.

Nicht geprüft: Frontend-Modelltest, Staging (Test-Alarm, Beginn-Alarm), Volllauf, Live-Versand.

## Geprüfte Dateien

- sha256:12ad1a26e6789f299987f0bcfd8b92d997473cec738efdef4486848ef5a2e47f  api/routers/validator.py
- sha256:7448bfb2e1f25d18048c9b9c7c3dbb02071b87f69661b997d415cd5bfb3e41e8  frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts
- sha256:24568bfca461e74ec6e4d39648bc23018e35082806b52047c20318043a57471e  internal/handler/proxy.go
- sha256:84407af8b831f4525d3c557e56ef3cbfeb7a8da37b659fd17a4126c563996772  internal/router/router.go
- sha256:a7786abe0f8d3f8ed3178018c9ecb99e8f251ae161793144ed4e489da2fb07b3  src/app/models.py
- sha256:fe2f9681480e78be067186c076df6e64cefe4e85bc3dbe40722a35fcc5f8fe12  src/services/alert_preset.py
- sha256:3018b7f3463b1da89b3866072676d6a28b19df5dd8e86ab2015ded19ec6cec09  src/services/compare_alert.py
- sha256:a563833eaf281eefe0bcd672d2f1405492816968a7b0dc8fce993b22e8074bcd  src/services/deviation_alert_engine.py
- sha256:316fcc375ad8dce2f761aed3da18da1825166a90f56e97bc540ca46653855f7b  src/services/point_weather.py
- sha256:abcb79f56511975d886ba193f1acdab7f7f7363aa934ef54ec3e63aa959b9fd6  src/services/trip_alert.py
- sha256:9bb15b6819c6aa355f9882f1c4d02210af5d5c9d5504c95ae55efec391057710  src/services/trip_alert_night.py
- sha256:a40a2e706d8e1da903bc2786041efffd10ec4f8b5d30c36074e025e77f9354b0  tests/tdd/test_3946_alt_alarmlogik_abbau.py
- sha256:e96222110694ca642a75be96188ba16f33a20f7b932d0a9b174e4062153fab96  tests/tdd/test_compare_alert_metric_gating.py

## Prüfbasis

- base: 39bf2d41ad60c4703ac307f2491b2a9e48d53837
- blob:3a85a281e3947dc01939dd333a9760f9a8abda8c  api/routers/validator.py
- blob:9b8e8676fe70ba8526eae8497a9a4fffee1e91df  frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts
- blob:b618a9f7828a14fec034c45ae668366c38142049  internal/handler/proxy.go
- blob:e27b54a9d99c05110b85624871270230b4ca78ba  internal/router/router.go
- blob:708a67ee2dc9fb48503728c9400faac52c422d84  src/app/models.py
- blob:f1712f8884be4dcce7f4b8944f9468072b69afd7  src/services/alert_preset.py
- blob:9f365b3dfbff87f7d2ed2309a8c375f9f974dbbf  src/services/compare_alert.py
- blob:357b4c60944147bf1fe459b99b3af766f2304e28  src/services/deviation_alert_engine.py
- blob:1e62a0f081a2b5c779626f2534e44d8805cdf78e  src/services/point_weather.py
- blob:32cf19d6b8016fc037ed8aae73116b5aa63d2451  src/services/trip_alert.py
- blob:4c4c283b0a8e2599ba39b4e99ec203c43467bda4  src/services/trip_alert_night.py
- blob:d3cadb95ac11a8d34f18fdfe1c7e3ece50661b26  tests/tdd/test_3946_alt_alarmlogik_abbau.py
- blob:0e6838e22f3f53506515858b01ae9a714c4acedf  tests/tdd/test_compare_alert_metric_gating.py
- fp:85345fe169da2515b4e006f06b0af174b01d894e68ead7c0263121c75e5c56fe  api/routers/validator.py
- fp:4827969aede7b27563d8f51c5c583566caf7b3c2df6fc3e50763df04b3ca52e9  frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts
- fp:231bc869e9b206a15267309c04d1d246e09d459a65b6bb2f69106c5fc26d3a83  internal/handler/proxy.go
- fp:50582abfc6131367d50bd2b97d422392a0f54f99b8e9e8e63e33f6ba9a7966b8  internal/router/router.go
- fp:fc12ba1580a57fcc686ee3118eaa9401934101cfdfe2896b6367cf3c88df11b7  src/app/models.py
- fp:5f7325476706e262cddcbc555818d6e25d00b5be3104cd2a922e9e2fe02f1b4a  src/services/alert_preset.py
- fp:5a2e9ab1a266c7a1c74a119f3bf11b5df910b4fd3271ff3a8c53998e7a4bec46  src/services/compare_alert.py
- fp:65aad0ce3a88f74f159cc81b40ecb5d124c3e0cb6c2f14497f184b6991bc938d  src/services/deviation_alert_engine.py
- fp:a368dbb2494601f15a00907bb154787daaad1ae6d9be2f136fdd7ce8ef4cf2d3  src/services/point_weather.py
- fp:3b391d8dea6787b9959836be8d82e512dd895e605f3f81467a961c7898911173  src/services/trip_alert.py
- fp:7d051fc2d967315d5d060a305a33fc8e5d3cb865da8b182ab14c27d16d6a9334  src/services/trip_alert_night.py
- fp:29261cfaebb0eff05f8d9681eb1903c4bb0242fbdbcea82ba32ef4d7cd61efa3  tests/tdd/test_3946_alt_alarmlogik_abbau.py
- fp:58ad8950bb20f65f40af64e744e2e75d5ca60099df107937390eba7f544df1b7  tests/tdd/test_compare_alert_metric_gating.py

## Geprüfte Dateien

- sha256:12ad1a26e6789f299987f0bcfd8b92d997473cec738efdef4486848ef5a2e47f  api/routers/validator.py
- sha256:7448bfb2e1f25d18048c9b9c7c3dbb02071b87f69661b997d415cd5bfb3e41e8  frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts
- sha256:24568bfca461e74ec6e4d39648bc23018e35082806b52047c20318043a57471e  internal/handler/proxy.go
- sha256:84407af8b831f4525d3c557e56ef3cbfeb7a8da37b659fd17a4126c563996772  internal/router/router.go
- sha256:a7786abe0f8d3f8ed3178018c9ecb99e8f251ae161793144ed4e489da2fb07b3  src/app/models.py
- sha256:fe2f9681480e78be067186c076df6e64cefe4e85bc3dbe40722a35fcc5f8fe12  src/services/alert_preset.py
- sha256:3018b7f3463b1da89b3866072676d6a28b19df5dd8e86ab2015ded19ec6cec09  src/services/compare_alert.py
- sha256:a563833eaf281eefe0bcd672d2f1405492816968a7b0dc8fce993b22e8074bcd  src/services/deviation_alert_engine.py
- sha256:316fcc375ad8dce2f761aed3da18da1825166a90f56e97bc540ca46653855f7b  src/services/point_weather.py
- sha256:abcb79f56511975d886ba193f1acdab7f7f7363aa934ef54ec3e63aa959b9fd6  src/services/trip_alert.py
- sha256:9bb15b6819c6aa355f9882f1c4d02210af5d5c9d5504c95ae55efec391057710  src/services/trip_alert_night.py
- sha256:a40a2e706d8e1da903bc2786041efffd10ec4f8b5d30c36074e025e77f9354b0  tests/tdd/test_3946_alt_alarmlogik_abbau.py
- sha256:e96222110694ca642a75be96188ba16f33a20f7b932d0a9b174e4062153fab96  tests/tdd/test_compare_alert_metric_gating.py

## Prüfbasis

- base: 39bf2d41ad60c4703ac307f2491b2a9e48d53837
- blob:3a85a281e3947dc01939dd333a9760f9a8abda8c  api/routers/validator.py
- blob:9b8e8676fe70ba8526eae8497a9a4fffee1e91df  frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts
- blob:b618a9f7828a14fec034c45ae668366c38142049  internal/handler/proxy.go
- blob:e27b54a9d99c05110b85624871270230b4ca78ba  internal/router/router.go
- blob:708a67ee2dc9fb48503728c9400faac52c422d84  src/app/models.py
- blob:f1712f8884be4dcce7f4b8944f9468072b69afd7  src/services/alert_preset.py
- blob:9f365b3dfbff87f7d2ed2309a8c375f9f974dbbf  src/services/compare_alert.py
- blob:357b4c60944147bf1fe459b99b3af766f2304e28  src/services/deviation_alert_engine.py
- blob:1e62a0f081a2b5c779626f2534e44d8805cdf78e  src/services/point_weather.py
- blob:32cf19d6b8016fc037ed8aae73116b5aa63d2451  src/services/trip_alert.py
- blob:4c4c283b0a8e2599ba39b4e99ec203c43467bda4  src/services/trip_alert_night.py
- blob:d3cadb95ac11a8d34f18fdfe1c7e3ece50661b26  tests/tdd/test_3946_alt_alarmlogik_abbau.py
- blob:0e6838e22f3f53506515858b01ae9a714c4acedf  tests/tdd/test_compare_alert_metric_gating.py
- fp:85345fe169da2515b4e006f06b0af174b01d894e68ead7c0263121c75e5c56fe  api/routers/validator.py
- fp:4827969aede7b27563d8f51c5c583566caf7b3c2df6fc3e50763df04b3ca52e9  frontend/src/lib/components/shared/hub-uebersicht/hubUebersichtModell.ts
- fp:231bc869e9b206a15267309c04d1d246e09d459a65b6bb2f69106c5fc26d3a83  internal/handler/proxy.go
- fp:50582abfc6131367d50bd2b97d422392a0f54f99b8e9e8e63e33f6ba9a7966b8  internal/router/router.go
- fp:fc12ba1580a57fcc686ee3118eaa9401934101cfdfe2896b6367cf3c88df11b7  src/app/models.py
- fp:5f7325476706e262cddcbc555818d6e25d00b5be3104cd2a922e9e2fe02f1b4a  src/services/alert_preset.py
- fp:5a2e9ab1a266c7a1c74a119f3bf11b5df910b4fd3271ff3a8c53998e7a4bec46  src/services/compare_alert.py
- fp:65aad0ce3a88f74f159cc81b40ecb5d124c3e0cb6c2f14497f184b6991bc938d  src/services/deviation_alert_engine.py
- fp:a368dbb2494601f15a00907bb154787daaad1ae6d9be2f136fdd7ce8ef4cf2d3  src/services/point_weather.py
- fp:3b391d8dea6787b9959836be8d82e512dd895e605f3f81467a961c7898911173  src/services/trip_alert.py
- fp:7d051fc2d967315d5d060a305a33fc8e5d3cb865da8b182ab14c27d16d6a9334  src/services/trip_alert_night.py
- fp:29261cfaebb0eff05f8d9681eb1903c4bb0242fbdbcea82ba32ef4d7cd61efa3  tests/tdd/test_3946_alt_alarmlogik_abbau.py
- fp:58ad8950bb20f65f40af64e744e2e75d5ca60099df107937390eba7f544df1b7  tests/tdd/test_compare_alert_metric_gating.py
