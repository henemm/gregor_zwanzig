# Adversary Dialog — fmt-val-metric-format
Spec: docs/specs/modules/refactor_4078_fmt_val_metric_format.md
Datum: 2026-12-27 05:28

## Checkliste
- [x] **AC-1:** Given dieselben Eingaben (Metrik-Schlüssel, Wert, Modus, Zeile mit Seitenkanälen, Sprache, Ampel) / When die Zelle über `output.metric_format.fmt_val` gebildet wird / Then ist die Ausgabe Zeichen für Zeichen gleich der des bisherigen `helpers.fmt_val` (Matrix-Fixture, alle Zweige). — Beleg: Status CONFIRMED
- [x] **AC-2:** Given eine Trip-Mail (HTML und Text), eine Alarm-Mail und eine Telegram-Schmalform mit Wind, Böen, Regen, Gewitter und Windrichtung / When sie nach dem Umzug erzeugt werden / Then sind Aussehen und Inhalt jeder Zelle unverändert, die bestehenden Renderer- und Modus-Matrix-Tests bleiben ohne inhaltliche Änderung grün. — Beleg: Status CONFIRMED
- [x] **AC-3:** Given der Quelltext unter `src/` / When per AST nach der Definition `fmt_val` gesucht wird / Then liegt sie genau einmal in `src/output/metric_format.py`; weder `email/helpers.py` noch ein Renderer definiert oder re-exportiert sie. — Beleg: Status CONFIRMED
- [x] **AC-4:** Given die Funktionen der Zellformatierung in `metric_format.py` / When ihre Länge und die Modul-Importe geprüft werden / Then hat jede höchstens 50 Zeilen, und das Modul importiert auf Modulebene nichts aus `output.renderers` (kein Zirkelimport, Wächter #1365). — Beleg: Status CONFIRMED
- [x] **AC-5:** Given die Compare-Mail (`compare_html._friendly_overview_html`) und die Trip-Mail / When beide die Zelle bilden / Then rufen beide dieselbe Funktion `output.metric_format.fmt_val`; die Compare-Mail-Ausgabe ist unverändert, und ein erneutes `def fmt_val` in einem Renderer macht den Strukturtest rot. — Beleg: Status CONFIRMED
- [x] **AC-6:** Given der Katalog-Scan über `src/` und `api/` / When er mit gestrichenem `fmt_val` in `VERARBEITUNGS_FUNKTIONEN` läuft / Then sinkt VERARBEITUNG_AUSSEN um 17 (hours 2, helpers 7, html 1, plain 2, narrow 3, compare_html 2), die Ausnahmeliste ist entsprechend kleiner (nur gesenkt, nie erhöht) und `HOECHSTSTAND` steht auf dem neu erzeugten Wert (mindestens −17, also höchstens 206). — Beleg: Status CONFIRMED
- [ ] **AC-7 (nachgelagert):** Given der Stand ist auf Staging ausgeliefert / When `briefing_mail_validator.py` gegen die echte zugestellte Staging-Mail läuft / Then endet er mit Exit 0 und Briefing-, Alarm- und Telegram-Zellen sehen aus wie vorher. — NACHGELAGERT

## Dialog

### Runde 1
Runde 1 (Pruefer, Nachpruefung nach Rebase auf fd9c66da6): metric_format.py ohne Konfliktmarker, beide Gruppen vorhanden (windchill_gueltig/ist_positiv Z.1235/1244 aus #4046 und fmt_val/_z_*-Block ab Z.1353/1495), import ok, ruff sauber. Differenzlauf altes fmt_val (git archive 52abca8cf src) gegen neues: 4.844.160 Eingaben, old==new, 0 Abweichungen (910.440 gleiche Ausnahmen). Gezielte Tests (4078, 4046_formelgrenzen, Ratsche, 811-Matrix, 759, 3228 mail+compare, alert_hour_rows, thunder_origin) alle gruen, Ausgabe docs/artifacts/fmt-val-metric-format/nachpruefung-test-output.txt. HOECHSTSTAND=185 konsistent mit Spec (<=206) und Auftrag (213-28).

### Runde 2
Runde 2 (Mutations-Gegenprobe): in metric_format._z_wind Windrichtungs-Anhang per String-Ersetzung deaktiviert (if False and key == "wind"...), externe Sicherung mf_nach.bak: ROT in test_4078 (test_fmt_val_zeichengleich_wie_bestand[wind]) und test_feat_3228_windrichtung_mail (ac1_nordwind_25). Danach cmp identisch, git status sauber. Wirkung am Nutzerort (Mail-Test 3228) bewacht, nicht nur in der Fixture.

### Runde 3
Runde 3 (Bestaetigungen):
Confirmation: AC-1
Code reference: src/output/metric_format.py:1495
Evidence: Differenzlauf 4.844.160 Eingaben altes gegen neues fmt_val, 0 Abweichungen; Status CONFIRMED
Confirmation: AC-2
Code reference: src/output/renderers/alert/hours.py:172
Evidence: Renderer-, 811-, 759-, 3228-, alert_hour_rows-Tests gruen; Status CONFIRMED
Confirmation: AC-3
Code reference: src/output/renderers/email/helpers.py:1322
Evidence: keine fmt_val-Definition in helpers, Strukturtest in test_4078 gruen; Status CONFIRMED
Confirmation: AC-4
Code reference: src/output/metric_format.py:1353
Evidence: kurze Teilfunktionen, kein Modulimport aus output.renderers, Test gruen; Status CONFIRMED
Confirmation: AC-5
Code reference: src/output/renderers/email/compare_html.py:882
Evidence: Compare- und Trip-Mail rufen dieselbe metric_format.fmt_val; Status CONFIRMED
Confirmation: AC-6
Code reference: tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py:39
Evidence: HOECHSTSTAND 185, Ratsche gruen; Status CONFIRMED

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Vorbedingungen: Vergleichsstand altes fmt_val aus git archive 52abca8cf (nicht aus der Fixture); Ampel-Tabellen aus tests/fixtures/fmt_val_matrix_4078.json. AC-7 (Staging) nachgelagert, nicht Teil dieses Laufs.

## Verdict
**VERIFIED**

Zusammenfuehrung metric_format.py unbeschaedigt (beide Funktionsgruppen, ruff, Import ok); 4,84 Mio. Differenzfaelle ohne Abweichung; gezielte Tests gruen; HOECHSTSTAND 185 und Ausnahmeliste konsistent; Mutation faengt. AC-7 nachgelagert.

## Geprüfte Dateien

- sha256:02049be1601467517eec70845f3e954e5bcc6d4f15da72242959366b6f719020  src/output/metric_format.py
- sha256:784124c0860828b2ecd6a123dedc9978ae3c7c3942ac864e2cd39256b6488e01  src/output/renderers/alert/hours.py
- sha256:05d99629256139315f4994014e427f41abbb54ad631493de9bb44b3920dcb8ba  src/output/renderers/email/compare_html.py
- sha256:9e24380ad0002514fa4b13a65eb5c970a54772b89f0a1db8ee022112f6fe46bb  src/output/renderers/email/helpers.py
- sha256:d9c4f823db091d9cd750bcea5c80242e07ed76ec36a4bd34b15f0fe7f1368c8c  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py

## Prüfbasis

- base: fd9c66da682e00a703441c18ccbbd516fa3e3cd6
- blob:f50db48b40b74040ac8e53e37b01b75e47b320c7  src/output/metric_format.py
- blob:ff47353d2b54e5e71455e4be350d60fb60e74424  src/output/renderers/alert/hours.py
- blob:ea7abb8bb3f7be35cb62f7e63311943da05f3955  src/output/renderers/email/compare_html.py
- blob:10ce076495926614cbeb7062154784d1acb9c14f  src/output/renderers/email/helpers.py
- blob:71a83bafe84ffd8eab960bfcda38fc13f83e9277  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py
- fp:034d5a0139d81e9663f95fbed3160d06d0b15e116f6acf681a34e1c40bd34c0b  src/output/metric_format.py
- fp:defc59bfccf06553fd030bb9ac9ab8b328e8ae6920a9121858cc551835c5b887  src/output/renderers/alert/hours.py
- fp:defc59bfccf06553fd030bb9ac9ab8b328e8ae6920a9121858cc551835c5b887  src/output/renderers/email/compare_html.py
- fp:32637d4bc070d7768904c1666f69f2084a082d0cf3e6c3313b3d1f776800abee  src/output/renderers/email/helpers.py
- fp:8dd2b20bd85d35e59ce194ba2fa29b15b5792979c5132e1d5a00cade5f332707  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py
