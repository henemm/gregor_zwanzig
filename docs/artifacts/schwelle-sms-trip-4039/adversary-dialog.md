# Adversary Dialog — schwelle-sms-trip-4039
Spec: docs/specs/fast/schwelle-sms-trip-4039.md
Datum: 2026-12-26 17:44

## Checkliste
- [x] **AC-1:** Given der Katalog, When `STUNDENWERT_NUR_UEBER_NULL` gelesen wird, Then enthält die Menge genau die 13 Kennungen precipitation, wind, gust, rain_probability, thunder, humidity, dewpoint, cape, uv_index, cloud_total, cloud_low, cloud_mid, cloud_high, und jede ist eine echte Katalog-Kennung. — Beleg: 17 von 17 getoetet
- [x] **AC-2:** Given `metric_format.stundenwert_zaehlt`, When sie für eine Kennung der Menge mit `0`, `-1`, `None` und `0.1` aufgerufen wird, Then liefert sie False, False, False, True; When sie für visibility, freezing_level oder wind_chill mit `0` oder `-5` aufgerufen wird, Then liefert sie True und bei `None` False. — Beleg: 17 von 17 getoetet
- [x] **AC-3:** Given feste Trip-Eingaben mit Stunden 0, negativ, leer und positiv je Metrik sowie einer Etappe ohne Stundenreihe, When die Trip-SMS (morning und evening) nach dem Umbau erzeugt wird, Then ist der Text Zeichen für Zeichen gleich dem vor dem Umbau aufgezeichneten Text. — Beleg: 17 von 17 getoetet
- [x] **AC-4:** Given der Katalog-Scan, When er über `src/` läuft, Then meldet er für `sms_trip.py` keinen Fund (keine Art), die Ausnahmeliste hat keinen `sms_trip.py`-Eintrag und die Ratsche ist mit Höchststand 269 grün; When in einer Kopie eine Kennung aus der Menge entfernt wird, Then weicht die erzeugte SMS vom aufgezeichneten Text ab (die Regel wirkt im Renderer). — Beleg: 17 von 17 getoetet
- [ ] **AC-5 (nachgelagert):** Given der Stand ist auf Produktion ausgeliefert, When der Prod-Selftest läuft, Then endet er mit Exit 0 und der Trip-Briefing-Versand erzeugt weiter SMS-Texte ohne Fehler. — NACHGELAGERT

## Dialog

### Runde 1
Runde 1 (Nachpruefung F001): Alle 17 stundenwert_zaehlt-Aufrufe in src/output/renderers/sms_trip.py (13 Stundenreihe Z.355-390, 4 Rueckfall Z.416-422) einzeln per String-Ersetzung Kennung->"zzz" mutiert (Sicherung ausserhalb von git, Skript im Scratchpad, danach per diff identisch). Ergebnis: 17 von 17 getoetet, auch thunder, humidity, cape, cloud_mid, cloud_high; gegengeprueft cloud_mid: rot ist test_ac4_stundenreihe_nur_werte_ueber_null[cloud_mid_pct]. Tests rechnen das Erwartete selbst (_erwartete_reihe nutzt wert > 0 und eine eigene Gewitter-Tabelle), kein Import von stundenwert_zaehlt in der Berechnung; Rueckfalltest mit festen Literalwerten. Gezielte Testdatei gruen (Ausgabe: docs/artifacts/schwelle-sms-trip-4039/nachpruefung-pytest.txt).

### Runde 2
Runde 2: Gegenfrage Wirkort - die Tests pruefen die Stundenreihe am DailyForecast (Uebergabe des Renderers an die Token-Schicht), also dort, wo die Regel wirkt, nicht nur im Katalog; AC-3 Golden deckt die sichtbaren Token zusaetzlich. Mutation an den Aufrufstellen ist an der Nutzerstelle erfolgt. Quelltext nach Mutationslauf identisch zur Sicherung, git status sauber. Keine neuen Befunde.

### Runde 3
Runde 3 (Datei-Belege):
Code reference: src/app/metric_catalog.py:844
Code reference: src/output/metric_format.py:641
Code reference: src/output/renderers/sms_trip.py:355

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Keine externen Vorbedingungen; Testdaten stammen aus der Testdatei selbst (feste Stundenreihen), Quelltext-Stand Commit 739619540.

## Verdict
**VERIFIED**

Befund F001 behoben: 17 von 17 Mutationen der stundenwert_zaehlt-Kennung in sms_trip.py werden von der Testdatei getoetet; Tests ohne Spiegelung; Testdatei gruen; Quelltext nach Mutation identisch.

## Geprüfte Dateien

- sha256:10c7a577d33134af3df3d49e9fe6fb0e6e83311b6267dac248da44a97de88d68  src/app/metric_catalog.py
- sha256:fd8231f31554d8f2f47ac5770e40f087a80ee0c86b0da01cd6dd33a8b28e7962  src/output/metric_format.py
- sha256:556d2d555093c09d3a862ef3530316c4b11d2d0a89424b73da9ecc51952663e4  src/output/renderers/sms_trip.py

## Prüfbasis

- base: 17946d077f3a50b08709ef4197c9fa72ed322abf
- blob:bf5746f474707bacfe37cc84e8ca8811ef7e7237  src/app/metric_catalog.py
- blob:3dab1f42f1a4439b82e99a7c3e8235eb65e47b6d  src/output/metric_format.py
- blob:9301a9022cfd173797e748e4712b935bfdb03ac2  src/output/renderers/sms_trip.py
- fp:395a39602f1630e3235f19eb53687bfdce06cf35702255251a93aa7d7d8a9cd2  src/app/metric_catalog.py
- fp:5747d0d4b6bf65aca4fcab8859c717351cc4fbfa888b979f15a939dfa9360f33  src/output/metric_format.py
- fp:40f243aa335613a39ef4cbf1d4320db67b325905a34f51df3d32c942699d4d51  src/output/renderers/sms_trip.py
