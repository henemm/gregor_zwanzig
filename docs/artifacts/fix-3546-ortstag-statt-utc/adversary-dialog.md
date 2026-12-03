# Adversary Dialog — fix-3546-ortstag-statt-utc
Spec: docs/specs/modules/fix_3546_ortstag_statt_utc.md
Datum: 2026-12-03 17:34

## Checkliste
- [x] **Input:** Eingangsbefehl mit Zeitpunkt `now_utc`; Vergleichs-Presets mit `end_date`; Orte des Nutzers. Für `is_day`: Stundenwerte einer Etappe und deren Ortszone.
- [x] **Output:** Ein Vergleich gilt als aktiv, solange sein `end_date` nicht vor dem Ortstag seines ersten auflösbaren Orts liegt. `is_day` bewertet Stundenwerte, deren Ortsdatum dem Etappentag entspricht.
- [x] **Side effects:** Keine. Ohne auflösbare Ortszone wird UTC verwendet und eine Warnung geloggt (bestehendes Verhalten).
- [x] **AC-1:** Given ein Ortsvergleich mit einem Ort in Los Angeles und `end_date` gleich dem heutigen Ortstag / When der Nutzer um 20:00 Ortszeit einen Befehl schickt (UTC ist dann schon der Folgetag) / Then wird der Vergleich als aktiv behandelt und als Ziel adressiert, statt fälschlich als abgelaufen zu gelten.
- [x] **AC-2:** Given ein Ortsvergleich mit einem Ort in Auckland und `end_date` gleich gestern Ortszeit / When der Nutzer kurz nach Ortsmitternacht einen Befehl schickt (UTC ist noch der Vortag) / Then gilt der Vergleich als abgelaufen und wird nicht als Ziel angeboten.
- [x] **AC-3:** Given dieselben Vergleiche in Los Angeles und Auckland / When ein Trip-only-Befehl eingeht / Then entspricht die Rückmeldung dem Ortstag („kein aktives Ziel“ bei abgelaufenem, Trip als Ziel bei aktivem Vergleich) und nicht dem UTC-Tag.
- [x] **AC-4:** Given ein Ortsvergleich in Los Angeles am Ortstag-Abend / When der Befehl über Telegram, SMS beziehungsweise Premium-SMS oder als Mail an den Befehlsverarbeiter eingeht / Then kommt jeder Kanal zum selben Ergebnis, weil alle Orte laden und denselben Auflöser mit Ortstag verwenden, und die Namensgleichheit von Trip und Vergleich nutzt ebenfalls den Ortstag.
- [x] **AC-5:** Given eine Etappe in Neuseeland mit Stundenwerten am Morgen, die auf den UTC-Vortag fallen / When die Tag/Nacht-Angabe (`is_day`) der Etappe berechnet wird / Then zählen diese Morgenstunden zum Etappentag und gehen nicht verloren.
- [x] **AC-6:** Given eine Etappe in Los Angeles mit Abendstunden, die auf den UTC-Folgetag fallen / When die Tag/Nacht-Angabe berechnet wird / Then zählen auch diese Abendstunden zum Etappentag.
- [x] **AC-7:** Given Vergleiche und Etappen in Mitteleuropa (Wien, Korsika) / When Zielauflösung und Tag/Nacht-Angabe laufen / Then ändert sich das Ergebnis gegenüber dem bisherigen Verhalten nicht.
- [x] **AC-8:** Given ein Aufrufer der Zielauflösung, der die Orte nicht mitgibt, oder `_derive_is_day` ohne Zone / When der Code läuft / Then scheitert der Aufruf sofort laut (fehlender Pflicht-Parameter) und fällt nicht still auf UTC zurück. Hat ein Vergleich keinen Ort mit auflösbarer Zone, gilt UTC und es wird eine Warnung geloggt.
- [x] **AC-9:** Given das Zeitzonen-Wächter-Register / When der Wächter-Test läuft / Then enthält das Register keinen Eintrag `OFFEN(#3546)` mehr und der Test bleibt grün, einschließlich der Schrumpf-Ratsche.

## Dialog

### Runde 1
**Adversary:** Tests (7 benannte Dateien, ~300 Tests, Output docs/artifacts/fix-3546-ortstag-statt-utc/adversary-test-output.txt) alle gruen. Mutationen (String-Ersetzung, Sicherung im Scratchpad, danach per diff identisch):
M1 preset_ortstag->now_utc.date() (trip_selection.py:150-154): rot (AC-1). M2 Telegram-Nachrichtenpfad all_locations={} (inbound_telegram_reader.py:329-330): rot. M4 SMS-Reader {} (inbound_sms_reader.py:494-497): rot. M5 Befehlsverarbeiter {} (trip_command_processor.py:1500-1502): rot. M6 is_day UTC-Datum (stage_weather.py:83): rot. M7 display_tz->UTC (stage_weather.py:131): rot. M8 _compare_ortstag ohne Orte (trip_command_processor.py:1613): rot. M9 _orte_des_nutzers leer (:80-86): rot. M10 user_id='default': rot.
M3a/M3b Telegram-Callback-Pfad (inbound_telegram_reader.py:551-557) mit all_locations={}: KEIN Test rot -> Finding F001.
Weitere Pruefungen: Pflicht-Keyword ohne Default (AC-8) per Test belegt; naive Zeitstempel behandelt local_dt als UTC (utils/timezone.py:163), vorher naives .date() -- gleiches Ergebnis fuer UTC-naive Daten, kein Fund. Mehrzonen: preset_ortstag nutzt first_resolvable_tz (Cron-Rechnung), unveraendert.
**Implementierer:** F001 adressiert: zwei neue Tests ueber echten callback_query (`test_ac4_telegram_knopf_pause_los_angeles_abend_adressiert_vergleich`, `test_ac4_telegram_knopf_trip_only_los_angeles_abend_meldet_kein_aktives_ziel`); Produktivcode unveraendert.

### Runde 2
**Adversary:** F001 ist ein echtes Wirkungsloch: der Callback-Pfad (Knoepfe act_pause und alle Trip-only-Knoepfe) uebergibt Orte, aber kein Test beobachtet das; ein Rueckbau auf {} (UTC-Verhalten) bleibt unbemerkt. Empfehlung: Test analog test_ac4_telegram (callback_query mit act_pause, LA 20:00, Vergleich wird adressiert) ergaenzen und M3a/M3b erneut mutieren.
**Implementierer:** siehe Runde 1 (Antwort auf F001: zwei Knopf-Tests, 302 passed).
**Adversary (Nachpruefung Runde 2):** Tests gelesen: `_knopf_klick` fuehrt `InboundTelegramReader()._process_update` mit echtem callback_query unter freeze_time (LA 20:00) aus; ersetzt wird nur die Telegram-HTTP-Grenze, Prozessor und Auflösung echt, kein Mock-Theater. Assertions pruefen Wirkung (Vergleich adressiert und danach pausiert; bzw. Trip-only: keine Kein-Kandidat-Antwort, kein process()). Eigene Mutation: M3a (inbound_telegram_reader.py:554 all_locations={}) -> test_ac4_telegram_knopf_pause... rot; M3b (inbound_telegram_reader.py:557) -> test_ac4_telegram_knopf_trip_only... rot. Datei danach per diff identisch. Lauf aller 7 benannten Dateien: 302 passed, 0 failed (adversary-test-output.txt). F001 behoben.

Aktuelle Code references der 5 Produktivdateien: src/services/trip_selection.py:145-153 (_aktive_vergleiche), :239/:284/:340 (Pflicht-Keyword); src/services/stage_weather.py:72-90 (_derive_is_day), :131 (display_tz); src/services/inbound_telegram_reader.py:329 (Nachricht), :554 und :557 (Knopf); src/services/inbound_sms_reader.py:496; src/services/trip_command_processor.py:80 (_orte_des_nutzers), :1502, :1613.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict

Finding F001: Telegram-Callback-Pfad ohne Wirkungstest
  Severity: MEDIUM
  Category: edge_case
  Code reference: src/services/inbound_telegram_reader.py:551
  Description: _handle_callback uebergibt all_locations=orte an resolve_active_target (act_pause) und resolve_trip_only_target; Mutation auf {} laesst alle 7 Testdateien gruen.
  Spec requirement: AC-4 — Telegram liefert dasselbe Ergebnis (Nachrichten- UND Knopfpfad).
  Conflict: Zusicherung am Wirkungsort (Knopfdruck) ungeprueft.
  Remediation: Callback-Test mit LA-Abend ergaenzen.

## Confirmations
Code reference: src/services/trip_selection.py:145
Code reference: src/services/trip_selection.py:239
Code reference: src/services/trip_selection.py:284
Code reference: src/services/trip_selection.py:340
Code reference: src/services/stage_weather.py:72
Code reference: src/services/stage_weather.py:83
Code reference: src/services/stage_weather.py:131
Code reference: src/services/inbound_telegram_reader.py:329
Code reference: src/services/inbound_telegram_reader.py:554
Code reference: src/services/inbound_telegram_reader.py:557
Code reference: src/services/inbound_sms_reader.py:496
Code reference: src/services/trip_command_processor.py:80
Code reference: src/services/trip_command_processor.py:1502
Code reference: src/services/trip_command_processor.py:1613
- AC-1: trip_selection.py:145-153 Ortstag je Preset (M1 rot). CONFIRMED
- AC-2/AC-3: trip_selection.py:239-301 (resolve_active_target, resolve_trip_only_target). CONFIRMED
- AC-4: Telegram :329/:554/:557, SMS :496, Befehlsverarbeiter :1502/:1613, je Mutation rot. CONFIRMED
- AC-5/AC-6: stage_weather.py:72-90 und :131 (M6, M7 rot). CONFIRMED
- AC-7: Tests Wien/Korsika gruen. CONFIRMED
- AC-8: Pflicht-Keywords trip_selection.py:239/284/340, stage_weather.py:72; TypeError-Tests gruen. CONFIRMED
- AC-9: Register ohne OFFEN(#3546), Waechter gruen. CONFIRMED

## Herkunft der Vorbedingungen
Testdaten selbst erzeugt (echte Orte LA/Auckland, Dateien unter Test-Datenwurzel), keine fremden Aufzeichnungen.

## Verdict
VERDICT: VERIFIED
Tests: 302 passed, 0 failed. Mutationen M1-M10 sowie M3a/M3b alle rot. F001 behoben. Checklist: 12/12 proven. Regressions: none found.

## Geprüfte Dateien

- sha256:e21264d10cc463a4910518763bcbab9c658ef0d7a8ef7000a75e1685fc7c0abc  src/services/inbound_telegram_reader.py

## Prüfbasis

- base: b6d979b80a813d68a60ea86147f5ffe3dd02b58b
- blob:ad1254ae5e2c1116f0b3ec5ea4efdc5f2aa7579c  src/services/inbound_telegram_reader.py
- fp:96f56af711e3ef3c6a5c0a6c0acf00e7bbe62ac6e871ee88467709d4366d1054  src/services/inbound_telegram_reader.py

## Geprüfte Dateien

- sha256:64c7987956f7d11fccc38427925f3276bef83de9ba6a878a4c5e599fbff912b8  src/services/inbound_sms_reader.py
- sha256:e21264d10cc463a4910518763bcbab9c658ef0d7a8ef7000a75e1685fc7c0abc  src/services/inbound_telegram_reader.py
- sha256:78d8f7ba4ffae1d6e7b18eebe7cfb94b996e6595fb65e8f8fa367980cf071c18  src/services/stage_weather.py
- sha256:76c61137b2bc4a4b504a30562b008e50dfc93a4e8a174d1d05c102d485c11219  src/services/trip_command_processor.py
- sha256:1ca7da13746204d865495b2f29dbd21a876f9c1e309d7e083d035f4e5c80e0af  src/services/trip_selection.py

## Prüfbasis

- base: b6d979b80a813d68a60ea86147f5ffe3dd02b58b
- blob:3b847368733a927df5511788a4b226e57430ea6a  src/services/inbound_sms_reader.py
- blob:ad1254ae5e2c1116f0b3ec5ea4efdc5f2aa7579c  src/services/inbound_telegram_reader.py
- blob:595c02675c0127b7b0b9e2171901002f182c78cd  src/services/stage_weather.py
- blob:5cd8a2ddf680a0a8c73bbeba441c02d0c16b8c95  src/services/trip_command_processor.py
- blob:33af937a79b49376b29b6333e9380cc18534b8c8  src/services/trip_selection.py
- fp:df173039b023d67f8e931a0eda0f0fe7887edaec053a539ee2b24dc885819e26  src/services/inbound_sms_reader.py
- fp:96f56af711e3ef3c6a5c0a6c0acf00e7bbe62ac6e871ee88467709d4366d1054  src/services/inbound_telegram_reader.py
- fp:76544bc2c393784b683bb4f10a495a55fce47e4f5c41dcceb191c2b9065410c3  src/services/stage_weather.py
- fp:816d71b78ce73958c70e7f5fb870a0d7dcca44102b71916d142313db9c44f01e  src/services/trip_command_processor.py
- fp:c47cd0549c8103c0c6427c163c115ce44564b6e82e5fa673b03219a7ecfdf14f  src/services/trip_selection.py
