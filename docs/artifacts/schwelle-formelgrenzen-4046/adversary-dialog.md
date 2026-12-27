# Adversary Dialog — schwelle-formelgrenzen-4046
Spec: docs/specs/fast/schwelle-formelgrenzen-4046.md
Datum: 2026-12-27 04:21

## Checkliste
- [x] **AC-1:** Given Temperatur und Wind knapp unter, genau auf und knapp über 10 Grad bzw. 4.8 km/h, When die gefühlte Temperatur berechnet wird, Then ist das Ergebnis für jeden Wert dasselbe wie vor dem Umbau. — Beleg: Produktcode seit VERIFIED unveraendert
- [x] **AC-2:** Given Windstille, kleiner Wind, Niederschlags-Differenz null, positiv und negativ, When der Geosphere-Datenpunkt gebildet wird, Then sind gefühlte Temperatur, Niederschlag je Stunde und Niederschlagsrate dieselben wie vor dem Umbau. — Beleg: Produktcode seit VERIFIED unveraendert
- [x] **AC-3:** Given Gehgeschwindigkeit null, negativ und positiv sowie Aufstieg und Abstieg null, When die Wanderzeit berechnet wird, Then ist sie für jeden Wert dieselbe wie vor dem Umbau. — Beleg: Produktcode seit VERIFIED unveraendert
- [x] **AC-4:** Given Stunden -1, 0, 23 und 24 im Vergleich sowie Umgebungswerte 0, -1 und 5, When die Eingaben geprüft werden, Then gelten dieselben Werte wie vorher (Stunde 0 und 23 gültig, -1 und 24 abgelehnt; nur positive Umgebungswerte, sonst Vorgabe). — Beleg: Produktcode seit VERIFIED unveraendert
- [x] **AC-5:** Given der Stand nach dem Umbau, When die Ratsche „ein Katalog, eine Verarbeitung" läuft, Then ist sie grün mit 0 SCHWELLE-Funden in den vier Dateien und einem auf 217 gesenkten Höchststand; eine im Katalog geänderte Windchill-Grenze wirkt auf die Berechnung. — Beleg: Scanner 213 gleich hoechststand 213

## Dialog

### Runde 1
Nachpruefung: (a) Scanner scanne_alles = 213 Funde, hoechststand 213, kein SCHWELLE-Fund; (b) 3 Mutationen (neue SCHWELLE in geosphere, hoechststand 214, SCHWELLE aus OHNE_BESTAND) alle rot, Dateien per cmp identisch zurueck; test_renderer_mit_zweiter_liste_oder_schwelle... gruen; (c) test_4046_formelgrenzen + Ratsche: alle gruen; (d) Regel e gegen origin/main (223): keine Befunde.

### Runde 2
Runde 2: Produktcode-Diff gegenueber erstem VERIFIED-Stand unveraendert (nur Ratschen-Dateien neu); keine Findings.

### Runde 3
Confirmation AC-1..5: Code reference: src/output/metric_format.py:1206 Status: CONFIRMED; src/providers/geosphere.py:231; src/core/segment_builder.py:39; api/routers/compare.py:52

### Runde 4
Confirmation AC-1..5, je Stelle:
Code reference: src/providers/geosphere.py:231
Code reference: src/providers/geosphere.py:859
Code reference: src/core/segment_builder.py:39
Code reference: api/routers/compare.py:52
Code reference: src/output/metric_format.py:1206
Status: CONFIRMED
Belegsatz: Produktcode seit VERIFIED unveraendert
Belegsatz5: Scanner 213 gleich hoechststand 213

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict
**VERIFIED**

Ratschenzahl echt (213), Tests nicht abgeschwaecht, Verhalten unveraendert, Regel e ok.

## Geprüfte Dateien

- sha256:24268a2d9fd95444aebb6acfb37e0d0d6c8dc5494186896abd09b9bb33753ade  api/routers/compare.py
- sha256:ee3af20cf7668bb05ba0177a44f85bf10a155f7c12bb542147efbdb2b2f5d851  src/core/segment_builder.py
- sha256:8cd86078db96d9df5243fc4bf401b0183acc6844f8913548a2fb151d7e6fd53c  src/output/metric_format.py
- sha256:e342d2f3af5cae782a816de72184c428e8c4ff39cc790d5957c248c56d476583  src/providers/geosphere.py

## Prüfbasis

- base: 5da091f5ce9fb1501f6e3a029d6dbc9d22dcd9cc
- blob:4c06248bdbb4f267bc7fd9295c41416561d2de6a  api/routers/compare.py
- blob:a3f3f1c2e4134e51092e6ba5c29b16db9bdb8d83  src/core/segment_builder.py
- blob:673b7cfd641d8e72a7aebb02fd86138102a26066  src/output/metric_format.py
- blob:3ca2b9ed01effbf4701853104b4a601edc8f1983  src/providers/geosphere.py
- fp:68290c8531a8f4c9279c3958533320ea86c8888cd48785730415d89547069393  api/routers/compare.py
- fp:d9c827270724129121966f723b0b218fe810bc4ac114d2e024bd4741c7677061  src/core/segment_builder.py
- fp:0b24db2f26e44ccfd0cafaf2f4a9a1e06bf2505dfa1823c4a63b9e5d8bbdde9b  src/output/metric_format.py
- fp:d6c3560c4c9efa8110313a09c55b69549b93793a6d6a9e6eba52ee6220df8290  src/providers/geosphere.py
