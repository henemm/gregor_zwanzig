---
entity_id: schwelle_formelgrenzen_4046
type: fast
created: 2026-12-27
status: draft
supersedes: []
---

# Mini-Spec: Formelgrenzen und Vergleiche ohne Messwert (#4046)

**Issue #4046** (S6d3h), Teil von #4017 / #3825 (Ratsche „ein Katalog, eine
Verarbeitung" auf null, ADR-0127). Muster wie #4043/#4045. Keine sichtbare
Änderung: jede Ausgabe bleibt für jeden Eingabewert gleich.

## Ist

10 Funde SCHWELLE:

- `src/providers/geosphere.py` (5): Gültigkeitsbereich der Windchill-Formel
  (`temp_c > 10 or wind_kmh < 4.8`, 2 Funde in einer Zeile), Windchill nur bei
  `wind_kmh > 0`, Niederschlag je Stunde nur wenn `> 0` (sonst `0`, 2 Zeilen).
- `src/services/parallel_fetch.py` (1): `_env_int` nimmt nur Werte `> 0`
  (Umgebungsvariable, kein Messwert, Name `value` trifft das Muster zufällig).
- `src/core/segment_builder.py` (3): Gehgeschwindigkeiten (km/h, m/h) — kein
  Wetterwert.
- `api/routers/compare.py` (1): Stundenbereich `0 <= wert <= 23` — Uhrzeit.

## Soll

1. **Katalog** `src/app/metric_catalog.py`: `WINDCHILL_GUELTIG_BIS_TEMP_C = 10`,
   `WINDCHILL_GUELTIG_AB_WIND_KMH = 4.8` (beide einschließlich).
2. **Verarbeitung** `src/output/metric_format.py`: `windchill_gueltig(temp_c,
   wind_kmh)` (Grenzen aus dem Katalog), `ist_positiv(wert)` (echt über null).
3. **geosphere.py** ruft diese Funktionen; Rundung und `0`-Ersatz bleiben.
4. **segment_builder.py:** eine Hilfsfunktion `_dauer_h(menge, pro_stunde)`
   (0 bei `pro_stunde <= 0`), kein Vergleich mit einem Messwertnamen.
5. **compare.py:** Stundenbereich als `wert not in range(24)`.
6. **parallel_fetch.py:** Variable ohne Messwertnamen (`zahl`).
7. **Ratsche:** `SCHWELLE` der vier Dateien in
   `tests/unit/ein_katalog_ausnahmen.json` auf 0, `hoechststand` und
   `HOECHSTSTAND` 227 → 217 (Vermerk `#4046`); keine benannten Konstanten als
   Umgehung. Vor dem Merge auf aktuellen `origin/main` bringen (#4044 / PR 4073
   ändert dieselbe Liste).

## Scope

- `src/app/metric_catalog.py`, `src/output/metric_format.py`
- `src/providers/geosphere.py`, `src/services/parallel_fetch.py`
- `src/core/segment_builder.py`, `api/routers/compare.py`
- `tests/tdd/test_4046_formelgrenzen.py` (neu)
- `tests/unit/ein_katalog_ausnahmen.json`,
  `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`

Nicht dabei: geänderte Grenzwerte oder Texte, übrige Arten der Ratsche.

## Test Plan

`tests/tdd/test_4046_formelgrenzen.py`: echte Funktionen, keine Mocks.
Windchill an jeder Grenze (10 / 4.8, knapp darunter und darüber) über
`_calculate_wind_chill`, Windchill- und Niederschlagswerte über die
Geosphere-Umwandlung (Windstille, negative Differenz), `_env_int`,
Wanderzeit mit Geschwindigkeit 0 / negativ, Stundenbereich -1/0/23/24;
Katalog-Wirksamkeit durch geänderte Katalogdaten. Ratsche, bestehende Tests der
Stellen; Staging-Prüfer.

## Definition of Done

AC-1 bis AC-5 belegt, Ratsche grün, CI grün, auf Staging und Produktion
ausgeliefert, Selbsttest Exit 0, Stand in #4046 und #4017 vermerkt.

## Acceptance Criteria

- **AC-1:** Given Temperatur und Wind knapp unter, genau auf und knapp über 10 Grad bzw. 4.8 km/h, When die gefühlte Temperatur berechnet wird, Then ist das Ergebnis für jeden Wert dasselbe wie vor dem Umbau.
- **AC-2:** Given Windstille, kleiner Wind, Niederschlags-Differenz null, positiv und negativ, When der Geosphere-Datenpunkt gebildet wird, Then sind gefühlte Temperatur, Niederschlag je Stunde und Niederschlagsrate dieselben wie vor dem Umbau.
- **AC-3:** Given Gehgeschwindigkeit null, negativ und positiv sowie Aufstieg und Abstieg null, When die Wanderzeit berechnet wird, Then ist sie für jeden Wert dieselbe wie vor dem Umbau.
- **AC-4:** Given Stunden -1, 0, 23 und 24 im Vergleich sowie Umgebungswerte 0, -1 und 5, When die Eingaben geprüft werden, Then gelten dieselben Werte wie vorher (Stunde 0 und 23 gültig, -1 und 24 abgelehnt; nur positive Umgebungswerte, sonst Vorgabe).
- **AC-5:** Given der Stand nach dem Umbau, When die Ratsche „ein Katalog, eine Verarbeitung" läuft, Then ist sie grün mit 0 SCHWELLE-Funden in den vier Dateien und einem auf 217 gesenkten Höchststand; eine im Katalog geänderte Windchill-Grenze wirkt auf die Berechnung.
