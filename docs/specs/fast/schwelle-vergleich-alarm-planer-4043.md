---
entity_id: schwelle_vergleich_alarm_planer_4043
type: fast
created: 2026-12-27
status: draft
supersedes: []
---

# Mini-Spec: Grenzen in Tagesvergleich, Trip-Alarm und Report-Planer in den Katalog (#4043)

**Issue #4043** (S6d3e), Teil von #4017 / #3825 (Ratsche „ein Katalog, eine
Verarbeitung" auf null, AC-P1 aus #3260, ADR-0127). Muster wie #4042. Keine
sichtbare Änderung: Texte, Hinweise und Alarme bleiben für jeden Eingabewert gleich.

## Ist

Die Erkennung meldet 7 Funde SCHWELLE:

- `src/services/day_comparison.py` `_summarize_legacy` (Vortags-Zeile, Altweg
  ohne Metrik-Auswahl): Temperatur-Mittel der Abweichungen zählt bei
  `abs(...) > 1.5` (Richtung `> 0` = wärmer), Regen-Summe bei `abs(...) > 1.0`
  (Richtung `> 0` = nasser). 4 Funde.
- `src/services/trip_alert.py` Radar-Alarm: Regen gilt im Briefing als
  angekündigt, wenn der Briefing-Niederschlag `>= 0.5` mm ist (fehlend = nicht
  angekündigt). 1 Fund.
- `src/services/trip_report_scheduler.py` `_trend_note`: Hinweis Regen bei
  `precip_mm > 5`, Hinweis Böen bei `wind_kmh > 40`. 2 Funde.

## Soll

1. **Katalog** `src/app/metric_catalog.py` (Daten, mit genau den heutigen Zahlen):
   - `VORTAG_ALTWEG_SPUERBAR_UEBER = {"temperature": 1.5, "precipitation": 1.0}`
     (Betrag der Abweichung, ausschließlich).
   - `BRIEFING_REGEN_ANGEKUENDIGT_AB_MM = 0.5` (einschließlich).
   - `TREND_NOTIZ_UEBER = {"precipitation": 5, "wind": 40}` (ausschließlich).
2. **Verarbeitung** `src/output/metric_format.py`:
   - `vortag_richtung(metric_id, delta) -> Optional[bool]`: `None`, wenn nicht
     spürbar; sonst `True` (höher) / `False` (tiefer).
   - `briefing_regen_angekuendigt(precip_mm) -> bool` (`None` → `False`).
   - `trend_notiz_spuerbar(metric_id, wert) -> bool`.
3. **Dienste** rufen diese Funktionen; keine festen Zahlen, keine Umgehung
   durch benannte Konstanten im Dienst.
4. **Register/Ratsche:** die beiden neuen Katalog-Tabellen mit Metrik-Kennungen
   in `tests/helpers/metrik_listen_scan.py` (`REGISTERED_LISTS`) eintragen;
   `SCHWELLE` der drei Dateien in `tests/unit/ein_katalog_ausnahmen.json` per
   `--schreibe-ausnahmen` auf 0 senken, `hoechststand` und `HOECHSTSTAND` um die
   tatsächliche Senkung mitziehen (Vermerk `#4043`). Andere Arten dürfen sich
   nur verringern.

Vor dem Bau `origin/main` holen (Schwester-Scheiben berühren Katalog und
`metric_format` parallel).

## Scope

- `src/app/metric_catalog.py`
- `src/output/metric_format.py`
- `src/services/day_comparison.py`
- `src/services/trip_alert.py`
- `src/services/trip_report_scheduler.py`
- `tests/helpers/metrik_listen_scan.py`
- `tests/tdd/test_4043_vergleich_alarm_planer.py` (neu)
- `tests/unit/ein_katalog_ausnahmen.json`
- `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`

Nicht dabei: geänderte Grenzwerte oder Texte, der metrikgetriebene Weg der
Vortags-Zeile (`_summarize_metric_driven`), übrige Arten der Ratsche.

## Test Plan

- `tests/tdd/test_4043_vergleich_alarm_planer.py`: echte Funktionen, keine
  Mocks. Bestandsverhalten an jeder Grenze (knapp unter / genau auf / knapp
  über, positiv und negativ, `None`) über `_summarize_legacy` (echte
  `DayComparison`), `_trend_note` und `briefing_regen_angekuendigt` festschreiben;
  Katalog-Wirksamkeit durch geänderte Katalogwerte (monkeypatch auf Daten,
  nicht auf Verhalten).
- Ratsche, Metrik-Listen-Wächter, gezielter Lauf der bestehenden Tests zu
  `day_comparison`, `trip_alert` (Briefing-Unterdrückung) und `_trend_note`.

## Definition of Done

- AC-1 bis AC-5 belegt, Ratsche grün, CI grün, auf Staging und Produktion
  ausgeliefert, Selbsttest Exit 0, Stand in #4043 und #4017 vermerkt.

## Acceptance Criteria

- **AC-1:** Given Vortags-Abweichungen der Temperatur um ±1,5 Grad und des Regens um ±1,0 mm (knapp unter, genau auf, knapp über), When die Vortags-Zeile ohne Metrik-Auswahl gebildet wird, Then ist der Text für jeden Wert derselbe wie vor dem Umbau.
- **AC-2:** Given ein Briefing-Niederschlag knapp unter, genau auf und knapp über 0,5 mm sowie fehlend, When der Radar-Alarm prüft, ob der Regen im Briefing angekündigt war, Then ist das Ergebnis dasselbe wie vor dem Umbau.
- **AC-3:** Given Regen um 5 mm und Wind um 40 km/h (knapp unter, genau auf, knapp über), When der Report-Planer den Trend-Hinweis bildet, Then ist der Hinweis für jeden Wert derselbe wie vor dem Umbau.
- **AC-4:** Given eine im Katalog geänderte Grenze, When dieselbe Vortags-Zeile, Alarm-Prüfung oder derselbe Trend-Hinweis gebildet wird, Then folgt das Ergebnis dem Katalog statt einer Zahl im Dienst.
- **AC-5:** Given der Stand nach dem Umbau, When die Ratsche „ein Katalog, eine Verarbeitung" läuft, Then ist sie grün mit 0 SCHWELLE-Funden in den drei Dateien und entsprechend gesenktem Höchststand.
