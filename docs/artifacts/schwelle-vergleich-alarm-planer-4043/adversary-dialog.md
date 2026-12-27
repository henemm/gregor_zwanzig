# Adversary Dialog — schwelle-vergleich-alarm-planer-4043
Spec: docs/specs/fast/schwelle-vergleich-alarm-planer-4043.md
Datum: 2026-12-27 01:32

## Checkliste
- [x] **AC-1:** Given Vortags-Abweichungen der Temperatur um ±1,5 Grad und des Regens um ±1,0 mm (knapp unter, genau auf, knapp über), When die Vortags-Zeile ohne Metrik-Auswahl gebildet wird, Then ist der Text für jeden Wert derselbe wie vor dem Umbau. — Beleg: Code reference: src/services/day_comparison.py:212
- [x] **AC-2:** Given ein Briefing-Niederschlag knapp unter, genau auf und knapp über 0,5 mm sowie fehlend, When der Radar-Alarm prüft, ob der Regen im Briefing angekündigt war, Then ist das Ergebnis dasselbe wie vor dem Umbau. — Beleg: Code reference: src/services/trip_alert.py:2634
- [x] **AC-3:** Given Regen um 5 mm und Wind um 40 km/h (knapp unter, genau auf, knapp über), When der Report-Planer den Trend-Hinweis bildet, Then ist der Hinweis für jeden Wert derselbe wie vor dem Umbau. — Beleg: Code reference: src/services/trip_report_scheduler.py:398
- [x] **AC-4:** Given eine im Katalog geänderte Grenze, When dieselbe Vortags-Zeile, Alarm-Prüfung oder derselbe Trend-Hinweis gebildet wird, Then folgt das Ergebnis dem Katalog statt einer Zahl im Dienst. — Beleg: Code reference: src/app/metric_catalog.py:1453
- [x] **AC-5:** Given der Stand nach dem Umbau, When die Ratsche „ein Katalog, eine Verarbeitung" läuft, Then ist sie grün mit 0 SCHWELLE-Funden in den drei Dateien und entsprechend gesenktem Höchststand. — Beleg: Code reference: tests/unit/ein_katalog_ausnahmen.json:171

## Dialog

### Runde 1
Runde 1 (Adversary): Tests gruen: 100 passed (test_4043, Ratsche, test_notification_service) plus 78 passed (Ratsche+4043+metrik_listen-Waechter). Hoechststand 231 in tests/unit/ein_katalog_ausnahmen.json:171 und HOECHSTSTAND konsistent; Ratsche nach Rebase gruen. Code gelesen: src/app/metric_catalog.py:1453, src/output/metric_format.py:457, src/services/day_comparison.py:212, src/services/trip_alert.py:2634, src/services/trip_report_scheduler.py:398 (Import in eigener Zeile, strip-gleich der Ausnahme).
Wache (tests/unit/test_notification_service.py:197-225): Ausnahme zeilengenau per line.strip() in frozenset. Mutationen (String-Ersetzung, Sicherung im Scratchpad, diff -q identisch, git status nur .claude/gate-events.jsonl): (M1) Wache laesst jede Zeile mit Praefix 'from output.metric_format' durch -> test_widened_metric_format_import_is_caught rot. (M2) Wache ignoriert alle Zeilen mit 'output' -> 5 rot. (M3) echter Scheduler-Import erweitert um ', wort_x' -> test_scheduler_has_no_output_imports rot. (M4) echter Scheduler bekommt zusaetzlich 'from output.renderers.trip_report import TripReportFormatter' -> rot. Katalog/Verarbeitung: '>'->'>=' in trend_notiz_spuerbar (5 rot), BRIEFING 0.5->0.6 (2 rot), wind 40->41 (3 rot). Alle gefangen.

### Runde 2
Runde 2 (Belege je AC):
Code reference: src/services/day_comparison.py:212 (AC-1 vortag_richtung statt fester Zahlen, Mutation >= gefangen)
Code reference: src/services/trip_alert.py:2634 (AC-2 briefing_regen_angekuendigt im Alarm-Pfad)
Code reference: src/services/trip_report_scheduler.py:398 (AC-3 trend_notiz_spuerbar, Import-Zeile von der Wache zeilengenau erlaubt)
Code reference: src/app/metric_catalog.py:1453 (AC-4 Grenzen als Katalogdaten, Mutationen 0.6 und wind 41 gefangen)
Code reference: src/output/metric_format.py:457 (AC-4 Verarbeitung liest Katalog)
Code reference: tests/unit/ein_katalog_ausnahmen.json:171 (AC-5 hoechststand 231, Ratsche gruen)

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Vorbedingungen: echte Funktionen (_summarize_legacy, _trend_note, briefing_regen_angekuendigt, echte Scheduler-Quelle als Text fuer die Wache); keine Mocks; Mutationen auf Katalogdaten bzw. Wachen-Code.

## Verdict
**VERIFIED**

AC-1..5 bewiesen, Wache beisst bei Renderer-/Transport- und erweiterten metric_format-Importen; 7 Mutationen gefangen, keine Befunde.

## Verdict
**VERIFIED**

AC-1..5 bewiesen, Wache beisst; 7 Mutationen gefangen, keine Befunde.

## Geprüfte Dateien

- sha256:25989bc6840eb7637c22759833ddbf44824716ef1db68029dbe1d812af729ff8  src/app/metric_catalog.py
- sha256:dd7c3e327aaaa95d083b30f7cdb5c2f137292cad28ff2c27ac5bad6fef83636a  src/output/metric_format.py
- sha256:f1c5201447599ee8102e6e144b38c7900304f61862d2d8a988bdc0036d824fa0  src/services/day_comparison.py
- sha256:2d51ab516428f3ed6f93e3d2647d1511bd933be4020e8db6ef7b457dc8490b2e  src/services/trip_alert.py
- sha256:26b91282374dd5db117cfc9e32369b64c7dfe3afc170300e967e2e69af099026  src/services/trip_report_scheduler.py
- sha256:ac91ecf2d80cf1bedf8c0299f24e4d4ecc1ab64a0ce4866a777ba2f1ef81b33e  tests/unit/ein_katalog_ausnahmen.json

## Prüfbasis

- base: 70177d0e93cfe4f025a0bf996eb249a47cf804b2
- blob:93bb54d9132062e877a7439560cddd7320e1f8bf  src/app/metric_catalog.py
- blob:30ff61a76fe8363a129741165ad77838e1403e41  src/output/metric_format.py
- blob:097ab6e62d38c61f6fb4f28648496afa3a488115  src/services/day_comparison.py
- blob:971f46f0937819e74da10118833f24da1f58eab8  src/services/trip_alert.py
- blob:949f1fd133c1f98c34d33a51f0f66a753ea03d34  src/services/trip_report_scheduler.py
- blob:ad6d27ac293fd6782b95b881519b2562b8d517b7  tests/unit/ein_katalog_ausnahmen.json
- fp:fded30c59f5b19e54bc307a12cca72465d0ab055b34c20ddc54fece7493971da  src/app/metric_catalog.py
- fp:7f48d19f142a9af627d44e470a4d6cd69dca03068968cf0770704fefe5d1913f  src/output/metric_format.py
- fp:fb030c8705c27ed891d72b002756815eda439bb90ecc4f7441d0db20d3e0e2fc  src/services/day_comparison.py
- fp:9e3b3556046a1f02b0ac58c42dc3afc912068af15dadcef38d161b294a04c094  src/services/trip_alert.py
- fp:f099a1ebb9fff921ad643f3bfaf95afd3bebd94b581bb766757099ed53a50b71  src/services/trip_report_scheduler.py
- fp:5fa5ccf8b9fab87d42c4b2023a66374bcf4ffdae5508f4c604b1583db9347b46  tests/unit/ein_katalog_ausnahmen.json
