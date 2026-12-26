---
entity_id: schwelle_trip_orte_token_4040
type: fast
created: 2026-12-26
status: draft
supersedes: []
---

# Mini-Spec: Null-Regeln in Trip-Adapter, Orte-SMS und Token-Metriken in den Katalog (#4040)

**Issue #4040** (S6d3b), Teil von #4017 / #3825 (Ratsche „ein Katalog, eine
Verarbeitung" auf null, AC-P1 aus #3260, ADR-0127). Schwester von #4039
(Muster `STUNDENWERT_NUR_UEBER_NULL` / `metric_format.stundenwert_zaehlt`,
bereits auf main). Keine sichtbare Änderung: Trip-Detailzeilen, Orte-SMS und
Token-Texte bleiben Zeichen für Zeichen gleich.

## Ist

7 Funde SCHWELLE, jeweils eigene Null-Vergleiche im Renderer:

- `src/output/adapters/trip_result.py` (4): Wegpunkt-Detail
  `dp.precip_1h_mm > 0` und `dp.snow_new_acc_cm > 0` (Z. ~118/120), Tageswerte
  `summary.precipitation.value > 0` und `summary.snow_new.value > 0`
  (Z. ~176/179): Zeile „Niederschlag“/„Neuschnee“ nur bei Wert über null.
- `src/output/renderers/orte_sms.py` (1): `_je_stunde(..., nur_positiv)` mit
  `wert <= 0` (Z. ~122); Aufrufer: 12 Proben aus `_PROBEN_POSITIV`, dazu
  `snowfall_limit_hourly` (Schneefallgrenze 0 = kein Wert) und
  `thunder_hourly`.
- `src/output/tokens/metrics.py` (2): `peak.value <= 0` → Token `-`
  (Z. ~95, gilt für jedes Symbol der Funktion) und
  `_STUFEN_RANG.get(ampel_stufe(...), 0) > 0` (Z. ~50, „ab Gelb“; doppelt zu
  `app.ampel._GELB_ODER_SCHLECHTER`).

Ausnahmeliste: trip_result.py 4, orte_sms.py 1, tokens/metrics.py 2;
Höchststand 269.

## Soll

Gleiches Muster wie #4039: Regel als Daten im Katalog, ein Leser in
`metric_format`, Renderer fragen nur noch den Leser.

1. **Katalog** `src/app/metric_catalog.py`:
   - `STUNDENWERT_NUR_UEBER_NULL` bekommt `snowfall_limit` dazu (14 statt 13;
     Schneefallgrenze ≤ 0 = kein Wert, Orte-SMS; Trip-SMS fragt sie nicht,
     keine Wirkung dort).
   - Neue Menge `ANZEIGE_NUR_UEBER_NULL: frozenset({"precipitation",
     "fresh_snow"})`: Zeile erscheint nur bei Wert über null; Leser
     `metric_format.anzeige_zaehlt`.
2. **Verarbeitung** `src/output/metric_format.py`:
   - `anzeige_zaehlt(metric_id, wert) -> bool`: `None` → False; Kennung in
     `ANZEIGE_NUR_UEBER_NULL` → `wert > 0`; sonst True.
   - `spitze_zaehlt(wert) -> bool`: `None` → False, sonst `wert > 0`
     (Spitzenwert eines Stunden-Tokens zählt nur über null; gilt für jedes
     Symbol von `render_threshold_peak_value`, deshalb kennungsfrei, weil die
     Aufrufer dort nur Symbole kennen).
   - `stufe_ab_gelb(stufe) -> bool`: `stufe in {"yellow","orange","red"}`
     (liest `app.ampel._GELB_ODER_SCHLECHTER`, kein zweites Rang-Dict).
   Die einzigen Zahlenvergleiche dieser Regeln stehen in `metric_format`.
3. **Renderer:**
   - `trip_result.py`: vier Stellen → `anzeige_zaehlt("precipitation", …)`
     bzw. `anzeige_zaehlt("fresh_snow", …)`.
   - `orte_sms.py`: `_je_stunde(paare, *, kennung, tiefst)` statt
     `nur_positiv`; `kennung` ist die Katalog-Kennung und wird an
     `stundenwert_zaehlt` gereicht, `None` = ohne Filter (Tiefstwert-Proben).
     `_PROBEN_POSITIV` trägt die Katalog-Kennung je Probe (`R`→precipitation,
     `PR`→rain_probability, `W`→wind, `G`→gust, `HU`→humidity,
     `DP`→dewpoint, `CP`→cape, `UV`→uv_index, `CT/CL/CM/CH`→cloud_*);
     `snowfall_limit_hourly`→snowfall_limit, `thunder_hourly`→thunder.
   - `tokens/metrics.py`: `peak.value <= 0` → `not spitze_zaehlt(peak.value)`;
     `_STUFEN_RANG`-Vergleich → `stufe_ab_gelb(ampel_stufe(s.value))`;
     lokales `_STUFEN_RANG` entfällt, falls sonst ungenutzt.
   Keine benannte Konstante, keine lokale Hilfsfunktion mit Zahlenvergleich
   als Umgehung.
4. **Ratsche mitsenken:** die drei Dateien verlieren ihren Eintrag in
   `tests/unit/ein_katalog_ausnahmen.json` (per `--schreibe-ausnahmen`),
   `hoechststand` und `HOECHSTSTAND` 269 → 262 (−7) mit Vermerk `#4040`.

## Scope

- Geändert: `src/app/metric_catalog.py` (+1 Eintrag, +Menge ~5 Zeilen),
  `src/output/metric_format.py` (+3 Funktionen ~25 Zeilen),
  `src/output/adapters/trip_result.py`, `src/output/renderers/orte_sms.py`,
  `src/output/tokens/metrics.py`.
- Tests: Ausnahmeliste, Ratsche-Höchststand, neu
  `tests/unit/test_null_regeln_4040.py`; `tests/unit/test_stundenwert_zaehlt_4039.py`
  AC-1 von 13 auf 14 Kennungen angepasst (Schneefallgrenze).
- Kein Frontend, kein Go, keine Nutzertexte (i18n unberührt), keine
  Datenmodell-Änderung.
- Nicht dabei: andere Aufrufer/Dateien mit SCHWELLE (Schwester-Scheiben
  #4041–#4046); Taupunkt-unter-null-Verhalten bleibt wie heute.
- Vor dem Bau `origin/main` holen (Schwester-Scheiben berühren Katalog und
  `metric_format` parallel; Konflikte per Rebase lösen).

## Test Plan

- **Vorher-Nachher (Golden), in TDD-RED auf unverändertem Stand
  aufgezeichnet:** (a) Wegpunkt-Detail und Tagesübersicht des Trip-Adapters
  mit Niederschlag/Neuschnee je `0`, `None`, positiv; (b) Orte-SMS für feste
  erfundene Eingaben, je Probe Stunden mit 0, negativ, `None`, positiv,
  Schneefallgrenze 0 und >0, Gewitter-Stufen; (c) Token-Texte
  `render_threshold_peak_value` mit Werten ≤ 0, > 0, Schwelle und
  Ampelstufen grün/gelb/orange/rot. Nach dem Umbau unverändert.
- RED: Regeltests für `anzeige_zaehlt`, `spitze_zaehlt`, `stufe_ab_gelb`,
  Katalogmengen; Ratsche mit Höchststand 262 und ohne die drei Einträge rot
  (Ist 7 Funde).
- GREEN: `uv run pytest tests/unit/test_null_regeln_4040.py
  tests/unit/test_stundenwert_zaehlt_4039.py
  tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` plus die
  vorhandenen Tests zu Orte-SMS, Trip-Adapter und Token-Metriken.
- Gegenprobe: `> 0` zu `>= 0` verfälscht bzw. Kennung aus der Menge entfernt
  → Golden rot.

## Definition of Done

- AC-1 bis AC-5 durch Tests belegt, AC-6 nach Deploy per `workflow.py nachweis`.
- Alle 6 CI-Checks grün; Issue #4040 mit Beleg kommentiert und geschlossen;
  Stand in #4017 vermerkt.

## Acceptance Criteria

- **AC-1:** Given der Katalog, When `ANZEIGE_NUR_UEBER_NULL` und `STUNDENWERT_NUR_UEBER_NULL` gelesen werden, Then enthält die erste genau precipitation und fresh_snow, die zweite die bisherigen 13 Kennungen plus snowfall_limit, und jede ist eine echte Katalog-Kennung.
- **AC-2:** Given `metric_format`, When `anzeige_zaehlt` für precipitation oder fresh_snow mit `0`, `-1`, `None`, `0.1` aufgerufen wird, Then liefert sie False, False, False, True; `spitze_zaehlt` liefert für `0`, `-1`, `None`, `0.1` False, False, False, True; `stufe_ab_gelb` ist True für yellow, orange, red und False für green und None.
- **AC-3:** Given feste Eingaben für Wegpunkt-Detail und Tagesübersicht des Trip-Adapters (Niederschlag und Neuschnee 0, None, positiv), When sie nach dem Umbau gerendert werden, Then sind die Zeilen („Niederschlag: …“, „Neuschnee“, „trocken“) Zeichen für Zeichen gleich dem vor dem Umbau aufgezeichneten Text.
- **AC-4:** Given feste Orte-Eingaben mit Stundenwerten 0, negativ, None und positiv je Probe sowie Schneefallgrenze 0 und Gewitterstufen, und Token-Eingaben mit Spitzenwert ≤ 0, > 0 und Ampelstufen, When Orte-SMS und Tokens nach dem Umbau erzeugt werden, Then sind alle Texte Zeichen für Zeichen gleich den vor dem Umbau aufgezeichneten.
- **AC-5:** Given der Katalog-Scan über `src/`, When er läuft, Then meldet er für trip_result.py, orte_sms.py und tokens/metrics.py keinen Fund (keine Art), die Ausnahmeliste hat keinen Eintrag dieser drei Dateien, die Ratsche ist mit Höchststand 262 grün; When in einer Kopie eine Kennung aus der Menge entfernt oder `> 0` zu `>= 0` verfälscht wird, Then weicht ein aufgezeichneter Text ab.
- **AC-6 (nachgelagert):** Given der Stand ist auf Produktion ausgeliefert, When der Prod-Selftest läuft, Then endet er mit Exit 0 und Trip-Briefing sowie Orte-SMS entstehen weiter ohne Fehler.
