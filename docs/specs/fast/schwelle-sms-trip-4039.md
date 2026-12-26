---
entity_id: schwelle_sms_trip_4039
type: fast
created: 2026-12-26
status: draft
supersedes: []
---

# Mini-Spec: Null-Regel der Trip-SMS-Stundenwerte in den Katalog (#4039)

**Issue #4039** (S6d3a), Teil von #4017 / #3825 (Ratsche „ein Katalog, eine
Verarbeitung" auf null, AC-P1 aus #3260, ADR-0127). Keine sichtbare Änderung:
die Trip-SMS bleibt Zeichen für Zeichen gleich.

## Ist

`src/output/renderers/sms_trip.py` sammelt die Stundenwerte für die
Stunden-Token (Beginn@h, Spitze@h) und legt selbst fest, welcher Wert zählt:

- Stunden-Schleife (Z. ~350–385): `dp.<feld> > 0` für Niederschlag, Wind,
  Böen, Luftfeuchte, Taupunkt, CAPE, UV, Bewölkung gesamt/tief/mittel/hoch
  (11 Funde SCHWELLE); dazu ohne Fund (lokale Variable, blinder Fleck der
  Erkennung) `pop > 0` (Regenwahrscheinlichkeit) und `th_val > 0` (Gewitter).
- Fail-soft-Rückfall ohne Stundenreihe (Z. ~411–417): `agg.<feld> > 0` für
  Niederschlagssumme, Wind-, Böen-Maximum, Regenwahrscheinlichkeit (4 Funde).
- Sichtweite, Nullgradgrenze, gefühlte Temperatur zählen schon heute ohne
  Null-Filter (Klasse (b), negative Werte gültig).

Ausnahmeliste: `sms_trip.py` SCHWELLE 15, Höchststand 284.

## Soll

Muster `STUNDEN_MARKE` / `metric_format.stunden_marke_erlaubt`:

1. **Katalog** `src/app/metric_catalog.py`: neue Menge
   `STUNDENWERT_NUR_UEBER_NULL: frozenset` neben `NULL_KEIN_WERT`, je Metrik
   ein Eintrag, genau diese 13 Katalog-Kennungen: `precipitation`, `wind`,
   `gust`, `rain_probability`, `thunder`, `humidity`, `dewpoint`, `cape`,
   `uv_index`, `cloud_total`, `cloud_low`, `cloud_mid`, `cloud_high`.
   Kommentar: Stundenwert zählt für die Stunden-Token nur über null; Leser
   `metric_format.stundenwert_zaehlt`.
2. **Verarbeitung** `src/output/metric_format.py`: neue Funktion
   `stundenwert_zaehlt(metric_id, wert) -> bool`: `None` → `False`;
   Kennung in der Menge → `wert > 0`; sonst `True`. Der einzige
   Zahlenvergleich dieser Regel steht hier.
3. **Renderer** `sms_trip.py`: alle 17 Stellen (13 in der Stunden-Schleife
   inkl. Regenwahrscheinlichkeit und Gewitter, 4 im Rückfall) fragen
   `stundenwert_zaehlt(<kennung>, <wert>)` statt `is not None and … > 0`.
   Keine benannte Konstante, keine lokale Hilfsfunktion mit Zahlenvergleich
   als Umgehung. Klasse (b) bleibt unverändert.
4. **Ratsche mitsenken:** Eintrag `src/output/renderers/sms_trip.py` in
   `tests/unit/ein_katalog_ausnahmen.json` entfällt (per
   `--schreibe-ausnahmen`), `hoechststand` und `HOECHSTSTAND` 284 → 269
   (−15) mit Vermerk `#4039`.

Vor dem Bau `origin/main` holen (Schwester-Scheiben #4040–#4046 berühren
Katalog und `metric_format` parallel; Konflikte dort per Rebase lösen).

## Scope

- Geändert: `src/app/metric_catalog.py` (+ Menge, ~5 Zeilen),
  `src/output/metric_format.py` (+ Funktion, ~12 Zeilen),
  `src/output/renderers/sms_trip.py` (17 Bedingungen ersetzt, Import).
- Tests: Eintrag in `tests/unit/ein_katalog_ausnahmen.json` und
  Höchststand in der Ratsche; neu `tests/unit/test_stundenwert_zaehlt_4039.py` (Regel +
  Vorher-Nachher-Vergleich).
- Kein Frontend, kein Go, keine Nutzertexte (i18n unberührt), keine
  Datenmodell-Änderung.
- Nicht dabei: Taupunkt unter null zählt weiter nicht (heutiges Verhalten,
  Known Limitations Punkt 8 aus #1660); eine Änderung wäre sichtbar und
  bräuchte eine eigene PO-Entscheidung.

## Test Plan

- **Vorher-Nachher (Golden):** In TDD-RED auf dem unveränderten Stand je
  Berichtsart (morning, evening) die Trip-SMS für feste, erfundene
  Eingaben erzeugen und als erwartete Texte in den Test schreiben. Eingaben:
  Etappen mit Stundenreihe, in der jede der 13 Metriken Stunden mit `0`,
  negativem Wert, `None` und positivem Wert hat (Spitze und Beginn in
  verschiedenen Stunden), plus eine Etappe ohne Stundenreihe (Rückfall mit
  Aggregat `0` und `> 0`), alle Metriken aktiviert. Nach dem Umbau
  unverändert grün.
- RED: Regeltest für `stundenwert_zaehlt` und die Katalogmenge rot (fehlen);
  Ratsche mit gesenktem Höchststand 269 und ohne `sms_trip.py`-Eintrag rot
  (Ist 15 Funde).
- GREEN: `uv run pytest tests/unit/test_stundenwert_zaehlt_4039.py
  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py
  tests/unit/test_sms_trip.py` plus die SMS-Token-Tests
  (`tests/` mit `sms` im Namen) grün.
- Gegenprobe: Kennung aus der Menge entfernt bzw. `> 0` zu `>= 0`
  verfälscht → Golden rot.

## Definition of Done

- AC-1 bis AC-4 durch Tests belegt, AC-5 nach Deploy per `workflow.py nachweis`.
- Alle 6 CI-Checks grün; Issue #4039 mit Beleg kommentiert und geschlossen;
  Stand in #4017 vermerkt.

## Acceptance Criteria

- **AC-1:** Given der Katalog, When `STUNDENWERT_NUR_UEBER_NULL` gelesen wird, Then enthält die Menge genau die 13 Kennungen precipitation, wind, gust, rain_probability, thunder, humidity, dewpoint, cape, uv_index, cloud_total, cloud_low, cloud_mid, cloud_high, und jede ist eine echte Katalog-Kennung.
- **AC-2:** Given `metric_format.stundenwert_zaehlt`, When sie für eine Kennung der Menge mit `0`, `-1`, `None` und `0.1` aufgerufen wird, Then liefert sie False, False, False, True; When sie für visibility, freezing_level oder wind_chill mit `0` oder `-5` aufgerufen wird, Then liefert sie True und bei `None` False.
- **AC-3:** Given feste Trip-Eingaben mit Stunden 0, negativ, leer und positiv je Metrik sowie einer Etappe ohne Stundenreihe, When die Trip-SMS (morning und evening) nach dem Umbau erzeugt wird, Then ist der Text Zeichen für Zeichen gleich dem vor dem Umbau aufgezeichneten Text.
- **AC-4:** Given der Katalog-Scan, When er über `src/` läuft, Then meldet er für `sms_trip.py` keinen Fund (keine Art), die Ausnahmeliste hat keinen `sms_trip.py`-Eintrag und die Ratsche ist mit Höchststand 269 grün; When in einer Kopie eine Kennung aus der Menge entfernt wird, Then weicht die erzeugte SMS vom aufgezeichneten Text ab (die Regel wirkt im Renderer).
- **AC-5 (nachgelagert):** Given der Stand ist auf Produktion ausgeliefert, When der Prod-Selftest läuft, Then endet er mit Exit 0 und der Trip-Briefing-Versand erzeugt weiter SMS-Texte ohne Fehler.
