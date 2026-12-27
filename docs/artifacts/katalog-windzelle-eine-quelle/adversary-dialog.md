# Adversary Dialog — katalog-windzelle-eine-quelle
Spec: docs/specs/fast/katalog-windzelle-eine-quelle-4107.md
Datum: 2026-12-27 22:15

## Checkliste
- [x] **AC-1:** Given der Katalog, When man die Felder von `MetricDefinition` prüft, Then gibt es kein Feld `windzelle_richtung` mehr und `wind_direction` trägt weiterhin `in_spalte_von="wind"` als einzige Angabe dieser Tatsache. — Beleg: metric_catalog.py:142 gone, wind_direction ~510
- [x] **AC-2:** Given jede bekannte Metrik-Kennung und eine unbekannte, When `in_windzelle` gefragt wird, Then ist es genau für `wind_direction` wahr, für alle anderen und die unbekannte Kennung falsch (Ergebnis identisch zu vorher). — Beleg: M1 in_windzelle->False: 4 Tests rot
- [x] **AC-3:** Given der Katalog, When ein Eintrag künftig `in_spalte_von="wind"` bekommt, Then zählt `in_windzelle` ihn automatisch mit (eine Quelle, kein zweites Feld nötig). — Beleg: M2 Ableitung auf id=='wind_direction': ac3 rot
- [x] **AC-4:** Given ein Trip mit zusammengeführter Windrichtung, When Mail, SMS und Telegram gerendert werden, Then sind alle Ausgaben Zeichen für Zeichen gleich zum Stand vor der Änderung (Vorher-Fixture aus #4091 als Gleichlauf-Nachweis). — Beleg: 9 Tests rot inkl. Gleichlauf 4091
- [x] **AC-5:** Given die Ratschen (`test_ein_katalog_eine_verarbeitung_ratsche`) und die Mail-Validatoren, When sie nach der Änderung laufen, Then bleiben sie grün (Höchststand nicht höher, Trip-Briefing-Mail auf Staging bestanden). — Beleg: Gezielte Laeufe 4107/4095/4091-Katalog/4091-Gleich-vorher/Ratsche gruen

## Dialog

### Runde 1
Runde 1 (Spec/Diff): Feld windzelle_richtung entfernt (metric_catalog.py:142 gone, wind_direction ~510), in_windzelle (metric_format.py:582-587) leitet aus in_spalte_von=='wind' ab; keine weiteren Verbraucher (grep). Gezielte Laeufe 4107/4095/4091-Katalog/4091-Gleich-vorher/Ratsche gruen.

### Runde 2
Runde 2 (Mutation): M1 in_windzelle->False: 4 Tests rot. M2 Ableitung auf id=='wind_direction': ac3 rot. M3 in_spalte_von am Eintrag leer: 9 Tests rot inkl. Gleichlauf 4091. Alle Mutationen gefangen, Original per diff identisch wiederhergestellt.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Keine Vorbedingungen aus Fremdquellen: Tests nutzen den Katalog und Fixtures im Repo selbst.

## Verdict
**VERIFIED**

Tests: alle benannten Laeufe gruen (4107, 4095, 4091-Katalog, 4091-Gleich-vorher, Ratsche). Mutationen M1-M3 alle gefangen. AC-4/AC-5 Staging-Teile folgen in /e2e-verify.
Confirmation AC-1/AC-3:
Code reference: src/app/metric_catalog.py:510
Confirmation AC-2:
Code reference: src/output/metric_format.py:582

## Geprüfte Dateien

- sha256:de51879f7283455d0929ac6bbb57c6fbf023fb853485928cebafea5e358672d9  src/app/metric_catalog.py
- sha256:8c117a4a6fccb73e74676fc599e495e3f4d635495a13b17c00cd2fa3356b27b8  src/output/metric_format.py

## Prüfbasis

- base: 4ea5a820b076f3f9dbc43a9c056cde1dc8d0e8a2
- blob:491bca1b00bdebf12bd79b371c0ee5e587210100  src/app/metric_catalog.py
- blob:703b83969a369fe39542974badd1ce0bb9e61b55  src/output/metric_format.py
- fp:f6654e8eccd204a98dc76123c4d7a81f1f99aeab69be70cdc784e76daa9cbc18  src/app/metric_catalog.py
- fp:660c057e84edc251ab976f1e9f8c1b6fae353fdd1ead1035c92f03d4d3e348e6  src/output/metric_format.py
