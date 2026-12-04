# Adversary Dialog — feat-2799-s7b2f-aktivierung
Spec: docs/specs/modules/feat_2799_s7b2f1_vorarbeit.md
Datum: 2026-12-04 10:39

## Checkliste
- [x] **Input:** Orte-Abo mit einem Ort mit Höhe in der Platzierungsansicht; Trip-Telegram-Tagesfuß mit Nullgradgrenze nur im Tagesaggregat; jeweils bei zur Laufzeit gepatchtem `AMPEL_LESER`.
- [x] **Output:** Die Vorschauzeile zeigt dasselbe `FZ+…@h` wie die gesendete Orte-SMS. Der Telegram-Fuß zeigt die Nullgradgrenze relativ zur höchsten Stelle aus dem Tageswert statt gar nichts.
- [x] **Ohne Patch:** alle Ausgaben byte-gleich zum Stand vor S7b2f1.
- [x] **Side effects:** keine, keine Datenmigration, keine neuen Alarme, keine neue Permission.
- [x] **AC-1:** Given ein Orte-Abo mit einem Ort der Höhe 1800 m, Nullgradgrenze 2100 m, SMS-Metrik Nullgradgrenze gewählt, und `AMPEL_LESER` zur Laufzeit um die beiden relativen Metriken erweitert / When die Platzierungsansicht die Orte-SMS-Vorschau berechnet / Then zeigt die Vorschauzeile das Token mit Vorzeichen und Höhenmarke (`FZ+300@…`) und nicht `FZ2100*@…`, und es ist dasselbe Token, das `render_compare_sms` für denselben Ort versendet
- [x] **AC-2:** Given derselbe Ort ohne bekannte Höhe bei aktivem `AMPEL_LESER` / When Vorschau und Versand der Orte-SMS erzeugt werden / Then zeigen beide dasselbe neutrale Token (absoluter Wert mit Hinweisstern oder ohne Token, genau wie der Versand) ohne Fehler
- [x] **AC-3:** Given ein Trip-Telegram-Tagesfuß mit Nullgradgrenze 2100 m nur im Tagesaggregat, ohne Stundenwerte im Tagesfenster, höchste Stelle 1800 m und `AMPEL_LESER` zur Laufzeit um die Nullgradgrenze erweitert / When die Telegram-Bubbles erzeugt werden / Then enthält der Fuß die Nullgradgrenze relativ („+300 m über höchster Stelle (2100 m)“ in der Katalogform) und lässt sie nicht mehr weg
- [x] **AC-4:** Given derselbe Fuß mit Schneefallgrenze aktiviert, aber ohne Stundenwerte und ohne Tagesaggregat für diese Metrik / When die Bubbles erzeugt werden / Then erscheint für die Schneefallgrenze wie bisher kein Teil, und Nullgradgrenze ohne Aggregat und ohne Stundenwerte bleibt ebenfalls ohne Teil
- [x] **AC-5:** Given `AMPEL_LESER` unverändert (ohne Nullgradgrenze und Schneefallgrenze, Stand bis S7b2f2) / When Orte-SMS-Vorschau, Orte-SMS und Telegram-Tagesfuß (mit und ohne Stundenwerte) erzeugt werden / Then ist jede Ausgabe byte-gleich zum Stand vor S7b2f1
- [x] **AC-6:** Given die vier angepassten Testaufbauten und die Goldens für Telegram-Briefing und Text-Bericht / When sie ohne Patch laufen / Then bleiben alle Golden-Dateien unverändert und grün, das SMS-Golden `arlberg` behält seinen Hinweisstern, und kein Eintrag in `FREIGABE.json` entsteht

## Dialog

### Runde 1
**Adversary:** Stand mit uncommitteter Dict-Umformulierung in narrow.py geprueft. Tests (benannte Dateien, Ausgabe `adversary-r2-tests.txt`): s7b2f1-Vorarbeit, Text-Report-Golden, Telegram-Briefing-Golden, issue_912, trip_empty_metric_selection, s7b2a-e (6 Dateien), 7 placements-Dateien: 510 Punkte, 0 Fehler; tests/golden/test_sms_golden.py gruen; Goldens und FREIGABE.json ohne Diff (git status tests/golden sauber, FREIGABE.json nicht in `git diff HEAD~1`).
Code reference: src/output/renderers/narrow.py:403-413 (tageswerte-Dict nur mit freezing_level; `.get(mid)` liefert fuer snowfall_limit None; Stundenwerte gehen vor via narrow.py:299 `if not werte and rueckfall is not None`).
Code reference: src/services/placements_view_service.py:835-843 (Vorschau nutzt `ampel_mit_bezug(ampel, bezug_fuer(ort.location))`, gleiche Funktion wie Versand comparison.py:1209).
Fragen: (a) Dict-Umformulierung verhaltensgleich zum Ternary? Ja, Key identisch, alle anderen Metriken None. (b) Wirkt AC-3 an der Stelle des Nutzers (render_telegram_bubbles ueber _lauf)? Ja. (c) Vorschau-Test ueber echte Platzierungsfunktion `_orte_sms_werte` gegen echten Versand? Ja.
Befund F001 (LOW, uebernommen): Spec-Formulierung zum arlberg-Hinweisstern ungenau.
**Implementierer:** keine Einwaende, Befund LOW akzeptiert.

### Runde 2
**Adversary:** Mutations-Gegenprobe (String-Ersetzung, externe Sicherung im Scratchpad, danach `cmp` identisch; Ausgaben `mutation-R2-D1..D8*.txt`). Zielsuite: s7b2f1, s7b2c, Telegram-Golden, placements_tabelle_jede_metrik, s7b2d1.
D1 Dict-Key falsch: 3 rot. D2 Dict leer: 3 rot. D3 Rueckfall fuer alle Metriken (`rueckfall=rep_freeze`): 3 rot. D4 snowfall_limit im Dict: 3 rot. D5 Rueckfall ueberschreibt Stundenwerte: 3 rot. D6 ohne None-Pruefung: 6 rot. D7 `bezug_fuer` -> None in Vorschau: 1 rot (AC-1). D8 Bezug in Vorschau entfernt: 1 rot. Alle 8 gefangen, keine Luecke. Nach Ruecknahme beide Dateien byte-identisch zum Original.
Zweite Pflichtfrage: Tests pruefen Verschiedenheit (Vorschau == Versand, Stundenwert 2400 statt Tageswert 2100) und patchen `app.ampel.AMPEL_LESER` am Modul, das die Verbraucher zur Laufzeit lesen (Test belegt Wirkung, sonst waere AC-1/3 nicht rot geworden).
Restrisiko: Orte-SMS-Vorschau fuer Ort mit Fehler wird vorher abgefangen (_orte_sms_werte), nicht neu getestet; kein Befund.
**Implementierer:** keine weiteren Einwaende.

## Herkunft der Vorbedingungen

- Aktivierung `AMPEL_LESER`: per `monkeypatch.setattr(app.ampel, ...)` im Test selbst erzeugt (Vorbedingung im Test geprueft, AC-5 assertet "Schalter nicht umgelegt").
- Ort-Hoehe 1800 m / Nullgradgrenze 2100 m: Testdaten in tests/tdd/test_2799_s7b2f1_vorarbeit.py, Vorbedingung per assert auf Versand-Token (`FZ+300@8`) abgesichert.
- Telegram-Tagesaggregat: Fixture `_lauf` aus test_2799_s7b2c_telegram_sms.py, Vorbedingung (Nullgrad-Teil aus Tageswert vorhanden) im Test assertet.
- Goldens und FREIGABE.json: unveraendert aus Repository, kein Neuschreiben.

## Verdict
VERDICT: VERIFIED
Tests: 510 Punkte + 13 (s7b2f1, sms-golden) gruen, 0 Fehler; Mutationen 8/8 gefangen; Findings: F001 LOW (uebernommen).

## Geprüfte Dateien

- sha256:800a5872eabefcc285d8f9311b151a9e777d94cd98c765f84738afbb947ccd1e  src/output/renderers/narrow.py
- sha256:f80dac4e9090b0b97fc69efc7329118d6a4c0e92e29c698a664627a2ed53c5a8  src/services/placements_view_service.py

## Prüfbasis

- base: ff804b06c18116641007bbe624c99650181d75f6
- blob:ec1a24867b540d62b6d6b08abc3f83ec58e25e4d  src/output/renderers/narrow.py
- blob:24cb32bed7e2ab21fe427f7224ce198ae7af630f  src/services/placements_view_service.py
- fp:2c439bbd6ad57384e7bf888bf6433d154993e2e992e0847c9abf52bbc0a98e86  src/output/renderers/narrow.py
- fp:3e3c972dc17791247eb7f43ff4c7e667b27853b2b45b580d4cb095d891088439  src/services/placements_view_service.py
