# Adversary Dialog — fix-3631-ampel-satz-richtung
Spec: docs/specs/modules/fix_3631_ampel_satz_ampelwort.md
Datum: 2026-12-03 12:57

## Checkliste
- [x] **Input:** Ampel-Stufenwechsel eines Trips oder Orts-Vergleichs, beliebige Metrik (obere oder untere Grenze), Nutzersprache DE oder EN.
- [x] **Output:** Verschärfung und Entwarnung tragen das Ampelwort („verschärft“/„worsened“, „entspannt“/„eased“) in E-Mail (Kopf, Urteil, Liste) und Telegram rich. SMS-Familie zeigt weiter `:X>Y`.
- [x] **Side effects:** keine. Hysterese, Fälligkeit und Empfänger bleiben unverändert.
- [x] **AC-1:** Given ein Trip-Nutzer mit Sprache Deutsch und einem Tagestief-Abfall von 5,0 °C (grün) auf −4,0 °C (orange) / When der Abweichungs-Alarm über den echten Mail- und Telegram-Ausgang gerendert wird / Then lautet der Satz „Tagestief von grün auf orange verschärft: 5,0 °C → −4,0 °C“ und das Wort „gestiegen“ kommt nirgends vor
- [x] **AC-2:** Given derselbe Tagestief-Fall mit Nutzersprache Englisch / When Mail und Telegram rich gerendert werden / Then beginnt der Satz mit „Daily low worsened from green to orange: “, gefolgt vom Wertepaar im englischen Zahlenformat des Renderers, und enthält weder „rose“ noch „gestiegen“
- [x] **AC-3:** Given ein Tagestief-Anstieg von −4,0 °C (orange) auf 5,0 °C (grün) / When die Entwarnung in Mail und Telegram DE und EN gerendert wird / Then lautet der Satz DE „Entwarnung Tagestief: von orange auf grün entspannt (−4,0 °C → 5,0 °C)“ und EN „All clear Daily low: eased from orange to green …“, ohne „zurückgegangen“ und ohne „back from“
- [x] **AC-4:** Given der Böen-Fall aus feat_2793_s2 AC-18 (obere Grenze, Ampel steigt und fällt wieder) / When Verschärfung und Entwarnung über alle Textkanäle gerendert werden / Then tragen sie „verschärft“ und „entspannt“ statt „gestiegen“ und „zurückgegangen“ (Test auf neuen Wortlaut umgestellt)
- [x] **AC-5:** Given ein Sicht-Ereignis (untere Grenze) mit Stufenwechsel grün auf gelb sowie zurück / When Mail und Telegram rich gerendert werden / Then lautet das Verb „verschärft“ bzw. „entspannt“ und widerspricht nicht dem Zahlenpaar der Sicht
- [x] **AC-6:** Given dieselben Ereignisse (Tagestief, Böen, Sicht) / When SMS, Premium-SMS und Telegram-Kurzform gerendert werden / Then bleibt das Token `:X>Y` unverändert und enthält kein neues Wort
- [x] **AC-7:** Given eine echt zugestellte Staging-Mail mit Tagestief-Ereignis im neuen Wortlaut / When `.claude/hooks/deviation_alert_mail_validator.py` sie prüft / Then erkennt der Prüfer das Ereignis weiter am Farbpaar und Label und endet mit Exit 0
- [x] **AC-8:** Given alle Ampel-Katalogtexte in DE und EN / When der Katalog nach den Wörtern „gestiegen“, „rose“, „zurückgegangen“ und „back from“ in Ampel-Sätzen durchsucht wird / Then gibt es dort keinen Treffer mehr und `alarm.ampel.sprung` ist unverändert
- [x] **AC-9:** Given ein Orts-Vergleich-Nutzer mit Tagestief-Verschärfung / When der Alarm gerendert wird / Then trägt er denselben Satz mit „verschärft“ wie der Trip-Alarm

## Dialog

### Runde 1
**Adversary:** Testlauf der 13 benannten Dateien (Ausgabe: docs/artifacts/fix-3631-ampel-satz-richtung/adversary-test-output.txt): ca. 605 Tests, alle gruen, kein F/E. Diff geprueft: Produktcode nur 4 Katalogwerte + 1 Docstring (render.py:248). Die Auswahl des Satzes bleibt unveraendert in `_ampel_satz`, `Code reference: src/output/renderers/alert/render.py:253` (key = entwarnung vs. gestiegen, keine Metrik-Verzweigung). Aufrufer render.py:1416, 1434, 1652, 1769 (Mail Kopf/Urteil/Liste, Telegram) nutzen alle `_ampel_satz`. Fixtures dekodiert (Klartext + HTML): in allen 8 geaenderten .eml differiert nur der Wortlaut (gestiegen->verschaerft, rose->worsened); HTML nach Wortabbildung byte-gleich, auch das handumkodierte schwelle_misch_de.eml. Restgrep in src/docs/hooks: keine Ampel-Satz-Altwoerter (Treffer nur in Kommentaren zu amtlichen Warnungen, unrelated). Mutationen (String-Ersetzung, Sicherung im Scratchpad, danach diff identisch, RESTORED): M1 DE-Wert zurueck auf gestiegen -> rot (test_2868, randpfade, quellen u. a.); M2 EN Entwarnung -> back from -> rot (test_3631 AC-3/AC-8 en, texte_alle_kanaele ac18); M3 Routing entwarnung -> gestiegen-Key -> rot (f102, f204, 2868 ac4); M5 Sprung-Satz geaendert -> rot (test_3631 AC-8, 2868, folgt_ampel); M6 Praefix "Entwarnung" entfernt -> rot (AC-8, ac18, f101); M7 EN worsened -> rose -> rot (AC-1/2 en, ac18). Jede Mutation faengt mindestens ein Test, auch am Nutzerausgang (KanalRig). Kein Finding.
**Implementierer:** (nicht beteiligt, Kontextisolation)

### Runde 2
**Adversary:** Zweite Pruefschleife auf Luecken: (a) AC-6 Token `:X>Y`: test_3631 prueft SMS und Premium-SMS DE/EN fuer Tagestief, Entwarnung, Sicht auf Token und Abwesenheit aller Woerter; Katalog der SMS-Familie unberuehrt (Diff). (b) AC-9: Orts-Vergleich-Test rendert ueber CompareAlertService; Satz kommt aus demselben `_ampel_satz`, also gleicher Katalogpfad wie Trip, M3/M1 betreffen ihn mit. (c) AC-7: Unit-Test test_deviation_alert_mail_validator.py gruen mit neuen Fixtures; der Live-Nachweis gegen echte Staging-Mail steht aus und folgt in /e2e-verify (kein Befund). (d) Spec-Widerspruch zur Epic: keine Scheibe. (e) Schwachstelle gering: Schluesselname `alarm.ampel.gestiegen` bleibt (bewusste Tech-Lead-Entscheidung der Spec, kein Verstoss). Keine weitere Luecke gefunden.
**Implementierer:** (nicht beteiligt)


## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Confirmations
Code reference: src/output/renderers/alert/render.py:253
Code reference: src/output/renderers/alert/render.py:248
- AC-1: Code reference: src/output/renderers/alert/render.py:253 + de/alarm.json:86 -- DE "verschaerft", Test test_ac1_ac2 [de] gruen, Mutation M1 rot. CONFIRMED
- AC-2: render.py:253 + en/alarm.json:86 -- "worsened", Test [en] gruen, M7 rot. CONFIRMED
- AC-3: render.py:253 -- Entwarnung "entspannt"/"eased" mit Praefix, M2/M3/M6 rot. CONFIRMED
- AC-4: tests/tdd/test_alarm_ampel_texte_alle_kanaele.py ac18 auf neuen Wortlaut, M2/M6/M7 rot. CONFIRMED
- AC-5: test_ac5_sicht_verschaerft_und_entspannt gruen ueber KanalRig. CONFIRMED
- AC-6: test_ac6_sms_familie_bleibt_beim_token gruen (6 Faelle x SMS/Premium). CONFIRMED
- AC-7: Unit-Test + neu erzeugte Fixtures gruen/dekodiert geprueft; Live-Staging-Mail steht aus (/e2e-verify). CONFIRMED (Unit-Teil), Live offen
- AC-8: test_ac8 gruen, M5 (Sprung) und M2/M6/M7 rot. CONFIRMED
- AC-9: test_ac9_orts_vergleich_tagestief_verschaerft gruen. CONFIRMED

## Findings
Keine.

## Verdict
VERDICT: VERIFIED
Tests: ca. 605 passed, 0 failed; Mutationen 6/6 gefangen; Regressionen: keine. Offen: Live-Staging-Nachweis AC-7 in /e2e-verify.

## Geprüfte Dateien

- sha256:0a18c2306d04f5d0740be0c8e71b9c50dfaf371d08a5417ec41ac4d264b88eb5  src/output/renderers/alert/render.py

## Prüfbasis

- base: 6fa0c62af837459b8cb5d1b8005af163c01355c9
- blob:c2980466878b261930021076f4047a48bd8ea952  src/output/renderers/alert/render.py
- fp:a639e2435c5247f217cc81ef12ed8d4e313f8b23287ed4a92dba38c4074fd9ff  src/output/renderers/alert/render.py
