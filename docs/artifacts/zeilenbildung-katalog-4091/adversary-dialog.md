# Adversary Dialog — zeilenbildung-katalog-4091
Spec: docs/specs/fast/zeilenbildung-katalog-4091.md
Datum: 2026-12-27 09:01

## Checkliste
- [x] **AC-1:** Given die Zeilenbildung der Trip-Mail nach dem Umbau, When der Katalog-Scan über `email/helpers.py`, `trip_report.py`, `email/html.py` und `email/plain.py` läuft, Then meldet er in `should_merge_wind_dir`, `dp_to_row`, `aggregate_night_block`, `_dp_to_row`, `_aggregate_night_block`, im SMS-Spec-Block und beim Nacht-Hinweis keine ID_VERZWEIGUNG und keine ID_SAMMLUNG mehr, die Ausnahmeliste ist um genau diese 13 Einträge geschrumpft (`trip_report.py` ohne Eintrag) und die Ratsche ist mit um 13 gesenktem Höchststand grün. — Beleg: Ratsche: HOECHSTSTAND 140 (153 minus 13), Ausnahmeliste -6 helpers, -1 html, -1 plain, trip_report-Eintrag weg
- [x] **AC-2:** Given der Katalog, When man die neuen Felder aller Größen liest, Then trägt nur `thunder` `nacht_aggregation="stufe_max"`, nur `precip_type` `"letzter"`, nur `temperature` und `freezing_level` `nacht_hinweis_minimum=True` und nur `wind_direction` `in_spalte_von="wind"`; alle anderen Größen haben die leere Vorgabe. — Beleg: Mutation b (freezing_level ohne Hinweis): 5 failed inkl. test_ac6 und test_ac5. Mutation c (wind_direction ohne in_spalte_von): 5 failed inkl. test_ac6, test_ac4
- [x] **AC-3:** Given ein 2h-Nachtblock mit Gewitterstufen (keine, hoch, mittel), Niederschlagsart (Regen, dann Schnee), Temperatur (5, 3 °C) und Niederschlag (0,4 + 0,6 mm), When `aggregate_night_block` und `_aggregate_night_block` ihn zusammenfassen, Then zeigt die Zeile Gewitter hoch, Schnee, 3 °C und 1,0 mm wie vorher; When `nacht_wert` eine Größe mit `nacht_aggregation="letzter"` bekommt, die im Katalog sonst `max` trägt, Then liefert es den letzten Wert — die Regel wirkt aus dem Katalogfeld, nicht aus der Kennung. — Beleg: Mutation e1 (min-Regel zu aggs[0]): 2 failed in test_ac3_mehrere_aggregationen_mit_min_liefern_das_minimum
- [x] **AC-4:** Given die vier Wind-Konfigurationen (Wind und Windrichtung im Format `scale`; Windrichtung `raw`; Wind aus; Windrichtung aus), When Stundenzeilen und Nachtblöcke gebildet werden, Then erscheint die Himmelsrichtung genau im ersten Fall in der Windspalte und sonst als eigene Gradspalte bzw. gar nicht, in Mail und Telegram wie vorher. — Beleg: Mutation c (wind_direction ohne in_spalte_von): 5 failed inkl. test_ac6, test_ac4
- [x] **AC-5:** Given eine Trip-Mail mit Nachtblock, When Temperatur oder Nullgradgrenze aktiv ist, Then steht der Hinweis „Minimum im 2h-Block" in HTML und Text (de und en); When nur gefühlte Temperatur oder Schneefallgrenze aktiv ist, Then fehlt er wie vorher. — Beleg: Mutation b (freezing_level ohne Hinweis): 5 failed inkl. test_ac6 und test_ac5
- [x] **AC-6:** Given die vor dem Umbau eingefrorene Konfig-Matrix (Trip-Mail HTML und Text, Telegram, Trip-SMS, de und en), When dieselben Eingaben nach dem Umbau gerendert werden, Then ist jede Ausgabe Zeichen für Zeichen gleich, insbesondere erscheint in der SMS das Gewitter-Kürzel `TH:` genau einmal wie vorher. — Beleg: cmp byte-identisch zur committeten Fixture
- [ ] **AC-7 (nachgelagert):** Given der Stand auf Staging, When über den Prüfzugang die Trip-Briefing-Mail (de und en) mit `briefing_mail_validator.py` und die Telegram-Ausgabe live geprüft werden, Then bestehen beide wie vorher und das Ergebnis wird per `write-verdict` festgehalten. — NACHGELAGERT

## Dialog

### Runde 1
Runde 2 Durchgang 2 vorbereitet: Tests benannt und offline: 116 passed (adversary-tests.txt). Fixture: Matrix des HEAD gegen alten Stand d37f4f142 (git archive, src identisch zu origin/main, nacht_wert fehlt dort) ausgeführt, cmp byte-identisch zur committeten Fixture. Mutation a (precip_type ohne letzter): 4 failed, darunter test_ac6_jede_ausgabe_zeichengleich_wie_vorher, F001 geschlossen. Mutation d (thunder ohne stufe_max): 5 failed inkl. test_ac6. Mutation e1 (min-Regel zu aggs[0]): 2 failed in test_ac3_mehrere_aggregationen_mit_min_liefern_das_minimum, F002 geschlossen. e3 (min zu max): 6 failed.

### Runde 2
Runde 2: Mutation b (freezing_level ohne Hinweis): 5 failed inkl. test_ac6 und test_ac5. Mutation c (wind_direction ohne in_spalte_von): 5 failed inkl. test_ac6, test_ac4. Mutation f (SMS-Bedingung umgedreht): 1 failed, test_ac6. Alle Mutationen per String-Ersetzung, diff gegen Sicherung RESTORED. Rebase: git diff origin/main HEAD für email/helpers.py zeigt nur Importzeile und die Umstellung auf in_fremder_spalte/nacht_wert; html.py nur Importblock (fmt_val aus #4078 bleibt erhalten) und nacht_hinweis_minimum(dc); keine #4078-Logik verloren. Ratsche: HOECHSTSTAND 140 (153 minus 13), Ausnahmeliste -6 helpers, -1 html, -1 plain, trip_report-Eintrag weg; test_bestand_entspricht_der_ausnahmeliste grün gegen den Scanner. Scope 6 App-Dateien, +109/-71.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Fixture aus unverändertem Stand d37f4f142 (src identisch origin/main) byte-identisch reproduziert; Matrix feste ForecastDataPoint-Reihen, kein Mock, keine Uhr, kein Netz.

## Verdict
**VERIFIED**

Keine Findings; F001 und F002 aus Durchgang 1 sind geschlossen (Mutation a und d färben test_ac6 rot, e1 die min-Regel-Tests). AC-7 nachgelagert (Staging).
Code reference: src/app/metric_catalog.py:607
Code reference: src/output/metric_format.py:909
Code reference: src/output/renderers/email/helpers.py:186
Code reference: src/output/renderers/email/html.py:1079
Code reference: src/output/renderers/email/plain.py:363
Code reference: src/output/renderers/trip_report.py:689

## Geprüfte Dateien

- sha256:4074669bc1f16a2b705f6834e1fe81dc7720ca599db2754248c76a3d760d1e04  src/app/metric_catalog.py
- sha256:a6a5de0b9ad0bba10cbf4295f1a29aa9fbf7e8afff8cf37d34c19481c45d3de2  src/output/metric_format.py
- sha256:689aea902cf61a5a4d2713642c964806ea17ad534a28936ffab6319b9800331a  src/output/renderers/email/helpers.py
- sha256:940430cdefcd29f3cd153ec0f59f6ad5ad5c28b0c16e27f052026ea16cca8302  src/output/renderers/email/html.py
- sha256:d4ca4c1ca58d90d6baff7da3d8a1c785ef844d7b662c951f2a6b37a32ca9f862  src/output/renderers/email/plain.py
- sha256:4203cbc88dc2111ecaede9e92189bab156e5cf91c59a31ed5b0d319f090b902c  src/output/renderers/trip_report.py

## Prüfbasis

- base: 328e575390d0b279a03693d05782276d19f42fe5
- blob:51b67b16fd7b5bd27ac335750a170778578add78  src/app/metric_catalog.py
- blob:372d02d0a12b84eda0627631d3ebb5848a5dee7e  src/output/metric_format.py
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
