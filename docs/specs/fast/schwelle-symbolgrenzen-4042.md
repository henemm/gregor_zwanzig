---
entity_id: schwelle_symbolgrenzen_4042
type: fast
created: 2026-12-26
status: draft
supersedes: []
---

# Mini-Spec: Wort- und Symbolgrenzen in den Katalog (#4042)

**Issue #4042** (S6d3d), Teil von #4017 / #3825 (Ratsche „ein Katalog, eine
Verarbeitung" auf null, AC-P1 aus #3260, ADR-0127). Keine sichtbare Änderung:
Symbole und Emoji bleiben für jeden Eingabewert gleich.

## Ist

`src/services/weather_metrics.py` entscheidet Wetter-Emoji mit festen Zahlen:

- `_night_emoji` (Nacht, nach Wolken %): `<40` 🌙, `<80` 🌙☁️, sonst ☁️ (fehlend = 🌙).
- `_dni_emoji` (Tag, nach Direktstrahlung W/m²): `>=600` ☀️, `>=300` 🌤️,
  `>=120` ⛅, `>0` 🌥️, sonst ☁️; die drei oberen Grenzen stehen als
  Modulkonstanten `_DNI_*` (benannte Konstanten, blinder Fleck der Erkennung).
- `get_weather_symbol` (Altweg für `compare.py`): Niederschlag `>0.5` mm → ❄️
  bei `<0` °C, sonst 🌧️; sonst Wolken `<20` ☀️, `<50` ⛅, `<80` 🌥️, sonst ☁️;
  fehlende Wolken `?`.

Die Erkennung meldet dort 8 Funde SCHWELLE (Ticket nennt 9; Stand nach #4041: 8).

## Soll

1. **Katalog** `src/app/metric_catalog.py` (Daten, Wortskala-Muster aus #3260 S3a):
   `NACHT_EMOJI_STUFEN`, `DNI_EMOJI_STUFEN`, `SYMBOL_WOLKEN_STUFEN` sowie die
   Niederschlags- und Frostgrenze des Altwegs (`SYMBOL_NIEDERSCHLAG_UEBER_MM`,
   `SYMBOL_SCHNEE_UNTER_C`), mit genau den heutigen Zahlen und Zeichen.
2. **Verarbeitung** `src/output/metric_format.py`: Funktionen
   `nacht_emoji(cloud_pct)`, `dni_emoji(dni_wm2)`, `wetter_symbol(cloud_total_pct, precip_mm, temp_c)`,
   die die Katalogskalen anwenden, mit denselben Grenzfällen (strikt/inklusiv
   wie heute, `None`, `NaN`).
3. **Dienst** `weather_metrics.py`: `_night_emoji`, `_dni_emoji`,
   `get_weather_symbol` rufen diese Funktionen; keine festen Zahlen, keine
   `_DNI_*`-Konstanten, keine Umgehung durch benannte Konstanten im Dienst.
4. **Register/Ratsche:** neue Katalog-Listen in
   `tests/helpers/metrik_listen_scan.py` eintragen (Wächter
   `test_metrik_listen_register_ratchet.py`); `SCHWELLE` von `weather_metrics.py`
   in `tests/unit/ein_katalog_ausnahmen.json` per `--schreibe-ausnahmen` auf 0
   senken, `hoechststand` und `HOECHSTSTAND` um die tatsächliche Senkung
   mitziehen (Vermerk `#4042`). `VERARBEITUNG_AUSSEN` darf sich nur verringern;
   Abstimmung mit #4018: dessen Funde nicht zusätzlich umbauen.

Vor dem Bau `origin/main` holen (Schwester-Scheiben berühren Katalog und
`metric_format` parallel; Konflikte per Rebase lösen).

## Scope

- `src/app/metric_catalog.py`
- `src/output/metric_format.py`
- `src/services/weather_metrics.py`
- `tests/helpers/metrik_listen_scan.py`
- `tests/tdd/test_4042_symbolgrenzen.py` (neu)
- `tests/unit/ein_katalog_ausnahmen.json`
- `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`

Nicht dabei: geänderte Grenzwerte oder Symbole, Änderungen an Mails/SMS,
`VERARBEITUNG_AUSSEN`-Abbau (#4018).

## Test Plan

- `tests/tdd/test_4042_symbolgrenzen.py`: echte Funktionen, keine Mocks. Zuerst
  Bestandsverhalten an jeder Grenze (knapp unter / genau auf / knapp über, `None`)
  festschreiben, vor dem Umbau grün; Katalog- und `metric_format`-Fälle rot.
- Ratsche und Metrik-Listen-Wächter, gezielter Lauf der Tests zu `weather_metrics`
  und `compare`-Symbol.

## Definition of Done

- AC-1 bis AC-4 belegt, Ratsche grün, CI grün, auf Staging und Produktion
  ausgeliefert, Selbsttest Exit 0, Stand in #4042 und #4017 vermerkt.

## Acceptance Criteria

- **AC-1:** Given Wolkenwerte knapp unter, genau auf und knapp über 40 und 80 sowie fehlend, When das Nacht-Emoji bestimmt wird, Then ist das Ergebnis für jeden Wert dasselbe wie vor dem Umbau.
- **AC-2:** Given Direktstrahlungswerte um 0, 120, 300 und 600 W/m² (knapp unter, genau auf, knapp über), When das Tag-Emoji bestimmt wird, Then ist das Ergebnis für jeden Wert dasselbe wie vor dem Umbau.
- **AC-3:** Given Niederschlag um 0,5 mm, Temperatur um 0 °C und Wolken um 20, 50 und 80 % sowie fehlende Wolken, When das Wettersymbol bestimmt wird, Then ist das Ergebnis für jede Kombination dasselbe wie vor dem Umbau.
- **AC-4:** Given eine im Katalog geänderte Grenze, When dasselbe Symbol bestimmt wird, Then folgt das Ergebnis dem Katalog statt einer Zahl im Dienst.
- **AC-5:** Given der Stand nach dem Umbau, When die Ratsche „ein Katalog, eine Verarbeitung" läuft, Then ist sie grün mit 0 SCHWELLE-Funden in `weather_metrics.py` und entsprechend gesenktem Höchststand.
