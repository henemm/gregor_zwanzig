# Adversary Dialog — feat-2799-s7b2f-aktivierung
Spec: docs/specs/modules/feat_2799_s7b2f1_vorarbeit.md
Datum: 2026-12-04 10:08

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
**Adversary:** Runde 1, Tests und Mutationen.
Tests (benannte Dateien, Ausgabe in adversary-tests-1.txt / -2.txt): Neue Testdatei, Telegram-Briefing-Golden, Text-Report-Golden, Test 912, Test Leere-Metrik-Auswahl, SMS-Golden, test_2799_s7b2a bis s7b2e, test_placements_* (Endpoint, jede_metrik, aufloesung, fixpunkt): alle gruen, keine Fehler.
Golden-Dateien: `git status tests/golden` zeigt nur die Testdatei test_text_report_golden.py als geaendert, keine Golden-Datei, FREIGABE.json unveraendert.
Mutationen (String-Ersetzung, Sicherung im Scratchpad bak/, danach Byte-Vergleich identisch; Ausgaben mutation-*.txt):
- M1 `bezug_fuer(ort.location)` -> `None`: ROT (AC-1: Vorschau None != Versand FZ+300@8).
- M2 Rueckfallwert in `_tg_day_footer` weglassen: ROT (AC-3 de/en und AC-4-Vorbedingung).
- M3 Rueckfall auch fuer snowfall_limit (rep_freeze fuer alle): ROT (AC-4 und AC-3-Gegenprobe).
- M4 Rueckfall ueberschreibt Stundenwerte: ROT (Gegenprobe AC-3 Zeile 140, dazu test_2799_s7b2c).
- M5 Bezug ganz entfernen (`ampel` statt `ampel_mit_bezug`): ROT (AC-1).
- M6 Rueckfall nie: ROT (AC-3).
Keine Mutation blieb unentdeckt.
Wirkung am Nutzerpfad: Fixture-Bezuege gepruefte Wirkung bei gepatchtem AMPEL_LESER: Telegram-Fixture zeigt mit Patch `0°C-Grenze +1000 m ueber hoechster Stelle (2800 m)` (Ausgabe aendert sich, Bezug wirkt); Text-Report-Fixture: SL 1800 -> -1400 mit Patch (Bezug 3200 wirkt). Ohne Patch byte-gleich (Goldens gruen).
Code reference: src/services/placements_view_service.py:835 (Import `bezug_fuer`, `ampel_mit_bezug(ampel, bezug_fuer(ort.location))`, Zeilen 835-843)
Code reference: src/output/renderers/narrow.py:292 (`_tg_bezug_teil`, Rueckfall nur bei leeren Stundenwerten, Zeilen 292-301)
Code reference: src/output/renderers/narrow.py:408 (Aufruf in `_tg_day_footer`, Rueckfall nur fuer freezing_level, Zeilen 408-410)
**Implementierer:** (keine Rueckmeldung, Prueflauf ohne Befund)

### Runde 2
**Adversary:** Runde 2, Randfaelle.
- Rueckfall greift nur im Zweig `faerbt_an(...)`; ohne Patch bleibt absoluter Text (Zeile 400-402 narrow.py, rep_freeze nur gelesen). AC-5 durch test_ohne_patch_vorschau_und_fuss_byte_gleich (mit und ohne Stundenwerte, Hoehe und None) bewiesen.
- Ort ohne Hoehe: `bezug_fuer` liefert None, `ampel_mit_bezug` entfernt Relativmetriken; Vorschau = Versand = `FZ2100*@8` (AC-2).
- `rep_freeze` ist nur im Tagesaggregat gesetzt; Schneefallgrenze ohne Aggregat bleibt ohne Teil (AC-4), Test mit Mutation M3 belegt.
- Mandantentrennung: kein neuer Datenzugriff, Bezug aus `ort.location`; bestehender Endpoint-Test gruen.
Finding F001 (LOW, spec_violation, Doku): Spec AC-6 und Checkliste sagen, das SMS-Golden arlberg "behalte seinen Hinweisstern". Die Golden-Datei tests/golden/sms/arlberg-winter-morning.txt enthaelt `SL1800` ohne Stern, weil der Stern erst nach Umlegen des Schalters (S7b2f2) entsteht. Datei ist unveraendert und gruen; nur die Formulierung der Spec ist fuer diesen Teil ungenau. Code reference: src/output/renderers/narrow.py:292 (Bezug nur hinter Schalter). Remediation: Formulierung in S7b2f2 klaeren, kein Code-Eingriff.
Confirmations: AC-1 (placements_view_service.py:835-843, M1/M5 rot), AC-2 (gleiche Stelle, Test ohne Hoehe), AC-3 (narrow.py:408-410, M2/M4/M6 rot), AC-4 (narrow.py:410, M3 rot), AC-5 (Test ohne Patch gruen), AC-6 (Goldens gruen und unveraendert, FREIGABE.json unveraendert). Expected-Behavior Input/Output/Ohne Patch/Side effects: bestaetigt.
**Implementierer:** (keine Rueckmeldung)

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict

VERDICT: VERIFIED
Tests: 471 passed, 0 failed; 6 Mutationen alle rot gefangen; Finding F001 LOW (Doku).

## Geprüfte Dateien

- sha256:f80dac4e9090b0b97fc69efc7329118d6a4c0e92e29c698a664627a2ed53c5a8  src/services/placements_view_service.py

## Prüfbasis

- base: ff804b06c18116641007bbe624c99650181d75f6
- blob:24cb32bed7e2ab21fe427f7224ce198ae7af630f  src/services/placements_view_service.py
- fp:3e3c972dc17791247eb7f43ff4c7e667b27853b2b45b580d4cb095d891088439  src/services/placements_view_service.py

## Geprüfte Dateien

- sha256:c0d11bbbc584329bb7d2b49b1f00dc904b269a6918775a478ba89cfdb062995b  src/output/renderers/narrow.py
- sha256:f80dac4e9090b0b97fc69efc7329118d6a4c0e92e29c698a664627a2ed53c5a8  src/services/placements_view_service.py

## Prüfbasis

- base: ff804b06c18116641007bbe624c99650181d75f6
- blob:48687a0415b63d57eecca321c41b0154ae7c4427  src/output/renderers/narrow.py
- blob:24cb32bed7e2ab21fe427f7224ce198ae7af630f  src/services/placements_view_service.py
- fp:bc16c351c59efb54a073d653946537bd4c286e4f9fe3e0d9c5fe3422f1a90765  src/output/renderers/narrow.py
- fp:3e3c972dc17791247eb7f43ff4c7e667b27853b2b45b580d4cb095d891088439  src/services/placements_view_service.py
