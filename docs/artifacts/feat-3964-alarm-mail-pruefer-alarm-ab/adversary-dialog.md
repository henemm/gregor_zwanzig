# Adversary Dialog — feat-3964-alarm-mail-pruefer-alarm-ab
Spec: docs/specs/fast/feat-3964-alarm-mail-pruefer-alarm-ab.md
Datum: 2026-12-24 09:35

## Checkliste
- [x] **AC-1:** Given ein Trip mit „Wetteränderungen“ aus, der als einzige mögliche Quelle alte Stufen trägt / When der Prüfer eine Alarm-Mail dieses Trips prüft / Then lehnt er sie als Alarm ohne aktive Alarmquelle ab — CONFIRMED: Mutationen M01 (8 rot) und M24 (5 rot)
- [x] **AC-2:** Given ein Trip mit alten Stufen und zusätzlich einer gültigen Quelle (Ampel, Voreinstellung, aktive Regel oder „Wetteränderungen“ an) / When der Prüfer eine richtige Alarm-Mail prüft / Then nimmt er sie an — CONFIRMED: M14, M16, M17, M18, M19 rot
- [x] **AC-3:** Given ein Orte-Abo mit alter Stufe „off“ bei Böen, wobei Böen gewählt sind oder nie eine Auswahl gespeichert wurde / When der Prüfer eine richtige Alarm-Mail mit Böen prüft / Then nimmt er sie an — CONFIRMED: M02, M04, M21 rot
- [x] **AC-4:** Given ein Orte-Abo, in dessen Auswahl Böen, Gewitter oder Neuschnee fehlt / When der Prüfer eine Alarm-Mail mit dieser Größe prüft, in DE und EN / Then lehnt er sie ab, nennt die Größe und als Grund die fehlende Auswahl, nicht die alten Stufen — CONFIRMED: M03, M12, M13 rot
- [x] **AC-5:** Given zwei Orte-Abos zweier Nutzer mit unterschiedlicher Auswahl / When der Prüfer die Mail des einen gegen die Einstellung des anderen prüft / Then lehnt er sie ab — CONFIRMED: Kreuzprüfung in beide Richtungen Exit 1; M03, M23 rot
- [x] **AC-6:** Given zufällig erzeugte Trip-Einstellungen mit und ohne alte Stufen / When Prüfer und Versandweg entscheiden, ob ein Alarm zulässig ist / Then entscheiden beide in jedem Fall gleich — CONFIRMED: Paritätstest; eigener Lauf gegen `trip_alarmquelle_aktiv`, 5600 Fälle, 0 Abweichungen
- [x] **AC-7:** Given die bestehende Testsammlung des Prüfers samt aller Ablehnungsfälle / When sie nach der Änderung läuft / Then ist sie grün; geändert sind nur Erwartungen, die eine Wirkung alter Stufen zusicherten — CONFIRMED: 513 passed (Prüfstand), danach 530 passed mit ergänzten Tests

## Dialog

### Runde 1
**Adversary:** Entscheidet der Prüfer wie das Produkt? Trip gegen die echte Funktion `trip_alarmquelle_aktiv`, Orte gegen `_vergleich_regeln`, auch mit fehlender, leerer, null- und unbekannter Auswahl.
**Implementierer:** Trip: 5600 Zufallsfälle, 0 Abweichungen. Orte: 225 Fälle; fehlt, null, leer, unbekannt und Text stimmen überein. 46 Abweichungen nur bei `cape_max_jkg` (laut Spec ausgenommen) und unpassender `aggregation` (F006, vorbestehend).

Code reference: .claude/hooks/deviation_alert_mail_validator.py:421
Code reference: .claude/hooks/_deviation_schwelle.py:264

### Runde 2
**Adversary:** Bewachen die Tests die Zusicherungen dort, wo sie wirken? 24 Mutationen, im Arbeitsspeicher eingesetzt, Prüfer-Dateien unverändert.
**Implementierer:** 18 gefangen. Überlebt: M05 (Filter „ohne Standardschwelle“) und M06 (`snow_line`) als gleichwertig, dazu vier Testlücken: M07 leere Auswahl, M08 Text statt Liste, M10 `metric_id` ignoriert, M11 `temp_max_c`.

Code reference: .claude/hooks/_deviation_schwelle.py:281

### Nachtrag: Testlücken geschlossen (nur Testdateien)
F001 bis F003: Tabellentest `test_3964_vergleich_auswahl_bestimmt_alarmfaehige_groessen` (15 Fälle) und zwei Durchlauf-Fälle. Der Developer Agent hat M05, M07, M08, M10 und M11 im Speicher nachgestellt, der Tabellentest wird jeweils rot. F004: Der Paritätstest ruft jetzt die Produktfunktion auf; nachgebildet bleibt nur „Wetteränderungen an“, das im Produkt keine eigene Funktion hat. Nachprüfung des Adversary (nur lesend): VERIFIED; Lücken geschlossen, keine frühere Zusicherung gelockert, Prüfer-Code unverändert.

Erster Volllauf: 3 rot, 32475 grün. Zweimal schaltete eine ältere Gegenprobe die Größen noch über die Stufe „off“ ab (jetzt über die Auswahl), einmal fehlte in Tests aus #3960 die ausdrückliche Nutzerkennung. Nur Tests geändert. Zweiter Volllauf: 32478 grün, 0 rot.

F005 (Testalarm-Rückfall bei leerer Orte-Auswahl) und F006 (`aggregation`): vorbestehend, LOW, erfasst in #3948.

## Herkunft der Vorbedingungen

Einstellungen und Mails stammen aus Fixtures des echten Alarm-Laufs; die Fälle mit alten Stufen, „off“ und Abwahl sind daraus abgeleitete Konfigurationen, dazu Zufallsfälle gegen die Produktfunktion.

## Verdict

**VERIFIED**

## Geprüfte Dateien

- sha256:29a4be37772d1df2ff55de0f5489ef62d9b26209d9cc989b5b7a32ec1155d9a2  .claude/hooks/_deviation_schwelle.py
- sha256:4a30518365b89ceb147ec7971de1047063662e909ac917c534dd206ac737400d  .claude/hooks/deviation_alert_mail_validator.py

## Prüfbasis

- base: 895f66a63ba9d955744823bed85b1866c622b82a
- blob:cfc47933a596a01187aa4779941e66f63a052d51  .claude/hooks/_deviation_schwelle.py
- blob:f0ff3c21c08c08b86e72fd027da4d4b11851944c  .claude/hooks/deviation_alert_mail_validator.py
- fp:1f877d8772d0e754ec048742dc8c3df155ca56565f44e42b5ff9a6f1213d6fb2  .claude/hooks/_deviation_schwelle.py
- fp:d56e2e361e8da67c8ffacdf6c02661d69c1a00b5d9be84281a008d4f40f47bcf  .claude/hooks/deviation_alert_mail_validator.py

## Geprüfte Dateien

- sha256:29a4be37772d1df2ff55de0f5489ef62d9b26209d9cc989b5b7a32ec1155d9a2  .claude/hooks/_deviation_schwelle.py
- sha256:4a30518365b89ceb147ec7971de1047063662e909ac917c534dd206ac737400d  .claude/hooks/deviation_alert_mail_validator.py

## Prüfbasis

- base: 895f66a63ba9d955744823bed85b1866c622b82a
- blob:cfc47933a596a01187aa4779941e66f63a052d51  .claude/hooks/_deviation_schwelle.py
- blob:f0ff3c21c08c08b86e72fd027da4d4b11851944c  .claude/hooks/deviation_alert_mail_validator.py
- fp:1f877d8772d0e754ec048742dc8c3df155ca56565f44e42b5ff9a6f1213d6fb2  .claude/hooks/_deviation_schwelle.py
- fp:d56e2e361e8da67c8ffacdf6c02661d69c1a00b5d9be84281a008d4f40f47bcf  .claude/hooks/deviation_alert_mail_validator.py
