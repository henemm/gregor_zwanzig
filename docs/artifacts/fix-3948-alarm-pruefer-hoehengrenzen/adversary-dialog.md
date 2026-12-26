# Adversary Dialog — fix-3948-alarm-pruefer-hoehengrenzen
Spec: docs/specs/fast/fix-3948-alarm-pruefer-hoehengrenzen.md
Datum: 2026-12-26 21:28

## Checkliste
- [x] **AC-1:** Given eine echt erzeugte Trip-Alarm-Mail zu Nullgrad- oder Schneefallgrenze (DE und EN), When in der Kopfzeile die Einheit `m` durch `km` oder `°C` ersetzt wird, Then meldet `validate_message` einen Befund zur Einheit (Exit rot); die unverfälschte Mail besteht weiter. — Beleg: nounit -> test_ac1 rot
- [x] **AC-2:** Given eine Trip-Einstellung mit zwei Etappen (heutige 2.400 m, morgige 4.500 m) und eine Mail, deren Farbpaar nur zur Höhe der morgigen Etappe passt, When der Prüfer läuft, Then meldet er die Kopfzeilen-Ampel als falsch; zur heutigen Etappe passende Mails bestehen weiter. — Beleg: nofilter -> test_ac2 rot
- [x] **AC-3:** Given eine Einstellung, in der keine Etappe das Datum der Mail trägt, When der Prüfer läuft, Then verhält er sich wie bisher (jede Etappenhöhe darf passen), damit bestehende Prüfläufe ohne Etappendatum nicht kippen. — Beleg: Datei nicht auf Platte mutiert
- [x] **AC-4:** Given die bestehenden Prüfer-Tests zu Alarm-Mails (#3944, #3954, Validator-Test), When sie nach der Änderung laufen, Then bleiben sie grün. — Beleg: 5 benannte Testdateien gruen (124 Tests

## Dialog

### Runde 1
Runde 1 (Nachpruefung): 5 benannte Testdateien gruen (124 Tests, docs/artifacts/fix-3948-alarm-pruefer-hoehengrenzen/nachpruefung-tests.txt). Mutationen im Speicher per mutplug: nofolge -> test_f001_folgetag_ab_21_uhr_utc rot; noprefix (Lookahead weg) -> test_f002_einheit_die_mit_m_beginnt_ist_befund[mm] rot; nofilter -> test_ac2 rot; nounit -> test_ac1 rot. Datei nicht auf Platte mutiert. Tote nbsp-Alternative entfernt: Verhalten unveraendert, da HTML vorher unescaped wird.

### Runde 2
Runde 1b (Belegzeile): Code reference: .claude/hooks/deviation_alert_mail_validator.py:460 (Einheitspruefung), .claude/hooks/deviation_alert_mail_validator.py:736 (Etappenfilter nur im Kontext trip).

### Runde 3
Belegzeile zur Datei:
  Code reference: .claude/hooks/deviation_alert_mail_validator.py:460

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Vorbedingungen wie im Vorgaenger-Protokoll: echte Mail aus dem Produktpfad (Rig #3944), Einstellung per _konfig_etappen, Etappendaten im Gitter der Mail; Mutationen nur im Speicher.

## Verdict
**VERIFIED**

F001 und F002 behoben und durch Tests bewacht (nofolge, noprefix, nofilter, nounit alle rot). 5 Testdateien gruen. Keine neuen Befunde.

## Geprüfte Dateien

- sha256:30ed3926f24309e9139c45fc0303325a8d998dc114e1ce9099511823a7a8a08c  .claude/hooks/deviation_alert_mail_validator.py

## Prüfbasis

- base: f3880f995632901fb61c1ca29385bcb307fa628b
- blob:4cb08ec0a06d3f865c40abe2275a80d4a59e9954  .claude/hooks/deviation_alert_mail_validator.py
- fp:562cadcb70bc253a767411a165d1a3c856e09982d2f045662d6975bc5450cda5  .claude/hooks/deviation_alert_mail_validator.py
