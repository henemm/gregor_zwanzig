# Adversary Dialog — feat-3628-radar-warn-mail-soll
Spec: docs/specs/modules/feat_3628_s4_radar_warn_mail_soll.md
Datum: 2026-12-02 15:33

## Checkliste
- [x] **Input:** Radar- oder Warn-Mail (`--eml` oder IMAP), optional Einstellung (`--konfig`) und Kontext.
- [x] **Output:** Mit Einstellung Exit 0 nur, wenn Struktur und Soll stimmen; sonst Exit 1 mit Soll und Ist; ohne definierbares Soll Exit 2. Gate lässt Radar- und Warn-Änderungen nur mit Abgleich-Nachweis durch.
- [x] **Side effects:** Log-Feld `einstellung_geprueft`; künftige Commits an Alarm-Renderern brauchen den Abgleich-Lauf gegen Staging.
- [x] **AC-1:** Given eine echt gerenderte Radar-Mail eines Trips mit Ruhezeit 90 Minuten (Fixture, DE und EN) / When der Radar-Prüfer mit `--konfig` und `--kontext trip` läuft / Then endet er mit Exit 0 und das Log trägt `einstellung_geprueft: true`.
- [x] **AC-2:** Given dieselbe Radar-Mail / When die Dauer verfälscht wird (andere Zahl, Stunden statt Minuten, oder die richtige Dauer steht nicht unmittelbar nach „höchstens einmal in" bzw. „at most once in") / Then endet der Prüfer mit Exit 1 und nennt erwartete und gefundene Dauer.
- [x] **AC-3:** Given eine Radar-Mail eines Trips / When die Betreff-Klammer nicht dem Trip-Namen der Einstellung entspricht / Then endet der Prüfer mit Exit 1 und nennt Soll- und Ist-Namen.
- [x] **AC-4:** Given eine Radar-Mail eines Vergleichs mit den Orten der Fixture (DE und EN) / When der Prüfer mit `--kontext vergleich` läuft / Then besteht sie mit Exit 0; Given dieselbe Mail mit einem fremden Ort in der Betreff-Klammer oder einem Ort, der im Body nicht an der Ortsposition steht / Then endet er mit Exit 1 und nennt den Ort.
- [x] **AC-5:** Given eine echt über `send_official_alert` gerenderte Warn-Mail eines Trips (DE und EN) / When der Warn-Prüfer mit `--konfig` und `--kontext trip` läuft / Then besteht sie mit Exit 0, Betreff-Klammer und Fußzeile Zeile 1 gleich „{Trip-Name} · Amtliche Warnung" bzw. „… · Official warning"; bei falschem Trip-Namen in Betreff oder Fußzeile endet der Prüfer mit Exit 1 und nennt die Stelle.
- [x] **AC-6:** Given eine echt über `send_multi_location_official_alert` gerenderte Warn-Mail eines Vergleichs (DE und EN) / When der Prüfer mit `--kontext vergleich` läuft / Then besteht sie, wenn die Betreff-Klammer der Vergleichsname ist, Fußzeile Zeile 1 „Orte · Amtliche Warnung" bzw. „Locations · Official warning" lautet und mindestens ein im Body genannter Ort zu den Orten des Vergleichs gehört und kein fremder Ort genannt ist.
- [x] **AC-7:** Given Ruhezeit 0 oder fehlend in der Einstellung / When der Radar-Prüfer mit `--konfig` läuft / Then endet er mit Exit 2 und der Meldung „Soll nicht definiert (siehe #3720)", nicht mit Bestehen.
- [x] **AC-8:** Given eine gute Radar- bzw. Warn-Mail / When der Prüfer ohne `--konfig` läuft / Then verhält sich die Strukturprüfung unverändert (gültige Mail Exit 0, fehlerhafte Exit 1), stderr nennt „Einstellungs-Abgleich nicht geprüft" und das Log trägt `einstellung_geprueft: false`.
- [x] **AC-9:** Given ein Alarm-Renderer (Radar-Muster) oder `official_alerts.py` ist gestaged und der jeweilige Nachweis ist frisch, bestanden und gehört zum aktiven Workflow, trägt aber `einstellung_geprueft: false` oder das Feld fehlt / When der Commit versucht wird / Then blockiert das Renderer-Gate mit Exit 2 und nennt als Abhilfe den Prüfaufruf aus `send_gate_test_mails.py` mit `--konfig`; mit `einstellung_geprueft: true` erlaubt es den Commit.
- [x] **AC-10:** Given die Fixtures `tests/fixtures/alarm_soll/trip.json` und `vergleich.json` / When `send_gate_test_mails.py` die Fälle `radar`, `radar-compare`, `official` und `official-compare` aufbaut / Then stammen Namen, Orte und Ruhezeit aus der Fixture über den echten Versandpfad (kein hartes „2 Stunden"), und das Skript gibt den fertigen Prüfaufruf mit `--konfig`, `--kontext` und `--subject-contains` aus.
- [x] **AC-11:** Given der Prüfer und die Produktlisten (`cooldown_text`, Katalog, `build_origin_footer`) / When das Produkt-Soll im Testlauf verfälscht wird / Then bleibt das Prüfergebnis unverändert, weil das Soll nur aus der Handtabelle im Prüfer stammt (T6).
- [x] **AC-12:** Given die zwei Staging-Tests aus #3716 / When die Testmails den Kopf `X-GZ-Lang: de` tragen / Then laufen `test_ac2_validator_exit1_for_missing_segment_label` und `test_ac2_validator_exit0_for_valid_radar_alert_mail` mit `-m staging` grün.

## Dialog

### Runde 1
**Adversary:** Tests (7 benannte Dateien) 181 gruen, 0 rot (pytest-baseline.txt); AC-12 mit `-m staging` 2 passed (pytest-ac12-staging.txt). Mutationen in einer Kopie des Worktrees (Bash-Schreibschutz auf Hook-Dateien im Worktree); Original unveraendert (`git diff --stat` 11 Dateien 639+/137- vor und nach den Laeufen).
Gefangen (rot): Dauer-Vergleich entfernt/nur Zahl/Position (M1-M3), Trip-Name (M4), fremder Ort (M5), Ort im Body entfernt (M6), Ruhezeit 0 (M7), Log immer true (M8, O11), Singular hour/Stunde (M9, M10, M12), Soll nicht an validate_message (M13, O10), Fusszeile auf Vergleichsname (O2), Fusszeile ungeprueft (O5), Orte-Fehler (O6, O7), EN-Tabelle (O12, O13), Gate: Pruefung entfernt (G1), nur vorhanden (G2), nur Radar/nur Warn (G3, G4), true/false (G5), hartes 2 Stunden im Skript (S1, S2), Pruefaufruf ohne --konfig/falscher Kontext (S3, S4), Namen hart (S5), Exit 2 -> 0/1 (R3, R4).
Nicht gefangen (Findings):
- F001 MEDIUM (edge_case) Code reference: .claude/hooks/radar_alert_mail_validator.py:238 -- `_ort_im_body` (Ortsposition) auf "Ort irgendwo in der Zeile" gelockert (R11): kein Test rot. AC-4 verlangt Exit 1 fuer einen Ort, der nicht an der Ortsposition steht; getestet wird nur "Ort fehlt ganz".
- F002 MEDIUM (edge_case) Code reference: .claude/hooks/official_alert_mail_validator.py:384 -- Fusszeile nur Klartext ODER nur HTML geprueft (O3, O4): kein Test rot; die Fusszeilen-Tests verfaelschen beide Teile zugleich.
- F003 MEDIUM (edge_case) Code reference: .claude/hooks/official_alert_mail_validator.py:370 -- "mindestens ein Ort genannt" entfernt (O8) und fehlende HTML-Ortszeile ignoriert (O9): kein Test rot. AC-6 nennt "mindestens ein Ort".
- F004 LOW (edge_case) Code reference: .claude/hooks/radar_alert_mail_validator.py:226 -- EN "1 minute" (Singular Minuten, M11) ungetestet; Spec nennt ihn ausdruecklich.
- F005 LOW (spec_violation) Code reference: .claude/hooks/renderer_mail_gate.py:609 -- AC-9 "nennt als Abhilfe den Pruefaufruf mit --konfig": Fehlertext (R5) ungeschuetzt.
- F006 LOW (edge_case) Code reference: .claude/hooks/radar_alert_mail_validator.py:546 -- Betreff-Klammer `match` -> `search` (R8, R9), letzte statt erste Fusszeilen-Fundstelle (R10), `--kontext` ohne `--konfig` (R6) unbewacht; Randfaelle.
- Aequivalent: M15/O14 (Praefix fehlt bzw. Sprachfehler deckt die Strukturpruefung ab); R1/R2 syntaktisch ungueltig, nicht gewertet.
**Implementierer:** (offen)

### Runde 2
**Adversary:** Zweite Runde an der Stelle, die der Nutzer erreicht (Gate und Skript): Gate-Mutationen G1-G5 alle gefangen, Pflicht greift fuer Radar UND Warn, Abweichungs-Nachweis unveraendert. Code reference Gate: .claude/hooks/renderer_mail_gate.py:289 (`einstellung_geprueft` muss true sein). Skript: Fixture wirkt auf die echte Mail (S1-S5 rot), Pruefaufruf mit --konfig/--kontext/--subject-contains wird ausgegeben. Randpunkt: feste Fixture-Namen statt Lauf-Token, Frische nur ueber --max-age-minutes 30 (kein Befund). Keine CRITICAL/HIGH; F001-F006 sind Testluecken ohne nachgewiesenen Produktfehler.
**Implementierer:** (offen)

## Findings und Confirmations (strukturiert)

Finding F001 (MEDIUM, edge_case): Ortsposition im Radar-Pruefer lockerbar, kein Test rot (Mutation R11)
Code reference: .claude/hooks/radar_alert_mail_validator.py:238
Finding F002 (MEDIUM, edge_case): Fusszeile nur Klartext oder nur HTML geprueft, kein Test rot (O3, O4)
Code reference: .claude/hooks/official_alert_mail_validator.py:384
Finding F003 (MEDIUM, edge_case): "mindestens ein Ort" und HTML-Ortszeile ungeschuetzt (O8, O9)
Code reference: .claude/hooks/official_alert_mail_validator.py:370
Finding F004 (LOW): EN "1 minute" ungetestet (M11)
Code reference: .claude/hooks/radar_alert_mail_validator.py:226
Finding F005 (LOW): Gate-Abhilfetext mit --konfig ungeschuetzt (R5)
Code reference: .claude/hooks/renderer_mail_gate.py:609

Confirmation AC-7/AC-8: Exit 2 bei Ruhezeit 0, Log-Feld einstellung_geprueft (M7, M8 rot)
Code reference: .claude/hooks/radar_alert_mail_validator.py:546
Confirmation AC-9: Gate verlangt einstellung_geprueft true fuer Radar und Warn (G1-G5 rot)
Code reference: .claude/hooks/renderer_mail_gate.py:289
Confirmation AC-5/AC-6: Warn-Pruefer Betreff und Fusszeile Zeile 1 (O1, O2, O5, O12, O13 rot)
Code reference: .claude/hooks/official_alert_mail_validator.py:375

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict

## Geprüfte Dateien

- sha256:4be1dd968fb9b7677cfd28f111f020565bbc5cf348ddd2d698d79f294097fe7b  .claude/hooks/official_alert_mail_validator.py
- sha256:e5296404782b0869ad9cde2af9def39c31a3297aca52bf66f4cdc5bd2d85a08b  .claude/hooks/radar_alert_mail_validator.py
- sha256:f1007b1a2b952266dc5d289fc4ec4c0cf8cc67f3081d6b5b227d7bddf493bbaf  .claude/hooks/renderer_mail_gate.py

## Prüfbasis

- base: 4f37bc927e34a1959d3c591ae90ab0553549ba17
- blob:4029be8eb5ec029b0b589794576c8e40f9359265  .claude/hooks/official_alert_mail_validator.py
- blob:e326483f8e6297021c559190a7706c6de762ec3d  .claude/hooks/radar_alert_mail_validator.py
- blob:dd4b174111f05da332f5501277b21cc227137314  .claude/hooks/renderer_mail_gate.py
- fp:e7d49c3287c047b08ce91cbfcdda7bb7ed1e28c1069da975e398ceec4e340a07  .claude/hooks/official_alert_mail_validator.py
- fp:0db86f7a4512483b7932aac8d7ece094f3531cacf3260e4f4049f1a1b285237d  .claude/hooks/radar_alert_mail_validator.py
- fp:5cb7740e07edaba5d172cc521160852f0fe2db0b52e5c095132c57550a6a6b31  .claude/hooks/renderer_mail_gate.py

### Runde 3 (nach Fix-Loop 1)
**Adversary:** Kopie im Scratchpad aktualisiert, 7 Dateien 201 Tests gruen im Worktree (pytest-runde3.txt). Erneut gelaufene Ueberlebende: R11 rot (test_f001), O3 und O4 rot (test_f002), O8 rot (test_f003_warn_vergleich_ohne_jeden_ort), O9 rot (test_f003_nur_die_html_ortszeile), M11 rot (test_f004), R5c/R5d (--konfig im Abhilfetext, radar und warn getrennt) rot; die erste R5-Mutation war ein Substring-Artefakt (`--konfig-weg` enthaelt `--konfig`), kein Befund. Neue F006-Logik (--kontext ohne --konfig = Strukturpruefung, Log false): Rueckfall auf Exit 2 (R6a, R6a2), Zaehlen als geprueft (R6b, R6b2) und fehlender stderr-Hinweis (R6c) in beiden Pruefern rot. Weiter ueberlebend, bewusst als LOW/aequivalent eingestuft: R8/R9 (Betreff-Klammer match -> search) und R10 (letzte -> erste Fusszeilen-Fundstelle); echte Mails haben genau eine Klammer am Betreffanfang bzw. eine Fusszeile Zeile 1, kein Nutzerpfad betroffen. Original unveraendert durch meine Laeufe (Mutationen nur in der Kopie; git diff --stat 12 Dateien 765+/137- vorher und nachher).
Code reference: .claude/hooks/radar_alert_mail_validator.py:479
Code reference: .claude/hooks/official_alert_mail_validator.py:687
Code reference: .claude/hooks/renderer_mail_gate.py:289
**Implementierer:** Fix-Loop 1 durchgefuehrt.

VERDICT: VERIFIED - F001-F005 geschlossen (Mutationen jetzt rot), F006 durch Test bewacht; Rest (R8-R10) LOW und ohne Nutzerwirkung.

## Geprüfte Dateien

- sha256:d126c0bc432b0ad883a56cbeafe7335bc71d9dadeae852c37522f1dc720b11a3  .claude/hooks/official_alert_mail_validator.py
- sha256:c5adf05dde993fb738df790a8032f4481031a589b9189182c0d8ba9ee4bc58a1  .claude/hooks/radar_alert_mail_validator.py
- sha256:f1007b1a2b952266dc5d289fc4ec4c0cf8cc67f3081d6b5b227d7bddf493bbaf  .claude/hooks/renderer_mail_gate.py

## Prüfbasis

- base: 4f37bc927e34a1959d3c591ae90ab0553549ba17
- blob:5140fe2a6723f34d9200e71de041fa91c5a1d78c  .claude/hooks/official_alert_mail_validator.py
- blob:61e48dca4e57a941ffe8d67bc6a879f38a45ff17  .claude/hooks/radar_alert_mail_validator.py
- blob:dd4b174111f05da332f5501277b21cc227137314  .claude/hooks/renderer_mail_gate.py
- fp:6d29274a5c64cc2f578d93e8b973d746c0559eab402458a9373694235f1339c7  .claude/hooks/official_alert_mail_validator.py
- fp:25cc975e1b883fb9aab1e8b3fa59a8f79cfe9e1eff6aacb580170b4320b42fbb  .claude/hooks/radar_alert_mail_validator.py
- fp:5cb7740e07edaba5d172cc521160852f0fe2db0b52e5c095132c57550a6a6b31  .claude/hooks/renderer_mail_gate.py

## Geprüfte Dateien

- sha256:d126c0bc432b0ad883a56cbeafe7335bc71d9dadeae852c37522f1dc720b11a3  .claude/hooks/official_alert_mail_validator.py
- sha256:c5adf05dde993fb738df790a8032f4481031a589b9189182c0d8ba9ee4bc58a1  .claude/hooks/radar_alert_mail_validator.py
- sha256:f1007b1a2b952266dc5d289fc4ec4c0cf8cc67f3081d6b5b227d7bddf493bbaf  .claude/hooks/renderer_mail_gate.py

## Prüfbasis

- base: 4f37bc927e34a1959d3c591ae90ab0553549ba17
- blob:5140fe2a6723f34d9200e71de041fa91c5a1d78c  .claude/hooks/official_alert_mail_validator.py
- blob:61e48dca4e57a941ffe8d67bc6a879f38a45ff17  .claude/hooks/radar_alert_mail_validator.py
- blob:dd4b174111f05da332f5501277b21cc227137314  .claude/hooks/renderer_mail_gate.py
- fp:6d29274a5c64cc2f578d93e8b973d746c0559eab402458a9373694235f1339c7  .claude/hooks/official_alert_mail_validator.py
- fp:25cc975e1b883fb9aab1e8b3fa59a8f79cfe9e1eff6aacb580170b4320b42fbb  .claude/hooks/radar_alert_mail_validator.py
- fp:5cb7740e07edaba5d172cc521160852f0fe2db0b52e5c095132c57550a6a6b31  .claude/hooks/renderer_mail_gate.py
