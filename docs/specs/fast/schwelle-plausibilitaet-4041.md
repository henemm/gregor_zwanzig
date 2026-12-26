---
entity_id: schwelle_plausibilitaet_4041
type: fast
created: 2026-12-26
status: draft
supersedes: []
---

# Mini-Spec: Plausibilitätsgrenzen in den Katalog (#4041)

**Issue #4041** (S6d3c), Teil von #4017 / #3825 (Ratsche „ein Katalog, eine
Verarbeitung" auf null, AC-P1 aus #3260, ADR-0127). Keine sichtbare Änderung:
die Prüfung warnt bei denselben Werten mit demselben Wortlaut.

## Ist

`src/services/weather_metrics.py`, `_validate_plausibility` und
`_validate_extended_plausibility`, vergleichen 16 Summenfelder mit festen
Zahlen und schreiben bei Verletzung eine `WARNING` in den Debug-Puffer.
Es sind 16 Funde SCHWELLE zu 15 Katalog-Kennungen (`temperature` gilt für
`temp_min_c` und `temp_max_c`); das Ticket nennt 15.

## Soll

1. **Katalog** `src/app/metric_catalog.py`: `PLAUSIBEL_BEREICH`
   (Kennung → `(unten, oben)`, ganze Zahlen, Grenzen eingeschlossen), mit
   genau diesen 15 Einträgen:

   | Kennung | Bereich | Summenfeld |
   |---|---|---|
   | temperature | -50..50 | temp_min_c, temp_max_c |
   | wind | 0..300 | wind_max_kmh |
   | gust | 0..300 | gust_max_kmh |
   | precipitation | 0..500 | precip_sum_mm |
   | cloud_total | 0..100 | cloud_avg_pct |
   | humidity | 0..100 | humidity_avg_pct |
   | visibility | 0..100000 | visibility_min_m |
   | dewpoint | -50..40 | dewpoint_avg_c |
   | pressure | 800..1100 | pressure_avg_hpa |
   | wind_chill | -60..30 | wind_chill_min_c |
   | snow_depth | 0..1000 | snow_depth_cm |
   | freezing_level | 0..6000 | freezing_level_m |
   | rain_probability | 0..100 | pop_max_pct |
   | cape | 0..5000 | cape_max_jkg |
   | uv_index | 0..15 | uv_index_max |

2. **Verarbeitung** `src/output/metric_format.py`: neue Funktion
   `bereich_verletzt(metric_id, wert) -> Optional[str]`: `None`, wenn der
   Wert fehlt oder im Bereich liegt, sonst der Bereichstext `"unten..oben"`.
   `NaN` gilt wie heute als verletzt. Unbekannte Kennung → `KeyError`.
3. **Dienst** `weather_metrics.py`: alle 16 Prüfungen fragen
   `bereich_verletzt`; Warntexte bleiben zeichengleich, der Bereich im Text
   kommt aus der Funktion. Die Zahlenlisten in den Docstrings entfallen
   zugunsten eines Verweises auf den Katalog. Keine benannten Konstanten im
   Dienst, keine Tabelle (Feld, Kennung) als Umgehung.
4. **Ratsche mitsenken:** `SCHWELLE` von `weather_metrics.py` 24 → 8 in
   `tests/unit/ein_katalog_ausnahmen.json` (per `--schreibe-ausnahmen`),
   `hoechststand` und `HOECHSTSTAND` um 16 senken (Stand heute 269 → 253)
   mit Vermerk `#4041`. Die übrigen 8 Funde (Wetter-Symbol und Wolken-Emoji)
   sind nicht Teil dieses Tickets.

Vor dem Bau `origin/main` holen (Schwester-Scheiben berühren Katalog und
`metric_format` parallel; Konflikte dort per Rebase lösen).

## Scope

- `src/app/metric_catalog.py`
- `src/output/metric_format.py`
- `src/services/weather_metrics.py`
- `tests/tdd/test_4041_plausibilitaetsgrenzen.py` (neu)
- `tests/unit/ein_katalog_ausnahmen.json`
- `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`

Nicht dabei: geänderte Grenzwerte, Änderungen an Mails oder SMS.

## Test Plan

- `tests/tdd/test_4041_plausibilitaetsgrenzen.py`: echte
  `WeatherMetricsService`-Instanz mit echtem `DebugBuffer`, echte
  `SegmentWeatherSummary`, keine Mocks. Erst die Bestandswarnungen
  festschreiben (vor dem Umbau grün), Katalog- und Funktionsfälle zuerst rot.
- Ratsche `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`.
- Gezielter Lauf der vorhandenen Tests zu `weather_metrics`.

## Definition of Done

- AC-1 bis AC-4 durch die Tests oben belegt, Ratsche grün.
- CI grün, auf Staging und Produktion ausgeliefert, Selbsttest Exit 0.
- Stand in #4041 und #4017 vermerkt.

## Acceptance Criteria

- **AC-1:** Given ein Segment-Ergebnis mit je einem Feld knapp unter und knapp über seinem Bereich, When die Plausibilitätsprüfung läuft, Then entsteht für jedes der 16 Felder die Warnung mit demselben Wortlaut wie vor dem Umbau.
- **AC-2:** Given Werte genau auf der unteren und oberen Grenze sowie fehlende Werte, When die Plausibilitätsprüfung läuft, Then entsteht für keines der 16 Felder eine Warnung.
- **AC-3:** Given eine im Katalog geänderte Grenze einer Kennung, When die Prüfung denselben Wert bewertet, Then folgt das Ergebnis und der Bereichstext der Warnung dem Katalog statt einer Zahl im Dienst.
- **AC-4:** Given der Stand nach dem Umbau, When die Ratsche „ein Katalog, eine Verarbeitung" läuft, Then ist sie grün mit 8 verbleibenden SCHWELLE-Funden in `weather_metrics.py` und um 16 gesenktem Höchststand.

## Klarstellungen

- `tests/helpers/metrik_listen_scan.py` gehört zum Scope: `PLAUSIBEL_BEREICH` wird dort registriert (Wächter `test_metrik_listen_register_ratchet.py`).
