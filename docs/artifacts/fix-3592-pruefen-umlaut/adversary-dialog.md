# Adversary Dialog — fix-3592-pruefen-umlaut
Spec: docs/specs/modules/i18n_umlaut_pruefen_3592.md
Datum: 2026-12-04 08:25

## Checkliste
- [x] **Input:** Nutzer mit Sprache DE löst einen der vier Texte aus (Warnungen nicht abrufbar, Fehlerantwort, Trip nicht gefunden).
- [x] **Output:** Der Text enthält „prüfen“ bzw. „ausgeführt“; in den vier genannten Texten kommt keine Ersatzschreibung mehr vor. EN-Texte und SMS bleiben wie bisher.
- [x] **Side effects:** keine; Goldens ändern sich nur im genannten Wort.
- [x] **AC-1:** Given ein Nutzer mit Sprache Deutsch und amtliche Warnungen sind nicht abrufbar / When die Telegram-Orte-Nachricht erzeugt wird / Then steht dort „bitte selbst prüfen“ mit Umlaut und nirgends „pruefen“.
- [x] **AC-2:** Given ein Nutzer mit Sprache Deutsch und amtliche Warnungen sind nicht abrufbar / When die Orts-Mail als Plaintext und als HTML erzeugt wird / Then enthalten beide Fassungen Hinweis und Detail mit „prüfen“ und kein „pruefen“.
- [x] **AC-3:** Given ein Nutzer mit Sprache Deutsch schickt per Mail einen Befehl für einen unbekannten Trip / When die Antwort-Mail „Trip nicht gefunden“ erzeugt wird / Then lautet der Hinweis „Bitte prüfen ob …“ mit Umlaut.
- [x] **AC-4:** Given ein Nutzer mit Sprache Deutsch und ein Befehl scheitert bei der Ausführung / When die Fehlerantwort per Mail oder per Telegram erzeugt wird / Then stehen dort „ausgeführt“ und „prüfen“ mit Umlauten.
- [x] **AC-5:** Given ein Nutzer mit Sprache Englisch / When derselbe Hinweis, die Fehlerantwort und „Trip nicht gefunden“ erzeugt werden / Then sind die englischen Texte unverändert.
- [x] **AC-6:** Given eine SMS oder Premium-SMS zur selben Warnungslage / When sie erzeugt wird / Then bleibt sie unverändert (Token „X?“, Antworten aus dem EN-Katalog) und enthält keinen Umlaut.

## Dialog

### Runde 1
**Adversary:** Testlauf 13 benannte Dateien: 493 passed, 0 failed (docs/artifacts/fix-3592-pruefen-umlaut/pytest-runde1.txt, pytest-runde2-nach-mutationen.txt; die ERROR-Zeilen darin sind erwartete Log-Captures des Fehlerpfads). Diff gegen 9a949b69a: src nur 4 Katalogwerte (src/i18n/messages/de/mail.json:106,108; src/i18n/messages/de/inbound.json:3,13), EN-Katalog 0 Zeilen Diff, kein Code. Goldens: nur das Wort geaendert (gesichtet per diff -U0); FREIGABE.json: 6+ Eintraege Art fachlich/Beleg #3592.
Mutationen (String-Ersetzung, Sicherung im Scratchpad, danach per diff identisch + git diff gegen Basis = exakt 4 Zeilen):
- M1 mail.json text -> pruefen: rot (AC-1, AC-2, Hinweis-Test). GEFANGEN
- M2 mail.json detail -> pruefen: rot (AC-2 HTML, amtliche_warnungen_golden). GEFANGEN
- M3 inbound fehler 'STATUS pruefen': rot (AC-4 email+telegram). GEFANGEN
- M4 inbound 'ausgefuehrt': rot (AC-4 email+telegram). GEFANGEN
- M5 inbound trip_nicht_gefunden 'pruefen': rot (AC-3, test_inbound_golden). GEFANGEN
- M6 EN mail text geaendert: rot (AC-1/5, vergleichs_mail_golden). GEFANGEN
- M7 EN fehler geaendert: rot (AC-5, AC-6 Kurzform). GEFANGEN
- M8 EN trip_nicht_gefunden mit Umlaut: rot (AC-5, inbound golden). GEFANGEN
- M9 fold_ascii = Identitaet: rot nur test_orte_kompakt_golden[de]; AC-6-SMS-Tests bleiben gruen. Aequivalent: SMS enthaelt den Hinweistext nie (nur Token X?), daher ist die Mutation fuer SMS wirkungslos. Kein Finding, Beobachtung F-LOW1.
**Implementierer:** (nicht beteiligt, Kontextisolation)

### Runde 2
**Adversary:** Gegenpruefung auf Restbestand und Wirkungsort. grep nach 'pruefen|ausgefuehrt' im DE-Katalog: uebrig nur inbound.antwort.gesperrt.text/text_vergleich ('ausgefuehrt'), ausserhalb Scope (Spec nennt Nebenbefund #3775). Fixture tests/golden/vergleichs_mail/ortsvergleich_3orte_kompakt.de.txt enthaelt weiter 'pruefen': ASCII-Kompaktpfad, Renderer faltet bewusst (test_orte_kompakt_golden gruen, M4 belegt, dass der Test die Faltung bewacht) - korrekt, keine Spec-Verletzung. Tests pruefen am Wirkungsort (echter Reader/Renderer-Pfad, Telegram/Mail/SMS, zwei Nutzer), nicht nur am Katalog; Vorbedingungen (Detail im HTML, Fehlerpraefix) verhindern gruene Tests durch Leerlauf. Zusatz-Hinweis: der Test-Docstring/Spec-Tabelle nennt tests/unit/test_i18n_umlaut_pruefen_3592.py, die Datei liegt real in tests/tdd/ (Spec-Pfad veraltet).
**Implementierer:** (nicht beteiligt)

## Findings
Finding:
  ID: F-LOW1
  Severity: LOW
  Category: edge_case
  Code reference: tests/tdd/test_i18n_umlaut_pruefen_3592.py:171
  Description: AC-6-SMS-Test prueft X?-Token und ASCII, faengt aber keine Umgehung der SMS-Faltung (fold_ascii-Identitaet bleibt dort gruen; nur Kompakt-Golden rot).
  Spec requirement: AC-6 - SMS/Premium-SMS unveraendert, ohne Umlaut
  Conflict: Mutation ist fuer die SMS aequivalent (Hinweistext erscheint dort nie), daher kein echter Defekt.
  Remediation: Keine noetig; optional Spec-Pfad der Testdatei korrigieren (tests/tdd statt tests/unit).

## Confirmations
- AC-1 (src/i18n/messages/de/mail.json:106, test ...3592.py:57) CONFIRMED, Mutation M1
- AC-2 (mail.json:106,108; test :71-96) CONFIRMED, M1/M2
- AC-3 (inbound.json:13; test :114) CONFIRMED, M5
- AC-4 (inbound.json:3; test :138) CONFIRMED, M3/M4
- AC-5 (EN-Katalog unveraendert, 0 Diff) CONFIRMED, M6-M8
- AC-6 (SMS X?, EN-Katalog Kurzform; test :171, :154) CONFIRMED, M7
- Input/Output/Side effects: CONFIRMED (Goldens nur Wort; FREIGABE.json Art fachlich #3592)

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict
VERDICT: VERIFIED. 493 passed, 0 failed; 9 Mutationen, 8 gefangen, 1 aequivalent (SMS-Faltung, F-LOW1); Katalogzustand per diff identisch wiederhergestellt.

## Geprüfte Dateien

- sha256:9d63791013ab63ed8631f0a223583f3c6dcd077808c6f6d765955ce846033a63  tests/tdd/test_i18n_umlaut_pruefen_3592.py

## Prüfbasis

- base: 9a949b69a396a7ae6c98281b1efbf510a87347c0
- blob:0c5263af2e6bba27da204aa89cd5c4c912cca336  tests/tdd/test_i18n_umlaut_pruefen_3592.py
- fp:8b5dcdd3d971e6ce90abd6bf2696a7a3ad05bb58f45aa50cd6e2579b87b1c9d9  tests/tdd/test_i18n_umlaut_pruefen_3592.py
