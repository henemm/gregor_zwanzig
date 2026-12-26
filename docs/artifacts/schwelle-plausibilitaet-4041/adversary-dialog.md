# Adversary Dialog — schwelle-plausibilitaet-4041
Spec: docs/specs/fast/schwelle-plausibilitaet-4041.md
Datum: 2026-12-26 20:22

## Checkliste
- [x] **AC-1:** Given ein Segment-Ergebnis mit je einem Feld knapp unter und knapp über seinem Bereich, When die Plausibilitätsprüfung läuft, Then entsteht für jedes der 16 Felder die Warnung mit demselben Wortlaut wie vor dem Umbau. — Beleg: Confirmation AC-1. Code reference: src/services/weather_metrics.py:772. Status: CONFIRMED.
- [x] **AC-2:** Given Werte genau auf der unteren und oberen Grenze sowie fehlende Werte, When die Plausibilitätsprüfung läuft, Then entsteht für keines der 16 Felder eine Warnung. — Beleg: Confirmation AC-2. Code reference: src/output/metric_format.py:657
- [x] **AC-3:** Given eine im Katalog geänderte Grenze einer Kennung, When die Prüfung denselben Wert bewertet, Then folgt das Ergebnis und der Bereichstext der Warnung dem Katalog statt einer Zahl im Dienst. — Beleg: Confirmation AC-3. Code reference: src/app/metric_catalog.py:853
- [x] **AC-4:** Given der Stand nach dem Umbau, When die Ratsche „ein Katalog, eine Verarbeitung" läuft, Then ist sie grün mit 8 verbleibenden SCHWELLE-Funden in `weather_metrics.py` und um 16 gesenktem Höchststand. — Beleg: Confirmation AC-4. Code reference: src/services/weather_metrics.py:89.

## Dialog

### Runde 1
**Adversary:** Gleicher Wortlaut ist nur behauptet. Beweis gegen den alten Code, nicht gegen die neuen Tests.

**Beweis:** Die beiden Prüfmethoden aus HEAD (a9aabd9f5) und aus dem Arbeitsstand mit identischen Eingaben verglichen: 1984 Fälle (16 Felder, alle Grenzen +/- 1e-9 bis 1, None, NaN, +/-inf, -0.0, bool, numpy-Typen) plus ein Lauf mit allen 16 Feldern verletzt (16 Zeilen, gleiche Reihenfolge). Ausgabe identisch.
Gezielter Lauf (25 benannte Dateien, Netz gesperrt): Exit 0, Protokoll docs/artifacts/schwelle-plausibilitaet-4041/adversary-test-output.txt.
Gegenlauf neuer Tests gegen die alte Dienstdatei (Katalog und Funktion neu): rot sind genau die 16 Fälle test_geaenderte_kataloggrenze_wirkt_im_dienst, die Bestandsfälle bleiben grün.

Confirmation AC-1. Code reference: src/services/weather_metrics.py:772. Status: CONFIRMED.
Confirmation AC-2. Code reference: src/output/metric_format.py:657 (Grenzen eingeschlossen, None liefert None). Status: CONFIRMED.
Confirmation AC-3. Code reference: src/app/metric_catalog.py:853 (einzige Quelle der Bereiche, Text kommt aus der Funktion). Status: CONFIRMED.
Confirmation AC-4. Code reference: src/services/weather_metrics.py:89. Scanner meldet genau 8 SCHWELLE-Funde (Zeilen 89, 91, 104, 345, 346, 353, 355, 357: Wolken-Emoji und Wetter-Symbol), Liste 24 auf 8, Höchststand 269 auf 253. Status: CONFIRMED.

### Runde 2
**Adversary:** Grün beweist nicht, dass etwas bewacht ist. Ich verfälsche Dienst, Funktion, Katalog, Aufrufstellen und Ratsche einzeln.

**Beweis:** Alle angewendeten Verfälschungen wurden rot, keine überlebte. Danach alle Dateien per cmp identisch zur externen Sicherung.
- Funktion: immer None, None-Schutz weg, None als 0, untere bzw. obere Grenze exklusiv, NaN erlaubt, unbekannte Kennung still, Bereichstext als float.
- Dienst: jede der 16 Prüfungen entfernt; jede der 16 Kennungen vertauscht (auch die bereichsgleichen Paare wind/gust und cloud_total/humidity, gefangen durch test_geaenderte_kataloggrenze_wirkt_im_dienst); fester Bereichstext; feste Zahl statt Katalog.
- Wirkstelle: Aufruf in compute_basis_metrics bzw. compute_extended_metrics entfernt, gefangen durch test_wortlaut_und_reihenfolge_aus_der_stundenreihe.
- Katalog: jede der 30 Grenzen um 1 verschoben.
- Ratsche: Liste zurück auf 24, Höchststand 269 (json und py), neue feste Schwelle im Dienst, Register-Eintrag entfernt.

Regressionen: Aufrufer der Prüfmethoden sind nur weather_metrics.py:483 und :944; origin/main nicht voraus (0 Commits). Übergeordnete Vorgabe (#4041, #4017, #3825 aus AC-P1 von #3260) gelesen: kein Widerspruch; die 15 im Ticket entsprechen 15 Kennungen und 16 Prüfungen. Keine benannten Konstanten und keine Tabelle im Dienst.
Keine Befunde.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Vorbedingungen der Tests: SegmentWeatherSummary direkt gesetzt (Werte außerhalb des Bereichs kann ein Provider nur im Fehlerfall liefern, genau dafür ist die Prüfung da). Zusätzlich der Betriebsweg: NormalizedTimeseries über compute_basis_metrics und compute_extended_metrics mit echtem DebugBuffer (tests/tdd/test_4041_plausibilitaetsgrenzen.py, test_wortlaut_und_reihenfolge_aus_der_stundenreihe). Keine Mocks; monkeypatch nur auf den Katalogeintrag (AC-3), dasselbe dict-Objekt, das bereich_verletzt liest.

## Verdict
**VERIFIED**

AC-1 bis AC-4 belegt, Verhalten gegen den alten Stand in 1984 Fällen identisch, keine Verfälschung überlebt, keine Befunde.
Code reference: src/app/metric_catalog.py:853
Code reference: src/output/metric_format.py:657
Code reference: src/services/weather_metrics.py:772

## Geprüfte Dateien

- sha256:d13d349c6820826ace083e9d3843429c8ff7e530ace6c496f60b86d5a2a38804  src/app/metric_catalog.py
- sha256:f94c8e5290166574dec2e3b9bf849b712237984825c58b0442bc5efd3f114a38  src/output/metric_format.py
- sha256:21d42a8fb03b393cbf076d710bd6c24a769112f867c96e2b16fcf4292c336f00  src/services/weather_metrics.py

## Prüfbasis

- base: a9aabd9f54482b4e1fb6907dcefb12b8e186484d
- blob:025645feff73a31efda0ca12ab72cedd823eda32  src/app/metric_catalog.py
- blob:fb455772b423b2a4d7a6a9b11231b19fc0019ace  src/output/metric_format.py
- blob:af84151244f49544c5bbf7b260f8a8a8a8a28ead  src/services/weather_metrics.py
- fp:f3c18ad3e9e6076a7e0bb3a99efd686b82a2386dc95561c2fc59179838e7d105  src/app/metric_catalog.py
- fp:faedef096fe2dd5be04993e85b855d4aca226327fcb1ea64b3c4aea8952d619b  src/output/metric_format.py
- fp:f092bcae40ff8c8d000c32d697af74a7c3fe623636c4bbcfba132e34f20ce8c4  src/services/weather_metrics.py
