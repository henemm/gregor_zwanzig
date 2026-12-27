# Adversary Dialog — orte-mail-metric-format
Spec: docs/specs/fast/orte-mail-metric-format-4079.md
Datum: 2026-12-27 05:33

## Checkliste
- [x] **AC-1:** Given ein Tageswert (Wind, Niederschlag, Bewölkung, Sonne) einer Einfach-Spalte, When `metric_format.tageswort` und die Ausblick-Zelle aufgerufen werden, Then ist der Text zeichengleich zum Stand vor dem Umbau und für eine Größe ohne Wortform `None` (Rückfall Zahl). — Beleg: 686 KB Ausgabe byte-identisch
- [x] **AC-2:** Given Ausblick-Spalten (Roh, Einfach, Gewitter, Niederschlagsart, fehlender Wert), When `outlook_zellentext` und `outlook_zellen` rendern, Then bleiben Text, HTML, Telegram und ASCII zeichengleich zum Stand vor dem Umbau. — Beleg: 686 KB Ausgabe byte-identisch
- [x] **AC-3:** Given eine Stundenspalte im Einfach-Modus, When die Stundenzellen der Orte-Mail (HTML, Klartext, Telegram) gebaut werden, Then bleibt jede Zelle zeichengleich; Roh-Spalten bleiben `None`. — Beleg: 686 KB Ausgabe byte-identisch
- [x] **AC-4:** Given die Ratsche „Ein Katalog, eine Verarbeitung“, When sie läuft, Then meldet sie in den drei Dateien keinen Fund mehr für `_friendly_outlook_text`, `format_outlook_value`, `_hour_einfach_text`, `_friendly_overview_html`, `_plain_metric_cell`; Ausnahmeliste und Höchststand sind um genau diese Funde gesenkt. — Beleg: 686 KB Ausgabe byte-identisch
- [ ] **AC-5 (nachgelagert):** Given Staging nach dem Merge, When eine echte Orte-Mail zugestellt und mit den Mail- Validatoren geprüft wird, Then bestehen sie (Exit 0) mit unverändertem Inhalt. — NACHGELAGERT

## Dialog

### Runde 1
Tests und Differentialvergleich. Testlauf mit 12 benannten Dateien (Ausgabe docs/artifacts/orte-mail-metric-format/adversary-test-output.txt): alle grün, 0 Fehler.
Differentialtest alt (git archive HEAD) gegen neu: Ausblick-Text, outlook_zellen in vier Ausgabearten, Stundenzelle html/text/telegram, alle Einfach-fähigen Kennungen plus temperature/thunder/snowfall_limit, de/en, friendly an/aus, 20 Werte inkl. None, -0.3 und Grenzwerten: 686 KB Ausgabe byte-identisch. Einziger Unterschied: Warn-Logzeile (Funktionsname), kein Nutzertext.
Code reference: src/output/metric_format.py:711 (tageswort)
Code reference: src/output/metric_format.py:724 (ausblick_zelle)
Code reference: src/output/metric_format.py:752 (ausblick_zahl_text)
Code reference: src/output/metric_format.py:763 (stunden_einfach)
Code reference: src/output/renderers/compare_outlook_metric_ids.py:365 (outlook_zellen)
Code reference: src/output/renderers/comparison.py:641 (tageswort-Aufruf)
Code reference: src/output/renderers/email/compare_html.py:1295 (stunden_einfach-Aufruf)

### Runde 2
Mutations-Gegenprobe per String-Ersetzung mit externer Sicherung, danach per diff identisch. Gefangen: M1 tageswort ohne None-Rückfall; M2 stunden_einfach ohne html-Zweig (8 Tests); M3 ausblick_zelle ohne wertart=tag (2); M4 ausblick_zahl_text NO_VALUE zu "0" (nur ältere Tests test_3936/test_2799_s7b2e, nicht test_4079); M5 outlook_zellen ohne ascii (2); M6 outlook_zellentext ignoriert Einfach (4); M9 hour_cell_texts ohne telegram-Flag (1); Ratsche rot bei Höchststand 203 und bei compare_html 4 statt 3.
F001 MEDIUM, NICHT gefangen: M7 _uebersicht_einfach_html reicht lang nicht durch, M8 hour_cell_texts reicht lang nicht an stunden_einfach, M10 _friendly_overview_text reicht lang nicht durch. Kein Test der 12 Dateien prüft die Sprachdurchreichung an den Aufrufern (Wirkstelle); test_4079 prüft lang nur direkt an metric_format.
Code reference: src/output/renderers/email/compare_html.py:903
Code reference: src/output/renderers/email/compare_html.py:1296
Code reference: src/output/renderers/comparison.py:641

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Keine unbewiesenen Vorbedingungen: Referenzstand ist der Basiscommit (git archive HEAD), selbst ausgeführt und verglichen; AC-5 (Staging nach Merge) bleibt offen und nicht geprüft.

## Verdict
**VERIFIED**

Alle AC-1..4 belegt (Differentialtest byte-gleich, 12 Testdateien grün, Ratsche konsistent: 202, Ausnahmen -11). AC-5 offen (Staging). F001 (MEDIUM): Sprachdurchreichung lang an drei Aufrufern ungetestet (Mutationen M7/M8/M10 überleben) — Nachtest empfohlen, kein Verhaltensfehler.

## Verdict
**VERIFIED**

AC-1 bis AC-4 belegt: Differentialtest alt gegen neu byte-identisch, 12 Testdateien grün, Ratsche konsistent (202, compare_html 3). AC-5 bleibt offen (Staging nach Merge). Finding F001 MEDIUM: Sprachdurchreichung lang an drei Aufrufern ist ungetestet (Mutationen M7, M8, M10 überleben); Verhalten selbst ist unverändert, Nachtest empfohlen.

## Geprüfte Dateien

- sha256:53073feb820b56eeab5630e3ccd84319b1a7758ff8f7448d55270c6fd45fd874  src/output/metric_format.py
- sha256:5c1d74730c1c566146c4a38851a4ff1efa9b991e423c64033b13ef51cb4e5705  src/output/renderers/compare_outlook_metric_ids.py
- sha256:544fdb309acdc6a5e54f93c8311d47f270c05bd952c845a03be186f711beb19d  src/output/renderers/comparison.py
- sha256:2ab137db3bcb3afe81cb2226896471d929ca0c01949f9dcc540592ed65e49079  src/output/renderers/email/compare_html.py

## Prüfbasis

- base: fd9c66da682e00a703441c18ccbbd516fa3e3cd6
- blob:b6b849236a602e71618af36e76cfe070a7145c93  src/output/metric_format.py
- blob:8e3a0a4fd42327b541b8a79b189ceb9c9226a7ce  src/output/renderers/compare_outlook_metric_ids.py
- blob:ee794695b9a76af94872a35e1985a85788946edf  src/output/renderers/comparison.py
- blob:08a1daecc896ff4a73357b80de9dc6c3cfaab0e3  src/output/renderers/email/compare_html.py
- fp:d112d251bf2da43bc6ee43743d5edd426f89857411c67ab0edc8ea600c8b4632  src/output/metric_format.py
- fp:b3a9c443fc68b70b18815310101273263204d3e71b621c30ad359b7802fc447d  src/output/renderers/compare_outlook_metric_ids.py
- fp:3506050a5440ff226a98ad12f50cc22f34297215f6e49e081389e8150cdecbaf  src/output/renderers/comparison.py
- fp:3b7affd5b3076755585d3b8f516e41f0adcad3a7b34ee9ee56e28dbab26760f9  src/output/renderers/email/compare_html.py
