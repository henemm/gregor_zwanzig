# Adversary Dialog — feat-2799-s7b2c-telegram-sms
Spec: docs/specs/modules/feat_2799_s7b2c_telegram_sms.md
Datum: 2026-12-03 18:29

## Checkliste
- [x] **Input:** Trip-Briefing mit bezugsbereinigter Ampel (`bezug_m`), Stundenwerten für Nullgrad- und Schneefallgrenze; zur Laufzeit gepatchtes `AMPEL_LESER`.
- [x] **Output:** SMS und Premium-SMS mit `FZ+250@14`, `SL-120`; Telegram-Tagesfuß mit relativem Wert und absolutem Wert in Klammern; ohne Bezug SMS mit `*`-Marker, Telegram mit Hinweistext. Ohne Patch: alle Ausgaben byte-gleich.
- [x] **Side effects:** keine, keine Datenmigration, keine neuen Alarme.
- [x] **AC-1:** Given `AMPEL_LESER` ohne Nullgradgrenze und Schneefallgrenze (Stand bis S7b2f) / When Trip-SMS, Premium-SMS und Telegram erzeugt werden / Then sind alle Ausgaben byte-gleich zum Stand vor dem Teil (Gesamt-AC-22), und kein Golden wird neu geschrieben
- [x] **AC-2:** Given Trip mit höchster Stelle 2400 m und Nullgradgrenze 2650 m, `AMPEL_LESER` zur Laufzeit um die beiden Metriken erweitert / When Trip-SMS und Premium-SMS in DE und EN erzeugt werden / Then enthält die Token-Zeile `FZ+250@{h}` mit der Stunde des schärfsten Werts, Premium-SMS ist identisch, und DE und EN sind gleich
- [x] **AC-3:** Given Schneefallgrenze 2280 m bei höchster Stelle 2400 m, aktiv, mehrere Stundenwerte im Tagesfenster, darunter ein Wert `<= 0` / When die SMS erzeugt wird / Then lautet das Token `SL-120` ohne Stunde, der Wert ist der schärfste Stundenwert des Tagesfensters (Werte `<= 0` gefiltert), und ohne Stundenwerte gilt der Tageswert
- [x] **AC-4:** Given Nullgradgrenze 2300 m bei höchster Stelle 2400 m und Vorlage mit gelb unter 300, orange unter 0, rot unter −300 / When SMS, Premium-SMS und Telegram erzeugt werden / Then lautet das SMS-Token `FZ-100` und die Hervorhebung ist orange (gleiche Stufe wie in der Mail, Gesamt-AC-1)
- [x] **AC-5:** Given aktiv, aber ohne bekannte Höhe (`bezug_m` fehlt) / When SMS, Premium-SMS und Telegram erzeugt werden / Then lauten die SMS-Token `FZ2650*@14` und `SL2280*` (absoluter Wert, Marker `*` direkt hinter dem Wert, ungefärbt, Token entfällt nicht), und der Telegram-Tagesfuß zeigt „0°C-Grenze keine Höhe bekannt, nicht bewertet“ bzw. „Freezing level no elevation known, not rated“
- [x] **AC-6:** Given Telegram-Tagesfuß, aktiv mit Bezug 2400 m, Nullgradgrenze 2650 m und gewählter Schneefallgrenze 2280 m / When der Telegram-Text DE und EN erzeugt wird / Then zeigt der Fuß den Text von `fmt_bezug_wert` („+250 m über höchster Stelle (2650 m)“ bzw. „+250 m above highest point (2650 m)“) und einen Teil Schneefallgrenze mit „−120 m unter höchster Stelle (2280 m)“ (U+2212); ist die Schneefallgrenze nicht gewählt, entfällt dieser Teil
- [x] **AC-7:** Given aktiv mit Bezug, Telegram-Kurzübersicht und Stundentabelle / When der Telegram-Text erzeugt wird / Then zeigen die Zellen den absoluten Wert, und `@h` steht nur an Hälften der relativen Stufe gelb oder schlechter (bereinigte Ampel), ohne dass dafür Code geändert wurde
- [x] **AC-8:** Given Orte-SMS, die `build_token_line` teilt, ohne Patch / When der Orte-Golden-Lauf erfolgt / Then bleibt die Orte-SMS byte-gleich zum Bestand
- [x] **AC-9:** Given eine SMS mit Marker `*` / When die Token-Zeile geprüft wird / Then ist `*` weder ein `!` (Warn-Block) noch ein `?` (Datenlücke), steht höchstens einmal je Token direkt hinter dem Wert, und die SMS bleibt im GSM-7-Zeichensatz mit unveränderter Länge plus je ein Zeichen

## Dialog

### Runde 1
**Adversary:**
Tests (benannte Dateien, Output docs/artifacts/feat-2799-s7b2c-telegram-sms/adversary-test-output.txt): s7b2c (16), Goldens SMS/Telegram/Orte, s7b2a, s7b2b, profil_ampel_kette und die 5 angepassten Dateien: alle gruen, 0 failed. Die 5 angepassten Testdateien: Diff zeigt nur `ampel=AMPEL_ALLGEMEIN` an `_tg_day_footer`-Aufrufen, keine Zusicherung geschwaecht. Kein Golden neu geschrieben (git status).
Code reference: src/output/tokens/builder.py:321 (FZ aktiv, faerbt_an("sms")), src/output/tokens/builder.py:288 (Marker *), src/output/tokens/builder.py:291 (_bezug_wert), src/output/tokens/builder.py:410 (_sl_bezug), src/output/renderers/narrow.py:292 (_tg_bezug_teil), src/output/renderers/narrow.py:399 (Fuss-Gate), src/output/renderers/sms_trip.py:477 (SL-Stundenreihe), src/output/tokens/dto.py:78 (snowfall_limit_hourly).
Mutationen (String-Ersetzung, Sicherung im Scratchpad, je diff-identisch zurueck): (1) faerbt_an-Bedingung FZ und SL entfernt -> AC-1 rot; (2) Vorzeichen -> AC-2 rot; (3) Bezug nicht runden (builder und narrow) -> KEIN Test rot (F003); (4) <=0 nicht filtern -> AC-3 rot; (5) Marker weg -> AC-5 rot; (6) ! statt * -> AC-5 rot; (7) ASCII-Minus im Fuss -> AC-4 rot; (8) SL-Teil unabhaengig von Metrikwahl -> AC-6 rot; (9) EN-Schluessel schneefallgrenze_bezug entfernt -> KEIN Test rot, auch nicht Katalog-Paritaetsratsche (F002); EN-Schluessel nullgradgrenze_bezug entfernt -> AC-5 rot.
Zusatzmutationen: SL-Stundenreihe verwerfen -> rot; Tageswert vor Stunden -> rot; telegram-Gate True -> rot; Fuss ohne-Bezug-Hinweis weg -> rot; FZ ohne Bezug Tiefstwert->erster -> rot. UEBERLEBT: schaerfster Wert -> min (builder, narrow), schaerfster -> erster Wert (narrow), SL ohne Bezug Tageswert/Stundenreihe vertauscht, Tageswert <=0 nicht filtern (F001, F004).
Sonde: aktiv mit Bezug, Tageswert Schneefallgrenze 0, keine Stundenwerte: SMS zeigt `SL-2400`, Telegram/Mail lassen den Teil weg (F001).
**Implementierer:** (Developer-Hinweise a bis e geprueft: a Fuss-Gate telegram_stunde bestaetigt (narrow.py:399); b gruen -> fruehestes Stunde (Sonde: FZ+400@4 bei 2800@4/2700@14), Mail-Parite, aber nirgends getestet; c, d, e bestaetigt.)

### Runde 2
**Adversary:**
Nachpruefung der Ueberlebenden: Mutation `werte[0]`/`min(werte)` in narrow.py:300 und `min(samples)` in builder.py:291 faerben keinen Test rot, weil jeder Test nur Wert-Mengen hat, in denen der schaerfste Wert zugleich der Tiefstwert und der einzige nicht-gruene ist; die Spec-Zusicherung "Stunde des schaerfsten Werts bei mehreren Stunden" (AC-2) ist so nur fuer genau einen Nicht-Gruen-Wert geprueft. Bezug 2400.5/Wert 2651 liefert FZ+251 in SMS und Telegram konsistent (Rundung wirkt, ist aber nur an Halbwerten unterscheidbar, daher Mutation 3 praktisch aequivalent ausser an Halbwerten).
Code reference: src/output/tokens/builder.py:410, src/output/renderers/narrow.py:300, src/output/renderers/sms_trip.py:477, src/output/tokens/dto.py:78.
**Implementierer:** offen, siehe Verdict (Rueckgabe an Main Context).

### Runde 3 (Fix-Runde, Re-Pruefung F001 bis F005)
**Adversary:**
Testdatei-Diff: nur Zusaetze (Parameter `vorlage` in `_lauf`, 7 neue Tests), keine bestehende Zusicherung geaendert. Die 5 angepassten Altdateien unveraendert gegenueber Runde 1 (nur `ampel=AMPEL_ALLGEMEIN`). Benannte Tests: alle gruen (Output adversary-test-output.txt, -v).
Code reference: src/output/tokens/builder.py:410 (_sl_bezug, Tageswert <= 0 verworfen: F001 behoben), src/output/tokens/builder.py:291 (_bezug_wert), src/output/renderers/narrow.py:300 (schaerfster Wert Fuss), src/output/renderers/sms_trip.py:477 (SL-Stundenreihe), src/output/tokens/dto.py:78 (snowfall_limit_hourly).
Code reference: src/output/tokens/builder.py:413
Code reference: src/output/renderers/narrow.py:300
Code reference: src/output/renderers/sms_trip.py:477
Code reference: src/output/tokens/dto.py:78
Mutationen selbst wiederholt (eigenes Skript mit eigener Sicherung, je diff-identisch zurueck): vorher ueberlebend, jetzt ALLE rot: Bezug nicht runden builder (test_f003) und narrow (test_f003); EN-Schluessel schneefallgrenze_bezug weg (test_f002 en); schaerfster -> min builder und narrow (test_f004); schaerfster -> erster Wert builder (AC-2/AC-3) und narrow (test_f004); SL ohne Bezug Tageswert/Stunden vertauscht (test_f005); Tageswert <=0 nicht filtern (test_f001). Stichprobe 1, 2, 5, 7, 8: weiter rot.
Hinweis: Das Skript im geteilten Scratchpad (mut.py) wurde waehrend der Pruefung ueberschrieben (zweiter Prozess); Quelldateien danach per Inhaltspruefung als unveraendert bestaetigt, eigene Mutationen laufen mit separatem Verzeichnis.
Restpunkt (akzeptiert): AC-4 "orange" in der SMS nur ueber ampel_stufe, da SMS-Token keine Farbe tragen (Spec-Wortlaut).
**Implementierer:** F001 bis F005 behoben, 7 Tests ergaenzt.

### Runde 4 (ADR-0127-Refactor)
**Adversary:**
Refactor geprueft: Tageswert-Filter jetzt ueber `messwerte` (SimpleNamespace), Fuss mit Schleife ueber AMPEL_RELATIV (Tupel, feste Reihenfolge Nullgrad, Schneefallgrenze), Katalogschluessel `telegram.fuss.{mid}_bezug` in de/en. Benannte Tests inkl. Ratsche test_ein_katalog_eine_verarbeitung_ratsche: alle gruen, Goldens byte-gleich, kein Golden neu geschrieben.
Code reference: src/output/tokens/builder.py:413
Code reference: src/output/renderers/narrow.py:398
Code reference: src/output/renderers/sms_trip.py:477
Code reference: src/output/tokens/dto.py:78
Mutationen (eigenes Verzeichnis adv_r4, diff-identisch zurueck): F001 Filter umgehen -> rot; EN-Schluessel snowfall_limit_bezug weg -> rot; Fuss schaerfster->min -> rot; Schneefallgrenze unabhaengig von Wahl -> rot (AC-6 und Ratsche).
F006 MEDIUM edge_case/Testluecke, src/output/renderers/narrow.py:395-396: Zusatzbedingung `and not faerbt_an("telegram_stunde","freezing_level")` entfernen -> ALLE Tests gruen, obwohl der aktive Fuss dann Nullgrad doppelt zeigt (Sonde: ['0°C-Grenze 2650 m ', '0°C-Grenze +250 m ueber hoechster Stelle (2650 m) ', 'Schneefallgrenze ...']). AC-6 prueft nur Teilstring. Fix: Test `tg.count("0°C-Grenze") == 1` (de) bzw. "Freezing level" (en) im aktiven Fuss.
F007 LOW, src/output/renderers/narrow.py:398: Reihenfolge der Bezugsteile (reversed(AMPEL_RELATIV)) unbewacht, Mutation ueberlebt. Fix: Test auf Index Nullgrad < Schneefallgrenze.
**Implementierer:** offen.

### Runde 5 (Re-Pruefung F006/F007)
**Adversary:**
Produktivcode gegenueber Runde 4 per diff unveraendert (builder.py, narrow.py, sms_trip.py, EN-Katalog). Neuer Test test_f006_f007_...[de/en] ist ein reiner Zusatz, keine bestehende Zusicherung geaendert. Benannte Tests inkl. Ratsche und Goldens: 273 passed, 0 failed.
Mutationen (Sicherung adv_r5, diff-identisch zurueck): Zusatzbedingung entfernt -> rot (test_f006_f007 de und en); reversed(AMPEL_RELATIV) -> rot (test_f006_f007 de und en); Stichprobe Marker weg -> rot.
Code reference: src/output/tokens/builder.py:413
Code reference: src/output/renderers/narrow.py:398
Code reference: src/output/renderers/sms_trip.py:477
Code reference: src/output/tokens/dto.py:78
**Implementierer:** F006/F007 durch Test abgesichert.

## Herkunft der Vorbedingungen

Vorbedingungen: gepatchtes AMPEL_LESER (monkeypatch im Test, Laufzeit); Bezug bezug_m aus stage_stats.max_elevation_m des Test-Trips; Stundenwerte aus Testfixture (_segment/_nacht). Kein Produktivdaten-Bezug.

## Verdict
- Runde 5: F001 bis F007 behoben bzw. durch Tests abgesichert, alle Mutationen rot, 273 passed.

VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:d76fdc0e57ac9b28f843235e1ec5361e0f1c98fc370b94b6354c5c844d4cc113  src/output/tokens/builder.py

## Prüfbasis

- base: b6d979b80a813d68a60ea86147f5ffe3dd02b58b
- blob:13b0209d7094287ab708f173ee50cba68662d14c  src/output/tokens/builder.py
- fp:7d3fdb4bfc39a889e6b73db6d49904264647bb1669661e1915d8d2f7e736cb5a  src/output/tokens/builder.py

## Geprüfte Dateien

- sha256:d76fdc0e57ac9b28f843235e1ec5361e0f1c98fc370b94b6354c5c844d4cc113  src/output/tokens/builder.py

## Prüfbasis

- base: b6d979b80a813d68a60ea86147f5ffe3dd02b58b
- blob:13b0209d7094287ab708f173ee50cba68662d14c  src/output/tokens/builder.py
- fp:7d3fdb4bfc39a889e6b73db6d49904264647bb1669661e1915d8d2f7e736cb5a  src/output/tokens/builder.py

## Geprüfte Dateien

- sha256:64390d66b33a56c9d0725ba0b5e52d30faf3db736649e0413f9717934390d80d  src/output/renderers/narrow.py
- sha256:8cc272706041eeb71e7d36e0347daabfd5991b28617a5167223faa18ca90fcbf  src/output/renderers/sms_trip.py
- sha256:d76fdc0e57ac9b28f843235e1ec5361e0f1c98fc370b94b6354c5c844d4cc113  src/output/tokens/builder.py
- sha256:6bef9bef280492f9c3447b7b2ac437448cf855fbecfb400de2fe22ce5a09d8be  src/output/tokens/dto.py

## Prüfbasis

- base: b6d979b80a813d68a60ea86147f5ffe3dd02b58b
- blob:85b10252b6cea777bf88f2049ad7fc176c1cfd14  src/output/renderers/narrow.py
- blob:ac46e9cca85f284018d61c3c0c15f3575d54df1c  src/output/renderers/sms_trip.py
- blob:13b0209d7094287ab708f173ee50cba68662d14c  src/output/tokens/builder.py
- blob:229ffb017c8f66600dcdef2cfa643e5306faaf43  src/output/tokens/dto.py
- fp:a9d11a586704a00f8155b1ac3d260a54a54bdddd2dd63a7269811a32563b84b6  src/output/renderers/narrow.py
- fp:5778cc8be1ddf83ec478411fc9bd764e65a93210a963827d00d335cde72fcd8a  src/output/renderers/sms_trip.py
- fp:7d3fdb4bfc39a889e6b73db6d49904264647bb1669661e1915d8d2f7e736cb5a  src/output/tokens/builder.py
- fp:ca14fb09fef794720dca0931d98bfa3824d5043bcbff329fd4a7d50d2fcad514  src/output/tokens/dto.py

## Geprüfte Dateien

- sha256:3ea41d414821785cc0a5158b583139864c12860e1864e23c3de6a113c07e2053  src/output/renderers/narrow.py
- sha256:8cc272706041eeb71e7d36e0347daabfd5991b28617a5167223faa18ca90fcbf  src/output/renderers/sms_trip.py
- sha256:eacd09399378067061b00619089d2d7d6648a0660664c45bf575a3fa35e5012b  src/output/tokens/builder.py
- sha256:6bef9bef280492f9c3447b7b2ac437448cf855fbecfb400de2fe22ce5a09d8be  src/output/tokens/dto.py

## Prüfbasis

- base: b6d979b80a813d68a60ea86147f5ffe3dd02b58b
- blob:b2f79352597ab49cdc7d6118d27fdf45b8d36c0a  src/output/renderers/narrow.py
- blob:ac46e9cca85f284018d61c3c0c15f3575d54df1c  src/output/renderers/sms_trip.py
- blob:4ba603a419e5ebb5e95d7f1d5b2f42edc4c910ad  src/output/tokens/builder.py
- blob:229ffb017c8f66600dcdef2cfa643e5306faaf43  src/output/tokens/dto.py
- fp:471e09b6967f1d5b4ffea1af95eee75757baca0e4fc428cd0a516752fb1d19c4  src/output/renderers/narrow.py
- fp:5778cc8be1ddf83ec478411fc9bd764e65a93210a963827d00d335cde72fcd8a  src/output/renderers/sms_trip.py
- fp:be66187169bfbe090d011e0cf2ac131e064966300c5b4da4bfd9716592eeedad  src/output/tokens/builder.py
- fp:ca14fb09fef794720dca0931d98bfa3824d5043bcbff329fd4a7d50d2fcad514  src/output/tokens/dto.py

## Geprüfte Dateien

- sha256:3ea41d414821785cc0a5158b583139864c12860e1864e23c3de6a113c07e2053  src/output/renderers/narrow.py
- sha256:8cc272706041eeb71e7d36e0347daabfd5991b28617a5167223faa18ca90fcbf  src/output/renderers/sms_trip.py
- sha256:eacd09399378067061b00619089d2d7d6648a0660664c45bf575a3fa35e5012b  src/output/tokens/builder.py
- sha256:6bef9bef280492f9c3447b7b2ac437448cf855fbecfb400de2fe22ce5a09d8be  src/output/tokens/dto.py

## Prüfbasis

- base: b6d979b80a813d68a60ea86147f5ffe3dd02b58b
- blob:b2f79352597ab49cdc7d6118d27fdf45b8d36c0a  src/output/renderers/narrow.py
- blob:ac46e9cca85f284018d61c3c0c15f3575d54df1c  src/output/renderers/sms_trip.py
- blob:4ba603a419e5ebb5e95d7f1d5b2f42edc4c910ad  src/output/tokens/builder.py
- blob:229ffb017c8f66600dcdef2cfa643e5306faaf43  src/output/tokens/dto.py
- fp:471e09b6967f1d5b4ffea1af95eee75757baca0e4fc428cd0a516752fb1d19c4  src/output/renderers/narrow.py
- fp:5778cc8be1ddf83ec478411fc9bd764e65a93210a963827d00d335cde72fcd8a  src/output/renderers/sms_trip.py
- fp:be66187169bfbe090d011e0cf2ac131e064966300c5b4da4bfd9716592eeedad  src/output/tokens/builder.py
- fp:ca14fb09fef794720dca0931d98bfa3824d5043bcbff329fd4a7d50d2fcad514  src/output/tokens/dto.py
