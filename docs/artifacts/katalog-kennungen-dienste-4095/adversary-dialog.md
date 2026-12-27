# Adversary Dialog — katalog-kennungen-dienste-4095
Spec: docs/specs/fast/katalog-kennungen-dienste-4095.md
Datum: 2026-12-27 09:29

## Checkliste
- [x] **AC-1:** Given der Katalog mit den neuen Eigenschaften, When für alle 32 Metriken Vortags-Feld, Spürbarkeits-Schwelle (Gewitter 0,5), Verdrängung, Drilldown-Token und Zusatzfeld, Enum-Feld, Kanal-Rang, Windzellen-Richtung und Invers-Min-Kürzel abgefragt werden, Then stimmen sie mit einer im Test von Hand geführten Tabelle der bisherigen Werte überein. — Beleg: 50 PASSED, 0 failed. Produktcode seit dem ersten Dialog nur per Rebase bewegt
- [x] **AC-2:** Given zwei Tage mit veränderten Werten (u. a. Gewitter-Stufe ±1, Temperatur und gefühlte Temperatur gleichzeitig über Schwelle), When der Vortagsvergleich den Zusammenfassungssatz bildet, Then ist der Satz in DE und EN identisch zu vorher (gefühlte Temperatur verdrängt Temperatur, Gewitter nur bei Stufenwechsel). — Beleg: Mutation F001 (Verdraengungsfilter in src/services/day_comparison.py:284 entfernt) -> 2 Tests rot
- [x] **AC-3:** Given ein Gewitter- und ein Niederschlagsart-Abruf per Telegram-Button, When die Befehls-Antwort gebildet wird, Then ist ihr Wortlaut in DE und EN identisch zu vorher, der Gewitter-Abruf enthält weiter den Hagel-Hinweis, und alle drei Button-Token (`thunder`, `wind`, `precip`) lösen auf. — Beleg: tests/tdd/test_issue_654_telegram_thunder_drilldown.py
- [x] **AC-4:** Given ein gespeicherter Schnappschuss mit Gewitterstufe und Niederschlagsart, When er geladen wird, Then sind beide Felder wieder Enum-Werte wie zuvor, und `_ALERT_METRIC_TO_CATALOG_ID` ist gleich der bisherigen Tabelle (gleiche Schlüsselfolge, gleiche Tupel-Reihenfolge). — Beleg: Mutation F002 (_HOURLY_ENUM_FIELDS = {} in src/services/weather_snapshot.py:59) -> test_ac4_schnappschuss_stundenfelder_werden_wieder_enums rot
- [x] **AC-5:** Given ein Trip-Briefing mit zusammengeführter Windrichtung, Auto-Verteilung bei Platzmangel und Alarm-SMS mit Sicht und gefühlter Temperatur, When Layout und Token gebildet werden, Then sind Spaltenreihenfolge, Überlauf und die Token `VS`/`TF` (inkl. „-" bei grüner Ampel) identisch zu vorher. — Beleg: tests/tdd/test_sms_extended_metric_tokens.py und tests/tdd/test_telegram_windrichtung_ohne_geisterspalte.py
- [x] **AC-6:** Given der Katalog-Scan über `src/` und die Ratsche, When sie nach dem Umbau laufen, Then melden die sechs Dateien keinen `ID_SAMMLUNG`- oder `ID_VERZWEIGUNG`-Fund, die Ausnahmeliste ist neu erzeugt, `HOECHSTSTAND` um 14 gesenkt, die ältere Metrik-Listen-Ratsche grün, und eine in einer Kopie wieder eingeführte Kennungs-Liste lässt die Ratsche rot werden. — Beleg: Ratsche und Registertest gruen, HOECHSTSTAND 128 in tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py:39; 135 Tests PASSED
- [ ] **AC-7 (nachgelagert):** Given der Stand auf Staging, When Trip-Briefing und Orte-Mail (beide Sprachen), Telegram-Live und die Abnahmeläufe über `ssh henemm-pruefen` laufen, Then sind alle Validatoren grün und das Urteil ist per `write-verdict` mit genau diesen Ergebnissen geschrieben. — NACHGELAGERT

## Dialog

### Runde 1
Runde 1: Mutation F001 (Verdraengungsfilter in src/services/day_comparison.py:284 entfernt) -> 2 Tests rot (test_ac2_gefuehlte_temperatur_verdraengt_temperatur_im_vortagssatz de/en). Mutation F002 (_HOURLY_ENUM_FIELDS = {} in src/services/weather_snapshot.py:59) -> test_ac4_schnappschuss_stundenfelder_werden_wieder_enums rot. Beide Dateien exakt zurueckgespielt (git diff --quiet). Ratsche und Registertest gruen, HOECHSTSTAND 128 in tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py:39; 135 Tests PASSED.

### Runde 2
Runde 1 Nachtrag: Fuer AC-1/AC-3/AC-5 laufen test_katalog_kennungen_dienste_4095, tests/tdd/test_issue_654_telegram_thunder_drilldown.py, tests/tdd/test_sms_extended_metric_tokens.py und tests/tdd/test_telegram_windrichtung_ohne_geisterspalte.py: 50 PASSED, 0 failed. Produktcode seit dem ersten Dialog nur per Rebase bewegt.

### Runde 3
Confirmation AC-2/AC-4/AC-6. Code reference: src/services/day_comparison.py:284
Code reference: src/services/weather_snapshot.py:59
Code reference: tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py:39

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Eigene Pruefung durch Mutation und Testlauf, Artefakt docs/artifacts/katalog-kennungen-dienste-4095/nachpruefung-tests.txt

## Verdict
**VERIFIED**

F001 und F002 behoben: Verdraengungs-Mutation und Enum-Mutation werden von Tests gefangen, Ratsche gruen, HOECHSTSTAND 128. AC-1/3/5 nicht per Mutation neu geprueft; Produktcode seit Runde 1 nur per Rebase bewegt, die zugehoerigen Tests laufen gruen (50 passed).

## Geprüfte Dateien

- sha256:b6335266ca0a3c195f478895e6e1174d4ffef01cf17ec1ee1c09e7ad75aeaae4  src/services/weather_snapshot.py
- sha256:5f98bf6527fd349f5bfc40160ceb608a81bb853afdf0e8b79a67c9b2ca4c338d  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py

## Prüfbasis

- base: 23e469a5cc79816c39cfa6d6be48181e24cc614e
- blob:5e71d1e1db94681c17d56520eabc06b36d938624  src/services/weather_snapshot.py
- blob:35771e436f07f66bb3ffc504b0169bae2fd65efb  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py
- fp:4f984feb344404c6355d97d22092137d0633aa39f9b980361d94cdef27ab3d35  src/services/weather_snapshot.py
- fp:b36acab1f6895cb3b42182a5abc3f64372a34e031480f0ca20cd5f18f4edf108  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py
