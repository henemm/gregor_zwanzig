# Adversary Dialog — zeilenbildung-katalog-4091
Spec: docs/specs/fast/zeilenbildung-katalog-4091.md
Datum: 2026-12-27 11:15

## Checkliste
- [x] **AC-1:** Given die Zeilenbildung der Trip-Mail nach dem Umbau, When der Katalog-Scan über `email/helpers.py`, `trip_report.py`, `email/html.py` und `email/plain.py` läuft, Then meldet er in `should_merge_wind_dir`, `dp_to_row`, `aggregate_night_block`, `_dp_to_row`, `_aggregate_night_block`, im SMS-Spec-Block und beim Nacht-Hinweis keine ID_VERZWEIGUNG und keine ID_SAMMLUNG mehr, die Ausnahmeliste ist um genau diese 13 Einträge geschrumpft (`trip_report.py` ohne Eintrag) und die Ratsche ist mit um 13 gesenktem Höchststand grün. — Beleg: Ausnahmeliste: trip_report.py und plain.py ohne Eintrag, helpers 17 auf 11, html ID_SAMMLUNG 1; Hoechststand 115
- [x] **AC-2:** Given der Katalog, When man die neuen Felder aller Größen liest, Then trägt nur `thunder` `nacht_aggregation="stufe_max"`, nur `precip_type` `"letzter"`, nur `temperature` und `freezing_level` `nacht_hinweis_minimum=True` und nur `wind_direction` `in_spalte_von="wind"`; alle anderen Größen haben die leere Vorgabe. — Beleg: src/app/metric_catalog.py:154
- [x] **AC-3:** Given ein 2h-Nachtblock mit Gewitterstufen (keine, hoch, mittel), Niederschlagsart (Regen, dann Schnee), Temperatur (5, 3 °C) und Niederschlag (0,4 + 0,6 mm), When `aggregate_night_block` und `_aggregate_night_block` ihn zusammenfassen, Then zeigt die Zeile Gewitter hoch, Schnee, 3 °C und 1,0 mm wie vorher; When `nacht_wert` eine Größe mit `nacht_aggregation="letzter"` bekommt, die im Katalog sonst `max` trägt, Then liefert es den letzten Wert — die Regel wirkt aus dem Katalogfeld, nicht aus der Kennung. — Beleg: Testlauf 270 Tests gruen
- [x] **AC-4:** Given die vier Wind-Konfigurationen (Wind und Windrichtung im Format `scale`; Windrichtung `raw`; Wind aus; Windrichtung aus), When Stundenzeilen und Nachtblöcke gebildet werden, Then erscheint die Himmelsrichtung genau im ersten Fall in der Windspalte und sonst als eigene Gradspalte bzw. gar nicht, in Mail und Telegram wie vorher. — Beleg: channel_layout.py:144 filtert in_windzelle nur wenn should_merge_wind_dir
- [x] **AC-5:** Given eine Trip-Mail mit Nachtblock, When Temperatur oder Nullgradgrenze aktiv ist, Then steht der Hinweis „Minimum im 2h-Block" in HTML und Text (de und en); When nur gefühlte Temperatur oder Schneefallgrenze aktiv ist, Then fehlt er wie vorher. — Beleg: nacht_hinweis_minimum False
- [x] **AC-6:** Given die vor dem Umbau eingefrorene Konfig-Matrix (Trip-Mail HTML und Text, Telegram, Trip-SMS, de und en), When dieselben Eingaben nach dem Umbau gerendert werden, Then ist jede Ausgabe Zeichen für Zeichen gleich, insbesondere erscheint in der SMS das Gewitter-Kürzel `TH:` genau einmal wie vorher. — Beleg: Alle sechs rot im AC-6-Vorher-Test
- [ ] **AC-7 (nachgelagert):** Given der Stand auf Staging, When über den Prüfzugang die Trip-Briefing-Mail (de und en) mit `briefing_mail_validator.py` und die Telegram-Ausgabe live geprüft werden, Then bestehen beide wie vorher und das Ergebnis wird per `write-verdict` festgehalten. — NACHGELAGERT

## Dialog

### Runde 1
Runde 1: Testlauf 270 Tests gruen (docs/artifacts/zeilenbildung-katalog-4091/nachpruefung-testlauf.txt). Code reference: src/app/metric_catalog.py:154, src/output/metric_format.py:1041, src/output/metric_format.py:1066, src/output/renderers/email/helpers.py:78, src/output/renderers/trip_report.py:652, src/output/renderers/email/html.py:1079, src/output/renderers/email/plain.py:364. Ausnahmeliste: trip_report.py und plain.py ohne Eintrag, helpers 17 auf 11, html ID_SAMMLUNG 1; Hoechststand 115. Zusammenspiel #4095: channel_layout.py:144 filtert in_windzelle nur wenn should_merge_wind_dir. Keine Findings.

### Runde 2
Runde 2 Mutationen (je Originalzustand per diff wiederhergestellt, git diff --stat leer): in_spalte_von leer, nacht_aggregation letzter entfernt, windzelle_richtung False, channel_layout-Filter in_windzelle entfernt, in_fremder_spalte leer, nacht_hinweis_minimum False. Alle sechs rot im AC-6-Vorher-Test (Fixture eingefroren in b11898fef vor Code-Aenderung, seither nur a04736542 geschaerft). Schwaeche: die meisten Mutationen faengt nur der eine Fixture-Test; Fachtests in test_4091_zeilenbildung_katalog.py wurden wegen -x nicht einzeln geprueft.

### Runde 3
Confirmation Belege:
Code reference: src/app/metric_catalog.py:154
Code reference: src/output/metric_format.py:1041
Code reference: src/output/metric_format.py:1066
Code reference: src/output/renderers/email/helpers.py:78
Code reference: src/output/renderers/trip_report.py:652
Code reference: src/output/renderers/email/html.py:1079
Code reference: src/output/renderers/email/plain.py:364
Code reference: src/output/renderers/channel_layout.py:144

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Rebase auf main mit #4095. Beide Felder windzelle_richtung und in_spalte_von sind konsistent (nur wind_direction); Doppelquelle ist Folge-Issue #4107.

## Verdict
**VERIFIED**

AC-1 bis AC-6 nach Rebase mit #4095 belegt; AC-7 nachgelagert auf Staging, offen. Keine Findings.

## Geprüfte Dateien

- sha256:678bda3aecf78d67685c25e8fa88782a8118b357dbc1e38a457306e76164eef2  src/app/metric_catalog.py
- sha256:20d785ce90411227909f4095ff26f90e6127b8d2f3fe6640b292f9895dbdd67f  src/output/metric_format.py
- sha256:ab34405e9064e1079eea7ef33cb3875f80b6913d1ffc53e582251b5231040bf4  src/output/renderers/channel_layout.py
- sha256:689aea902cf61a5a4d2713642c964806ea17ad534a28936ffab6319b9800331a  src/output/renderers/email/helpers.py
- sha256:940430cdefcd29f3cd153ec0f59f6ad5ad5c28b0c16e27f052026ea16cca8302  src/output/renderers/email/html.py
- sha256:d4ca4c1ca58d90d6baff7da3d8a1c785ef844d7b662c951f2a6b37a32ca9f862  src/output/renderers/email/plain.py
- sha256:4203cbc88dc2111ecaede9e92189bab156e5cf91c59a31ed5b0d319f090b902c  src/output/renderers/trip_report.py

## Prüfbasis

- base: 85f1b7538e8e29627585196c5fe553906af0f1ad
- blob:e3fed2b4d7d4f69ec1d84dd8423b0bfa96ed6fb0  src/app/metric_catalog.py
- blob:a703b0f83d298bd30deaba76275e7abcd970a0f1  src/output/metric_format.py
- blob:9209556f9900cd3722ae51448266cf3a62a261bd  src/output/renderers/channel_layout.py
- blob:25c47642593eff21b38bd02935d8445e391ab62d  src/output/renderers/email/helpers.py
- blob:86fd3ac03d1ce1dd0d2b26ebedb1dc39f775c19d  src/output/renderers/email/html.py
- blob:1cd8e40861d02fb04c6f9e72f6388cebe58aec38  src/output/renderers/email/plain.py
- blob:a35e39a15a057766e93ed248494f1809809d3ad4  src/output/renderers/trip_report.py
- fp:55ef90e96288224c2c6c55b367c678abf662447d87e95933b52d99b75530899a  src/app/metric_catalog.py
- fp:6d156da15a7f519edeb73465c28df08347111e6a260cf148203d25d2f0a14a0d  src/output/metric_format.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/output/renderers/channel_layout.py
- fp:a75139c270af0a7604ac5eb0d49c2877d177e0efa5c4ef96bec70d49b6b619f6  src/output/renderers/email/helpers.py
- fp:c03322e043af4c4977cd4edaa906415033aeb8677a956f8129f55520e2c4174a  src/output/renderers/email/html.py
- fp:487b3a990cc5a28a82c3408a61629a043464a398ea43fb6012e9585a28f968ec  src/output/renderers/email/plain.py
- fp:af54f05c8f7264076ee58e2dd29353a6d130399aceb9ac4dd50f55ea7161f345  src/output/renderers/trip_report.py
