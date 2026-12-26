# Adversary Dialog — schwelle-trip-orte-token-4040
Spec: docs/specs/fast/schwelle-trip-orte-token-4040.md
Datum: 2026-12-26 21:21

## Checkliste
- [x] **AC-1:** Given der Katalog, When `ANZEIGE_NUR_UEBER_NULL` und `STUNDENWERT_NUR_UEBER_NULL` gelesen werden, Then enthält die erste genau precipitation und fresh_snow, die zweite die bisherigen 13 Kennungen plus snowfall_limit, und jede ist eine echte Katalog-Kennung. — Beleg: AC1-Beweis
- [x] **AC-2:** Given `metric_format`, When `anzeige_zaehlt` für precipitation oder fresh_snow mit `0`, `-1`, `None`, `0.1` aufgerufen wird, Then liefert sie False, False, False, True; `spitze_zaehlt` liefert für `0`, `-1`, `None`, `0.1` False, False, False, True; `stufe_ab_gelb` ist True für yellow, orange, red und False für green und None. — Beleg: AC2-Beweis
- [x] **AC-3:** Given feste Eingaben für Wegpunkt-Detail und Tagesübersicht des Trip-Adapters (Niederschlag und Neuschnee 0, None, positiv), When sie nach dem Umbau gerendert werden, Then sind die Zeilen („Niederschlag: …“, „Neuschnee“, „trocken“) Zeichen für Zeichen gleich dem vor dem Umbau aufgezeichneten Text. — Beleg: AC3-Beweis
- [x] **AC-4:** Given feste Orte-Eingaben mit Stundenwerten 0, negativ, None und positiv je Probe sowie Schneefallgrenze 0 und Gewitterstufen, und Token-Eingaben mit Spitzenwert ≤ 0, > 0 und Ampelstufen, When Orte-SMS und Tokens nach dem Umbau erzeugt werden, Then sind alle Texte Zeichen für Zeichen gleich den vor dem Umbau aufgezeichneten. — Beleg: AC4-Beweis
- [x] **AC-5:** Given der Katalog-Scan über `src/`, When er läuft, Then meldet er für trip_result.py, orte_sms.py und tokens/metrics.py keinen Fund (keine Art), die Ausnahmeliste hat keinen Eintrag dieser drei Dateien, die Ratsche ist mit Höchststand 262 grün; When in einer Kopie eine Kennung aus der Menge entfernt oder `> 0` zu `>= 0` verfälscht wird, Then weicht ein aufgezeichneter Text ab. — Beleg: AC5-Beweis
- [ ] **AC-6 (nachgelagert):** Given der Stand ist auf Produktion ausgeliefert, When der Prod-Selftest läuft, Then endet er mit Exit 0 und Trip-Briefing sowie Orte-SMS entstehen weiter ohne Fehler. — NACHGELAGERT

## Dialog

### Runde 1
Runde 1: Tests (Null-Regeln, 4039, Ratsche, Trip-Adapter, Token-Builder, Orte-SMS) alle gruen. Diff gelesen: Renderer fragen nur metric_format; keine Zahlenvergleiche mehr in den drei Dateien (grep: nur ein Kommentar). 15 Mutationen (>=0 in anzeige/spitze/stundenwert, Kennungen aus Mengen, not spitze_zaehlt, stufe_ab_gelb verfaelscht/entfernt, Orte-Kennungen falsch, Trip-Aufrufe umgangen, None->True) alle von Tests gefangen.

### Runde 2
Runde 2: Randfaelle: thunder-Kennung in Menge (M6 gefangen), snowfall_limit (M5/M12), None-Pfad (M15). Orginaldateien per Sicherung wiederhergestellt, git diff gegen Stand leer. Kein Befund. Restrisiko gering: Golden-Aufzeichnung auf Altstand nicht selbst nachgespielt, aus RED-Commit 56d44c6f8 uebernommen.

### Runde 3
Beweise je Punkt (Konfirmationen):
AC1-Beweis: Code reference: src/app/metric_catalog.py:843 Mengen STUNDENWERT_NUR_UEBER_NULL und ANZEIGE_NUR_UEBER_NULL; Mutation M4 fresh_snow aus Menge gefangen.
AC2-Beweis: Code reference: src/output/metric_format.py:657 anzeige_zaehlt, spitze_zaehlt, stufe_ab_gelb; Mutationen M1 M2 M8 M15 gefangen.
AC3-Beweis: Code reference: src/output/adapters/trip_result.py:119 und :177 nutzen anzeige_zaehlt; Mutationen M13 M14 gefangen.
AC4-Beweis: Code reference: src/output/renderers/orte_sms.py:131 stundenwert_zaehlt, Code reference: src/output/tokens/metrics.py:93 spitze_zaehlt; Mutationen M7 bis M12 gefangen.
AC5-Beweis: Code reference: tests/unit/ein_katalog_ausnahmen.json:179 hoechststand 262; Ratsche gruen; Mutation M3 gefangen.
AC6-Beweis: nachgelagert, Deploy.

### Runde 4
Code reference: src/app/metric_catalog.py:843
Code reference: src/output/metric_format.py:657
Code reference: src/output/adapters/trip_result.py:119
Code reference: src/output/renderers/orte_sms.py:131
Code reference: src/output/tokens/metrics.py:93

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Herkunft: Spec, Diff origin/main, benannte Testlaeufe, Mutationslauf per String-Ersetzung mit Sicherung im Scratchpad.

## Verdict
**VERIFIED**

AC-1 bis AC-5 bewiesen, AC-6 nachgelagert. Keine Befunde.

## Geprüfte Dateien

- sha256:546125c461072d9e369d3e9c64f7d14e5b1c24d58e500a14dc4b421ece04160d  src/app/metric_catalog.py
- sha256:6b3ca4ce4ea09a5cb9725b13f85993a6bbabe65a7595b4bf7f14c6217883c880  src/output/adapters/trip_result.py
- sha256:87e5db54119ee5a3596d30d15cb712930f8c62d4b27f29adc25632492587887e  src/output/metric_format.py
- sha256:a93eda7eb0f15178f5daf077ff1a586a79b07407d0b91239298c1754ae6f1e03  src/output/renderers/orte_sms.py
- sha256:37c2152ca37278d2aacb3814436d885265c163f61cdbef967c7af32256ec025c  src/output/tokens/metrics.py

## Prüfbasis

- base: a9aabd9f54482b4e1fb6907dcefb12b8e186484d
- blob:4f5858315a7316aefc8df0168e9086cce90e7b9f  src/app/metric_catalog.py
- blob:13c7f37e6abe64247d967e0d84b622fb14d80cd1  src/output/adapters/trip_result.py
- blob:7f959d157abba05ab5bafcad3f95700d7f6cf13c  src/output/metric_format.py
- blob:d870782a356c24f0e14aeaad48f6e7f7bf6294fa  src/output/renderers/orte_sms.py
- blob:653e34b7e1c90b3986f3820a5ad6daa3f08f1664  src/output/tokens/metrics.py
- fp:9d2ce46aeb6831994e3d7aa4d611c0dc1e8b1c4f91db95f023fa21c3aaa1cf12  src/app/metric_catalog.py
- fp:26f659d29705d74e4880a7c1da089f63ab41a78c3895819e1aa4c83630e9d29a  src/output/adapters/trip_result.py
- fp:79ec92b50d1aa42a903bae323325b1b4ff35b4542cd922b1ba9e267a3eeac6d7  src/output/metric_format.py
- fp:441167882c5e0996f3a1136b0aed1526cd0374fbd770fcbd77855b9c5fa67125  src/output/renderers/orte_sms.py
- fp:24f4ad6ca5fb06f585077b2722f4bc0ce4af1912e46122a5f981e769d63802ca  src/output/tokens/metrics.py
