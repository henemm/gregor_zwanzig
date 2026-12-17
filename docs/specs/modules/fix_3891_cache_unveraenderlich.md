---
entity_id: fix_3891_cache_unveraenderlich
type: bugfix
created: 2026-12-16
updated: 2026-12-16
status: implemented
workflow: fix-3891-cache-unveraenderlich
supersedes: []
version: "1.0"
tags: [wetter-cache, gewitter, ensemble, "#3891"]
---

# Wetter-Cache unveränderlich: Gewittervermerk bleibt bei Mehrfachversand gleich

## Approval

- [ ] Approved

## Purpose

`TripReportSchedulerService._apply_ensemble_spreads` verändert Datenpunkte (Gewitterstufe, Signal-Träger, Gewitterwahrscheinlichkeit, Streuung, Verlässlichkeit) direkt am Objekt. Diese Punkte gehören der Zeitreihe im gemeinsamen Wetter-Cache, daher wird derselbe Ort bei jedem Versand weiter abgeschwächt (Ausgangsstufe mittel: Versand 1 niedrig, ab Versand 2 keine). Jeder Abruf bekommt künftig seine eigene Kopie, der Cache behält die Rohwerte des Wetterdienstes (Issue #3891).

## Source

- **File:** `src/services/segment_weather.py`
- **Identifier:** `SegmentWeatherService._aggregate_for_segment` (Zeile ca. 321)

Python-Core (`src/services/`). Ursache der Veränderung: `src/services/trip_report_scheduler.py::_apply_ensemble_spreads` (Zeile ca. 2959), bleibt unverändert.

Querschnitt:
- **Kanäle:** E-Mail, Telegram, SMS und Premium-SMS rendern dieselben Daten und profitieren gleichermaßen; kein Kanalcode wird geändert.
- **Trip/Ortsvergleich-Teilung:** kein neuer Baustein, kein Pendant nötig.
- **Mandanten:** Der Cache ist nutzerübergreifend; AC-5 wird mit zwei Nutzern bzw. Aufrufern getestet.

## Estimated Scope

- **LoC:** ca. +8 App-Code, Tests zusätzlich
- **Files:** 2 (1 App, 1 Test)
- **Effort:** low

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `WeatherCacheService` | module | Liefert dieselbe Referenz je Schlüssel; bleibt unverändert |
| `SingleFlight` | module | Mitwartende erhalten dasselbe Ergebnisobjekt; Kopie je Abruf deckt sie ab |
| `_apply_ensemble_spreads` | function | Einziger Verursacher der Veränderung; bleibt unverändert |
| `fix_1329_forecast_cache_budget.md` | spec | Vorgabe: Cache hält Rohwerte |
| `feat_1983_gewitter_modelllauf_mehrheit.md` | spec | Regeln für Abschwächung und Anhebung |
| ADR-0018 | adr | Rohwerte im Cache, Anpassung erst nach dem Cache |
| ADR-0140 | adr | Fehlende Gewittersignale als fehlend erkennbar (`meta.thunder_unavailable`) |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/services/segment_weather.py` | MODIFY | Tiefe Kopie der Zeitreihe am Anfang von `_aggregate_for_segment` |
| `tests/tdd/test_3891_cache_unveraenderlich.py` | CREATE | Tests aus Nutzersicht (Mehrfachversand, Mitwartender, Doppel-Segment, Orte-Abruf, Meta, Abrufzahl) |

## Implementation Details

Am Anfang von `_aggregate_for_segment` wird die übergebene Zeitreihe samt Datenpunkten, Signallisten (`thunder_level_signals`) und `meta` tief kopiert (`copy.deepcopy`). Alle drei Wege laufen durch diese Funktion: frischer Abruf, Cache-Treffer und Mitwartende des Single-Flight. Gemessene Kosten: rund 1,9 ms je 72 Stundenpunkte.

Verworfene Alternativen:
- **B, Kopie in `WeatherCacheService.get/put`:** deckt Mitwartende nicht ab und bricht die Identitätstests in `tests/unit/test_weather_cache.py`.
- **C, Rohstufe am Punkt merken:** neues Feld, deckt nur die Gewitterstufe; Wahrscheinlichkeit, Streuung und Verlässlichkeit sickern weiter durch.

Unverändert bleiben Cache-Schlüssel, Frist, Abrufzahl und `_apply_ensemble_spreads`.

## Expected Behavior

- **Input:** Mehrere Versände oder Abrufe desselben Orts innerhalb der Cache-Frist.
- **Output:** Jeder Abruf startet von denselben Rohwerten; die Anpassung durch `_apply_ensemble_spreads` wirkt genau einmal je Abruf.
- **Side effects:** keine; zusätzliche Kopie je Abruf (ca. 2 ms).

## Test Plan

### Automated Tests (TDD RED)

- [ ] Drei Versände mit Ausgangsstufe mittel und Modellanteil unter der Dämpfungsschwelle: Stufe in allen drei gleich (rot vor dem Fix: niedrig, keine, keine).
- [ ] Drei Versände mit Anhebung: Stufe, Träger, Wahrscheinlichkeit, Streuung, Verlässlichkeit in allen gleich.
- [ ] Zwei Segmente mit derselben Cache-Reihe in einem Versand: genau einmal abgeschwächt.
- [ ] Zwei gleichzeitige Abrufe (Mitwartender): Anpassung des einen verändert den anderen nicht.
- [ ] Orte-Abruf nach Trip-Versand (zwei Nutzer): Rohwerte sichtbar.
- [ ] Cache-Treffer: `meta.thunder_unavailable` bleibt erhalten.
- [ ] Mehrere Versände in der Frist: genau ein Provider-Abruf.

## Acceptance Criteria

- **AC-1:** Given ein Trip mit Gewitterstufe mittel und Modellanteil unter der Dämpfungsschwelle / When derselbe Trip dreimal innerhalb der Cache-Frist verschickt wird / Then nennen alle drei Nachrichten dieselbe, einmal abgeschwächte Gewitterstufe.
  - Test: Dreimal Versand über den Scheduler mit gemeinsamem Cache, Gewitterstufe je Versand aus dem gerenderten Bericht vergleichen.

- **AC-2:** Given ein Trip, bei dem der Modellanteil die Anhebungsschwelle erreicht / When er mehrfach innerhalb der Cache-Frist verschickt wird / Then sind Gewitterstufe, Signal-Träger, Gewitterwahrscheinlichkeit, Streuung und Verlässlichkeit in allen Versänden gleich.
  - Test: Zwei Versände nacheinander, alle sechs Werte der Berichte vergleichen.

- **AC-3:** Given zwei Segmente eines Trips, die dieselbe Reihe aus dem Cache bekommen / When der Versand läuft / Then wird jedes Segment genau einmal abgeschwächt, nicht doppelt.
  - Test: Trip mit zwei Segmenten desselben Orts, Stufe beider Segmente gleich der einmal abgeschwächten Stufe.

- **AC-4:** Given zwei gleichzeitige Abrufe desselben Orts, von denen einer im Single-Flight mitwartet / When der eine seine Anpassung vornimmt / Then bleiben die Werte des anderen unverändert.
  - Test: Zwei parallele Abrufe, einer verändert seine Punkte, der andere behält die Rohwerte.

- **AC-5:** Given ein Trip-Versand hat den Punkt in den Cache geladen (auch für einen anderen Nutzer) / When danach ein Orte-Bericht oder Alarm denselben Punkt aus dem Cache liest / Then sieht er die unveränderten Rohwerte des Wetterdienstes.
  - Test: Zwei Nutzer, Trip-Versand von Nutzer A, danach Orte-Abruf von Nutzer B, Rohwerte prüfen.

- **AC-6:** Given Gewittersignale fehlen beim Wetterdienst / When der Abruf aus dem Cache bedient wird / Then bleibt die Kennzeichnung `meta.thunder_unavailable` erhalten.
  - Test: Erster Abruf füllt den Cache, zweiter Abruf (Cache-Treffer) trägt weiterhin die Kennzeichnung.

- **AC-7:** Given mehrere Versände desselben Orts innerhalb der Cache-Frist / When sie ausgeführt werden / Then löst nur der erste einen Wetterabruf aus, Cache-Treffer und `fetched_at` verhalten sich wie bisher.
  - Test: Zähler am Provider nach drei Versänden gleich 1, `fetched_at` des Cache-Treffers gleich dem des ersten Abrufs.

## Definition of Done

- [ ] Alle Tests zu AC-1 bis AC-7 waren vor dem Fix rot, soweit sie den Fehler zeigen (AC-1 bis AC-5), und sind danach grün; AC-6 und AC-7 sichern bestehendes Verhalten.
- [ ] Bestehende Cache-, Segment- und Gewittertests bleiben grün, Mutations-Gegenprobe ohne unentdeckte Verfälschung.
- [ ] Auf Staging nennen zwei Nachrichten für denselben Ort innerhalb der Cache-Frist denselben Gewittervermerk.
- [ ] Ausgeliefert nach Produktion, Selbsttest Exit 0, Issue #3891 geschlossen.

## Known Limitations

- Unterschiedliche Vermerke bleiben möglich, wenn sich die Datenlage wirklich ändert (Cache-Frist abgelaufen, neuer Modelllauf).
- Parallel läuft #3874 (Zusatzabrufe im Provider); keine gemeinsamen Dateien erwartet, bei Berührung abstimmen.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Der Fix setzt ADR-0018 und die Cache-Spec #1329 („Cache hält Rohwerte“) erst korrekt um; keine Entscheidung wird geändert.

## Changelog

- 2026-12-16: Initial spec created
