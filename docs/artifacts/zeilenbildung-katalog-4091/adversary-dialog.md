# Adversary Dialog — zeilenbildung-katalog-4091
Spec: docs/specs/fast/zeilenbildung-katalog-4091.md
Datum: 2026-12-27 12:35

## Checkliste
- [x] **AC-1:** Given die Zeilenbildung der Trip-Mail nach dem Umbau, When der Katalog-Scan über `email/helpers.py`, `trip_report.py`, `email/html.py` und `email/plain.py` läuft, Then meldet er in `should_merge_wind_dir`, `dp_to_row`, `aggregate_night_block`, `_dp_to_row`, `_aggregate_night_block`, im SMS-Spec-Block und beim Nacht-Hinweis keine ID_VERZWEIGUNG und keine ID_SAMMLUNG mehr, die Ausnahmeliste ist um genau diese 13 Einträge geschrumpft (`trip_report.py` ohne Eintrag) und die Ratsche ist mit um 13 gesenktem Höchststand grün. — Beleg: Ratsche 105 = 118 - 13, Ausnahmeliste: trip_report.py und plain.py ohne Eintrag, helpers ID_VERZWEIGUNG 11, html ID_SAMMLUNG 1
- [x] **AC-2:** Given der Katalog, When man die neuen Felder aller Größen liest, Then trägt nur `thunder` `nacht_aggregation="stufe_max"`, nur `precip_type` `"letzter"`, nur `temperature` und `freezing_level` `nacht_hinweis_minimum=True` und nur `wind_direction` `in_spalte_von="wind"`; alle anderen Größen haben die leere Vorgabe. — Beleg: Katalogfeld in_spalte_von an wind_direction entfernt: test_ac2, test_ac4, test_ac6
- [x] **AC-3:** Given ein 2h-Nachtblock mit Gewitterstufen (keine, hoch, mittel), Niederschlagsart (Regen, dann Schnee), Temperatur (5, 3 °C) und Niederschlag (0,4 + 0,6 mm), When `aggregate_night_block` und `_aggregate_night_block` ihn zusammenfassen, Then zeigt die Zeile Gewitter hoch, Schnee, 3 °C und 1,0 mm wie vorher; When `nacht_wert` eine Größe mit `nacht_aggregation="letzter"` bekommt, die im Katalog sonst `max` trägt, Then liefert es den letzten Wert — die Regel wirkt aus dem Katalogfeld, nicht aus der Kennung. — Beleg: nacht_wert letzter -> values[0]: test_ac3 und test_ac6
- [x] **AC-4:** Given die vier Wind-Konfigurationen (Wind und Windrichtung im Format `scale`; Windrichtung `raw`; Wind aus; Windrichtung aus), When Stundenzeilen und Nachtblöcke gebildet werden, Then erscheint die Himmelsrichtung genau im ersten Fall in der Windspalte und sonst als eigene Gradspalte bzw. gar nicht, in Mail und Telegram wie vorher. — Beleg: helpers.should_merge_wind_dir -> False (Pfad von narrow.py/channel_layout): test_ac6, test_ac4
- [x] **AC-5:** Given eine Trip-Mail mit Nachtblock, When Temperatur oder Nullgradgrenze aktiv ist, Then steht der Hinweis „Minimum im 2h-Block" in HTML und Text (de und en); When nur gefühlte Temperatur oder Schneefallgrenze aktiv ist, Then fehlt er wie vorher. — Beleg: plain.py Hinweis -> False und (5) html.py Hinweis -> True: test_ac1_nacht_hinweis und test_ac6
- [x] **AC-6:** Given die vor dem Umbau eingefrorene Konfig-Matrix (Trip-Mail HTML und Text, Telegram, Trip-SMS, de und en), When dieselben Eingaben nach dem Umbau gerendert werden, Then ist jede Ausgabe Zeichen für Zeichen gleich, insbesondere erscheint in der SMS das Gewitter-Kürzel `TH:` genau einmal wie vorher. — Beleg: in_fremder_spalte ohne Gastgeber-aktiv-Pruefung: test_ac6_jede_ausgabe_zeichengleich
- [ ] **AC-7 (nachgelagert):** Given der Stand auf Staging, When über den Prüfzugang die Trip-Briefing-Mail (de und en) mit `briefing_mail_validator.py` und die Telegram-Ausgabe live geprüft werden, Then bestehen beide wie vorher und das Ergebnis wird per `write-verdict` festgehalten. — NACHGELAGERT

## Dialog

### Runde 1
Runde 1 (Nachpruefung nach Rebase auf main mit #4095/#4081): Tests gelaufen und gruen: tests/tdd/test_4091_zeilenbildung_gleich_vorher.py, test_4091_zeilenbildung_katalog.py, tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py, test_katalog_kennungen_dienste_4095.py, test_3444_gemeinsamer_katalog.py, tests/tdd/test_4081_schmalform_golden.py, test_4081_schmalform_gewitter_fuss.py, tests/unit/test_sms_trip.py, tests/tdd/test_issue_429_channel_layouts.py, test_thunder_origin_trip_hour_table.py, test_briefing_parity_night_thunder.py, test_compare_metric_order_and_wind_direction.py: alle bestanden. Code-Diff gelesen: nacht_wert/in_fremder_spalte/nacht_hinweis_minimum in metric_format.py, Aufrufer in helpers.py, trip_report.py, html.py, plain.py; Katalogfelder nur an thunder, precip_type, temperature, freezing_level, wind_direction. narrow.py und channel_layout.py rufen unveraendert helpers.should_merge_wind_dir (= bool(in_fremder_spalte)); #4081-Aenderungen in narrow.py kollidieren nicht. Ratsche 105 = 118 - 13, Ausnahmeliste: trip_report.py und plain.py ohne Eintrag, helpers ID_VERZWEIGUNG 11, html ID_SAMMLUNG 1.

### Runde 2
Runde 2 (Mutations-Gegenprobe, je per String-Ersetzung mit Sicherung im Scratchpad, danach restauriert, git diff --stat leer). Rot gefangen: (1) in_fremder_spalte ohne Gastgeber-aktiv-Pruefung: test_ac6_jede_ausgabe_zeichengleich + test_ac4[wind_aus]; (2) helpers.should_merge_wind_dir -> False (Pfad von narrow.py/channel_layout): test_ac6, test_ac4; (3) nacht_wert letzter -> values[0]: test_ac3 und test_ac6; (4) plain.py Hinweis -> False und (5) html.py Hinweis -> True: test_ac1_nacht_hinweis und test_ac6; (6) Katalogfeld in_spalte_von an wind_direction entfernt: test_ac2, test_ac4, test_ac6; (7) nacht_aggregation stufe_max an thunder entfernt: test_ac2, test_ac3, test_ac6; (8) trip_report._dp_to_row Ueberspringen -> False: test_ac4, test_ac6. NICHT gefangen: trip_report.py SMS-Specs `metric_id not in SMS_MULTI_SYMBOLS_BY_METRIC` -> `True`: alle benannten Tests gruen (Ausgabe der SMS bleibt gleich, nur eine doppelte, gleich aktivierte TH:-Spec; ausgangsgleich, daher LOW). Aequivalenz alt/neu: _effective_format_mode und in_fremder_spalte nutzen dieselbe Aufloesung loader._resolve_format_mode.

### Runde 3
Runde 3 (Belege je Datei der Pflichtliste):
Code reference: src/app/metric_catalog.py:146
Code reference: src/output/metric_format.py:1045
Code reference: src/output/renderers/email/helpers.py:76
Code reference: src/output/renderers/email/html.py:1079
Code reference: src/output/renderers/email/plain.py:364
Code reference: src/output/renderers/trip_report.py:416

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Nachpruefung nach Rebase auf main mit #4095 und #4081, Auftrag der Hauptsitzung; Spec docs/specs/fast/zeilenbildung-katalog-4091.md; Dateien aus required-files gelesen (Diff gegen origin/main).

## Verdict
**VERIFIED**

AC-1 bis AC-6 bewiesen (Tests gruen, 8 von 9 Mutationen rot gefangen, auch am Weg zu narrow.py/Telegram). #4081-Kurzform und Zeilenbildung stoeren sich nicht (Golden-Tests gruen). Einziger ungefangener Mutant (SMS-Spec-Filter -> True) ist ausgabegleich (LOW). AC-7 bleibt nachgelagert offen.

## Geprüfte Dateien

- sha256:678bda3aecf78d67685c25e8fa88782a8118b357dbc1e38a457306e76164eef2  src/app/metric_catalog.py
- sha256:c07423daa5f9069019c66bdc64f9028030bc72d70322db12639259e679ec80ba  src/output/metric_format.py
- sha256:689aea902cf61a5a4d2713642c964806ea17ad534a28936ffab6319b9800331a  src/output/renderers/email/helpers.py
- sha256:940430cdefcd29f3cd153ec0f59f6ad5ad5c28b0c16e27f052026ea16cca8302  src/output/renderers/email/html.py
- sha256:d4ca4c1ca58d90d6baff7da3d8a1c785ef844d7b662c951f2a6b37a32ca9f862  src/output/renderers/email/plain.py
- sha256:4203cbc88dc2111ecaede9e92189bab156e5cf91c59a31ed5b0d319f090b902c  src/output/renderers/trip_report.py

## Prüfbasis

- base: 71d093b65e091b5016d2a79eaca7ff82e6be9160
- blob:e3fed2b4d7d4f69ec1d84dd8423b0bfa96ed6fb0  src/app/metric_catalog.py
- blob:662b8fb2c0cbd8c0fcbab749c054b3584e10fe23  src/output/metric_format.py
- blob:25c47642593eff21b38bd02935d8445e391ab62d  src/output/renderers/email/helpers.py
- blob:86fd3ac03d1ce1dd0d2b26ebedb1dc39f775c19d  src/output/renderers/email/html.py
- blob:1cd8e40861d02fb04c6f9e72f6388cebe58aec38  src/output/renderers/email/plain.py
- blob:a35e39a15a057766e93ed248494f1809809d3ad4  src/output/renderers/trip_report.py
- fp:55ef90e96288224c2c6c55b367c678abf662447d87e95933b52d99b75530899a  src/app/metric_catalog.py
- fp:6d156da15a7f519edeb73465c28df08347111e6a260cf148203d25d2f0a14a0d  src/output/metric_format.py
- fp:a75139c270af0a7604ac5eb0d49c2877d177e0efa5c4ef96bec70d49b6b619f6  src/output/renderers/email/helpers.py
- fp:c03322e043af4c4977cd4edaa906415033aeb8677a956f8129f55520e2c4174a  src/output/renderers/email/html.py
- fp:487b3a990cc5a28a82c3408a61629a043464a398ea43fb6012e9585a28f968ec  src/output/renderers/email/plain.py
- fp:af54f05c8f7264076ee58e2dd29353a6d130399aceb9ac4dd50f55ea7161f345  src/output/renderers/trip_report.py
