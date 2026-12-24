# Adversary Dialog — feat-3951-alarm-mail-pruefer
Spec: docs/specs/fast/feat-3951-alarm-mail-pruefer.md
Datum: 2026-12-23 19:46

## Checkliste
- [x] **AC-1:** Given eine richtige Alarm-Mail zur Schneehöhe aus einem Trip mit Vorlage Skitouren, in DE und EN / When der Prüfer sie prüft / Then nimmt er sie an
- [x] **AC-2:** Given eine richtige Alarm-Mail zur Schneehöhe aus einem Orts-Vergleich, in DE und EN / When der Prüfer sie prüft / Then nimmt er sie an
- [x] **AC-3:** Given richtige Alarm-Mails zur Nacht-Tiefsttemperatur eines Trips mit Vorlage Skitouren, einmal zu kalt und einmal zu warm, in DE und EN / When der Prüfer sie prüft / Then nimmt er beide an
- [x] **AC-4:** Given eine Alarm-Mail zu einer der beiden Größen, deren Farbe nicht zu den Grenzen der eingestellten Vorlage passt / When der Prüfer sie prüft / Then lehnt er sie ab und nennt die Soll-Farbe
- [x] **AC-5:** Given eine Alarm-Mail zu einer der beiden Größen bei einer Vorlage, die dafür nie alarmiert / When der Prüfer sie prüft / Then lehnt er sie ab und nennt „steht auf nie“
- [x] **AC-6:** Given eine Alarm-Mail zu einer der beiden Größen, obwohl sie im Trip oder Orts-Vergleich abgewählt ist / When der Prüfer sie prüft / Then lehnt er sie als Alarm ohne aktive Quelle ab
- [x] **AC-7:** Given eine Alarm-Mail mit einer Stundenzeile unter Schneehöhe oder Nacht / When der Prüfer sie prüft / Then lehnt er sie ab und nennt Größe und Stunde
- [x] **AC-8:** Given eine Mail aus einem Orts-Vergleich mit einem Nacht-Alarm / When der Prüfer sie prüft / Then lehnt er sie ab, weil es die Größe dort nicht gibt
- [x] **AC-9:** Given alle sieben Vorlagen / When die Werte des Prüfers mit denen des Produkts verglichen werden / Then stimmen Grenzen und „Alarm ab“ für beide Größen überein
- [x] **AC-10:** Given die bestehende Testsammlung des Prüfers samt aller Ablehnungsfälle / When sie nach der Änderung läuft / Then ist sie grün, ohne dass eine bestehende Erwartung gelockert wurde

## Dialog

### Runde 1
**Adversary:** Alle zehn ACs einzeln geprüft. AC-1/2/3: Tests mit echten Alarm-Mails (DE/EN) grün, dazu eigene Mails (Schnee 35→15, 25→60, 25→0, 12→45 cm; Nacht −1→−8, −1→−10, −4→2, −9→−15, −3→7 °C) angenommen. AC-4: 26 600 Farbvergleiche gegen das Produkt ohne Abweichung. AC-5: „steht auf nie“, Mutationen M08–M10 rot. AC-6: 7128 Fälle Orts-Vergleich und 2172 Fälle Trip, Abweichung nur bei kaputten Daten (F004). AC-7: Stundenzeile mit Größe und Stunde abgelehnt, M11/M12/M25 rot. AC-8: 8 Fälle mit Begründung, M13 rot. AC-9: Handtabelle gleich Produkt, M01 und M03–M07 rot. AC-10: alte Testdatei gegen den neuen Prüfer 401 grün. Eine Mutation überlebt: M18 (F003, Aggregation im Orts-Vergleich).
**Implementierer:** F003 mit neuem Test (fünf Fälle, Soll gegen das Produkt) geschlossen.

### Runde 2
**Adversary:** Eigene Angriffe mit Grenzwerten, Entwarnungen, Sprüngen, Bündel und verschobener Uhr. F001 (HIGH): neuer Stundenzeilen-Test 22:00–23:59 Uhr rot. F002 (MEDIUM): Mails an der Farbgrenze abgelehnt, Mechanismus schon vorher vorhanden. Verdict BROKEN.
**Implementierer:** F001 durch eingefrorene Zeit behoben, alle neuen Tests um 09:00, 21:15 und 23:10 UTC grün. F002, F004 und Stundenzeilen über Mitternacht als #3954 abgelegt; der Prüfer wird hier nicht gelockert.

### Nachprüfung
**Adversary:** F001 und F003 behoben, beide zugehörigen Mutationen jetzt rot. Voller Lauf der drei Dateien um 22:34 Uhr MEZ: 498 bestanden (adversary-tests-3.txt). Kein Widerspruch gegen #3954, keine neuen Befunde. F009 aus #3945 geschlossen.

### Geprüfte Codestellen
Code reference: .claude/hooks/deviation_alert_mail_validator.py:82
Code reference: .claude/hooks/deviation_alert_mail_validator.py:133
Code reference: .claude/hooks/deviation_alert_mail_validator.py:342
Code reference: .claude/hooks/deviation_alert_mail_validator.py:401
Code reference: .claude/hooks/deviation_alert_mail_validator.py:441
Code reference: .claude/hooks/deviation_alert_mail_validator.py:528
Code reference: tests/tdd/test_3945_alarm_schneehoehe.py:496
Code reference: tests/tdd/test_deviation_alert_mail_validator.py:1644
Code reference: src/services/ampel_alarm.py:183

## Herkunft der Vorbedingungen

Mails aus dem echten Alarm-Lauf mit Testtransporten, ohne Netz. Prüfer-Einstellungen von Hand gebaut, Lader-Vergleich mit dem echten Lader. Zugestellte Staging-Mails nicht geprüft (folgt in der gemeinsamen Abnahme, Werte abseits der Farbgrenzen).

## Verdict
**VERIFIED**

## Geprüfte Dateien

- sha256:6c2ec7c6c0ec14c27868bc5f96f013cfd65b2dc1f915cef1d5ff287a558cb0d6  .claude/hooks/deviation_alert_mail_validator.py
- sha256:d1d3df0bdf2bbdf6672bb7dce48ab0bacac5d008f3f09e173eff8d096c161f61  src/services/ampel_alarm.py
- sha256:81fa285d462d03b470fc34ffcb3b2a2180be88e02f901808f51b8ccfc928b674  tests/tdd/test_3945_alarm_schneehoehe.py
- sha256:38c127a832dd7c48ddf6996bdb441e1886869c561a940cf825a354c7228f15be  tests/tdd/test_deviation_alert_mail_validator.py

## Prüfbasis

- base: 9db897c0bfbcb079f9c735735ad8b1498d1781b9
- blob:3c9f5adde4a3894692ba2c116e496ab0c4154d20  .claude/hooks/deviation_alert_mail_validator.py
- blob:df53683b5a261023b171ef5d674d953ce99ca97f  src/services/ampel_alarm.py
- blob:b662d6ca194305d6f5c55018f77b361d72fe6060  tests/tdd/test_3945_alarm_schneehoehe.py
- blob:f47924b18bc166ed15702ca58a0cf775d96d91cf  tests/tdd/test_deviation_alert_mail_validator.py
- fp:30f66571834646206870f90acaf0c3b63aba0c813e6ede69cd2f089b837ce9b1  .claude/hooks/deviation_alert_mail_validator.py
- fp:d53016068dbedb37cd2d59f14fba88342fbe9dcdbcb86e641ee1429ef1ff30e6  src/services/ampel_alarm.py
- fp:b586a299f780826c32d400a6b4e07ae231a752c0f5f7d5e36aea071932ae965f  tests/tdd/test_3945_alarm_schneehoehe.py
- fp:79442a54d74a90243eebbbea0c25d4e14c8a3f812dc23f1814dba21317ca723f  tests/tdd/test_deviation_alert_mail_validator.py
