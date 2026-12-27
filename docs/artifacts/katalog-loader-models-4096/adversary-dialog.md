# Adversary Dialog — katalog-loader-models-4096
Spec: docs/specs/fast/katalog-loader-models-4096.md
Datum: 2026-12-27 09:04

## Checkliste
- [x] **AC-1:** Given ein Trip ohne gespeicherte `daily_summary_metrics`, When er geladen oder neu angelegt wird, Then lautet die Auswahl unverändert Niederschlag, Wind, Sicht, Gewitter in dieser Reihenfolge, und Loader und Modell enthalten dafür kein eigenes Kennungs-Literal. — Beleg: AC-1 belegt
- [x] **AC-2:** Given gespeicherte `metric_alert_levels` mit Alt-Schlüsseln (z. B. `temp_max_c`, `snow_line`, `wind_chill_min_c`), When der Trip geladen wird, Then werden sie wie bisher auf die Alarm-Namen verschoben bzw. verworfen, ein vorhandener Neu-Schlüssel gewinnt, alle anderen Einträge bleiben unverändert (Read-Modify-Write, kein Replace). — Beleg: AC-2 belegt
- [x] **AC-3:** Given eine Metrik-Liste mit Elterngrößen Temperatur und/oder Windchill, When abgeleitete Größen angehängt werden, Then entstehen dieselben sechs Tag/Nacht-Einträge in derselben Reihenfolge, mit `enabled`, `bucket` und `order` der Elterngröße und `derived=True`; ohne Elterngröße entsteht nichts, vorhandene Einträge bleiben unberührt. — Beleg: AC-3 belegt
- [x] **AC-4:** Given die Ausnahmeliste und der Höchststand der Ratsche, When der Ratschen-Test läuft, Then ist er grün, `loader.py` und `models.py` stehen nicht mehr in der Liste und der Höchststand ist um genau 9 gesenkt. — Beleg: AC-4 belegt
- [x] **AC-5:** Given die bestehenden Unit-Tests zu Loader, Modell und Katalog sowie der Prüfnachweis auf Staging (Mail beider Sprachen, Telegram), When sie laufen, Then sind sie ohne Änderung der Erwartungswerte grün. — Beleg: AC-5 belegt

## Dialog

### Runde 1
Runde 1 (Pruefer): Rebase-Zusammenfuehrung geprueft: main 153 - 9 = 144 in ein_katalog_ausnahmen.json (hoechststand) und HOECHSTSTAND im Ratschen-Test, loader.py/models.py nicht mehr in eintraege, keine Konfliktmarker, Kommentarkette (#4080, #4078, #4046 ...) erhalten. 158 Tests der sechs benannten Dateien gruen (docs/artifacts/katalog-loader-models-4096/nachpruefung-pytest.txt). Mutation: hoechststand 144->145 per sed, Ratschen-Test 5 failed (gefangen), Rueckstellung per diff gegen Scratchpad-Sicherung identisch, git status ohne Aenderung an Quellen.

### Runde 2
Runde 2 (Pruefer): Zweite Sicht: git diff origin/main...HEAD zeigt nur erwartete Dateien (loader, models, metric_catalog, metric_format, scan-Helper, Ausnahmeliste, Ratschentest, neuer Test); Ausnahme-JSON hat nur die zwei Eintraege entfernt und die Zahl gesenkt. AC-1..AC-3 und AC-5 durch den Katalog-Test und die Altbestandstests gruen, AC-4 durch Ratsche gruen und mutationsgeprueft.

### Runde 3
Runde 3 (Belege):
AC-1 belegt: Grundauswahl aus Katalog, Test gruen. Code reference: src/app/metric_catalog.py:1396
AC-2 belegt: Alt-Schluessel-Zuordnung aus Katalog. Code reference: src/app/loader.py:873
AC-3 belegt: sechs abgeleitete Kinder. Code reference: src/app/loader.py:1020
AC-4 belegt: Ratsche 144 korrekt. Code reference: tests/unit/ein_katalog_ausnahmen.json:128
AC-5 belegt: 158 passed ohne geaenderte Erwartungswerte. Code reference: tests/unit/test_katalog_loader_models_4096.py:1

### Runde 4
Runde 4 (Confirmations):
Confirmation AC-1:
Code reference: src/app/metric_catalog.py:1396
Confirmation AC-2:
Code reference: src/app/loader.py:873
Confirmation AC-3:
Code reference: src/app/loader.py:1020
Confirmation AC-4:
Code reference: tests/unit/ein_katalog_ausnahmen.json:128

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Auto-Nachpruefung nach Rebase auf neuen main (Ratschen-Zusammenfuehrung).

## Verdict
**VERIFIED**

Zusammenfuehrung korrekt, alle ACs belegt, Mutation gefangen.

## Geprüfte Dateien

- sha256:e5aa117b3536f70267f6361a0f3692acbae409275d73bf45bbd42072940e1537  src/app/loader.py
- sha256:3798b2a078d1925d7dd0fa61ee2f069a6dbe0b4aca6679ca419a225acb21b59a  src/app/metric_catalog.py
- sha256:870db03ef4ad16335439ca5933c3ca356e9e0ab55eb5c5d80d7f83d0507f2884  tests/unit/ein_katalog_ausnahmen.json

## Prüfbasis

- base: 328e575390d0b279a03693d05782276d19f42fe5
- blob:6cc5736c1c29c742423d7fc88a9ba57e8a08835e  src/app/loader.py
- blob:f2401c11a75944ff41978643346020ae588f131b  src/app/metric_catalog.py
- blob:d483abdc34802d53ddcabd9ad7c954816fda5a51  tests/unit/ein_katalog_ausnahmen.json
- fp:bc2a33befc9c114d9db3f9f5acbf1de554dcd045565f0ff0eab0d1f5e9d16bb3  src/app/loader.py
- fp:d0505964a4e210708da5ae1e6c88ada22f7f65953c8b07fd85f1c6650ebaa820  src/app/metric_catalog.py
- fp:980379c516f6259d22c46224b10c77f8e4d9f9266a3e113c632fd0392b6f3a0c  tests/unit/ein_katalog_ausnahmen.json
