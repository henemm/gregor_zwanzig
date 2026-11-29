# Context: fix-3481-kanal-anker (Issue #3481)

## Request Summary

Trip-Alarm: An Tagen mit Briefing gibt `TripAlertService._get_cached_weather`
den datierten Briefing-Anker des Tages (`load_dated(trip, heute)`) sofort zurück;
der kanalscharfe rollierende Alarm-Merker (#1916/#1987 S1) wird dann nie gelesen.
PO-Entscheid 2026-08-19 (#1987): Vergleichsbasis je Kanal = letzte auf dem Kanal
zugestellte Meldung, Briefing ODER Alarm. Fix: je Kanal neuester gültiger Stand aus
{Briefing-Anker, Kanal-Merker}, gemeinsamer Lauf gegen den ältesten — wie #1987 S2
(Ortsvergleich, `src/services/alarm_anchor_basis.py`).

## Related Files

| Datei | Rolle |
|---|---|
| `src/services/trip_alert.py:1355` `_get_cached_weather` | Quellenkette; Zeile ~1426 `load_dated` → sofortiges `return dated` (Ursache) |
| `src/services/trip_alert.py` `_rollierender_anker_kandidat` | ältester gültiger Kanal-Merker; jeder Kanal ohne gültigen Merker → `None` (Tier-1); Docstring setzt voraus, dass er an Briefing-Tagen nie erreicht wird |
| `src/services/trip_alert.py` `_kanal_anker_kandidat` | Gültigkeit je Kanal: Datei vorhanden, `target_date == heute`, Alter ≤ `_ALARM_ANCHOR_CEILING` (4 h, Z. 111) |
| `src/services/trip_alert.py:1669` | Merker-Schreiben nach Zustellung je zugestelltem Kanal |
| `src/services/weather_snapshot.py` | `save_dated`/`load_dated` (Briefing-Anker, `snapshot_at` → `fetched_at`), `save_alarm_anchor`/`load_alarm_anchor`/`alarm_anchor_target_date` |
| `src/services/alarm_anchor_basis.py` | S2-Hilfsfunktionen `kanal_basis` (neuester gültiger Stand), `aelteste_basis` — arbeiten auf Punkten mit `fetched_at`/`target_date`, Trip hat Segmentlisten |
| `src/services/compare_alert.py:68` `resolve_compare_anchor` | Referenzumsetzung S2 |
| `src/services/trip_report_scheduler.py:1962` | Briefing schreibt `save()` + `save_dated(target_date)` via `write_anchor_and_reset_memory` (setzt Melde-Gedächtnis zurück) |

## Existing Patterns

- Variante B' aus `docs/specs/modules/fix_1987_s2_compare_kanal_anker.md` (Design-Abschnitt):
  basis_c = max(fetched_at) über gültige {Briefing, Merker_c}; gemeinsamer Lauf = min über Kanäle;
  Kontaminationsverbot (nie Merker eines anderen Kanals); rohe Kanalliste ohne Schwellenfilter.
- S1-Spec: `docs/specs/modules/fix_1987_kanal_anker.md`; ADR-0056 (+ Amendment).

## Dependencies / Dependents

- `cached` speist `DeviationAlertEngine.evaluate()` (ein Lauf, ADR-0021), Alarm-Footer
  `reference_at` (#1916, `format_reference_at`), Alarm-Vorschau (`nur_lesen=True`, gleiche Kette).
- Pfad `tagesgleicher_anker_noetig=False` (amtliche Warnungen, nur Geometrie) — unverändert lassen.
- Radar-Unterdrückung liest `load_dated` separat (#818/#1667) — darf sich nicht ändern (S1 AC-11).

## Existing Tests

`tests/` (Pfad per `find`): `test_alert_channel_anchor_ceiling_fallback.py`,
`test_alert_channel_anchor_shared_comparison.py`, `test_alert_channel_anchor_delivery.py`,
`test_alert_channel_anchor_retention.py`, `test_alert_rolling_anchor.py`,
`test_issue_937_staging_rolling_trip.py`. S1-Tests legen Tier-1 bewusst **undatiert** ab —
neuer RED-Test braucht **datierten** Briefing-Anker + jüngeren Kanal-Merker.

## Risks / offene Punkte für die Analyse

1. 4-h-Ceiling des Merkers: verfällt der Merker, fällt der Kanal auf den (älteren) Briefing-Anker
   zurück — S1-Verhalten, beibehalten (kein neuer PO-Entscheid).
2. Merker vor dem Morgen-Briefing (Nacht-Alarm, target heute) ist älter als das Briefing → max wählt Briefing (gewollt).
3. Briefing-Kanäle ≠ Alarm-Kanäle: Briefing zählt als Basis jedes Kanals, auch wenn es dort nicht
   zugestellt wurde — gleiche bewusste Vereinfachung wie S2.
4. Footer-Referenzzeit zeigt künftig die Merker-Zeit (gewollte Folge des PO-Entscheids).
5. Merker mit `target_date` ≠ heute bleibt verworfen; Abend-Briefing für morgen berührt `load_dated(heute)` nicht.
6. Ohne datierten Briefing-Anker bleibt die bisherige Kette (rollierend → undatierter Rückfall) unverändert.

## Analysis

**Type:** Bugfix (Ursache belegt: `src/services/trip_alert.py:1426-1428` `return dated`).

### Affected Files

| Datei | Change | Inhalt |
|---|---|---|
| `src/services/trip_alert.py` | MODIFY | `_get_cached_weather`: unter `tagesgleicher_anker_noetig=True` und vorhandenem `dated` neue Auswahl je Kanal; kleine Hilfsmethode (~35-45 LoC) |
| `tests/tdd/test_trip_alert_kanal_basis_briefing_tag.py` | CREATE | RED-Tests (datierter Briefing-Anker + Merker) |
| `docs/specs/modules/fix_3481_trip_kanal_basis_briefing_tag.md` | CREATE | Spec |
| ggf. Bestandstests `tests/tdd/test_alert_anchor_*`, `test_alert_channel_anchor_*`, `test_alert_rolling_anchor.py`, `test_issue_937_staging_rolling_trip.py` | prüfen | Pfade liegen unter `tests/tdd/` |

### Scope / Risk
1 Quelldatei, ~40 LoC; Risiko mittel (kritischer Alarmpfad, Δ-Basis + Footer-Referenzzeit).

### Technical Approach (Variante B2, Plan-Agent-Empfehlung)
- Nur Zweig `tagesgleicher_anker_noetig=True` UND `dated is not None`:
  je Kanal der rohen `_effective_alert_channels(trip)`: `kandidat = _kanal_anker_kandidat(...)`
  (Datei, `target_date==heute`, Alter ≤ 4 h); Kanal-Basis = Merker, wenn `merker_ts > dated_ts`, sonst Briefing
  (Gleichstand → Briefing). Gemeinsamer Lauf = ältester Kanal-Stand (`min` über ts). Ohne Kanäle → Briefing.
- `tagesgleicher_anker_noetig=False` (amtliche Warnungen): unverändert `return dated`.
- Kein datierter Anker: bisherige Kette (`_rollierender_anker_kandidat`, undatierter Rückfall) wortgleich.
- `alarm_anchor_basis.kanal_basis` NICHT wiederverwendet: ein `max_age` für beide Quellen würde das
  Trip-Briefing nach 4 h verwerfen (Regression). Konsolidierung später möglich (B1, `merker_max_age`).
- Rein lesend: keine Schreib-/Protokoll-Effekte (Alarm-Vorschau `nur_lesen` nutzt dieselbe Kette).
- Radar-Unterdrückung (`trip_alert.py:2617`, eigenes `load_dated`) unberührt.

### Varianten
| Variante | LoC | Risiko |
|---|---|---|
| A `kanal_basis` mit 4 h | 25-35 | hoch (Briefing nach 4 h verworfen) |
| A' `kanal_basis` mit großem max_age + Vorprüfung | 30-40 | niedrig, doppelte Logik |
| B1 `kanal_basis(merker_max_age=…)` | 40-50 | niedrig |
| **B2 schlank in trip_alert** | 35-45 | niedrig, kleinste Fläche — gewählt |

### Dependencies
`cached` → `DeviationAlertEngine.evaluate` (ein Lauf), Footer `reference_at` (zeigt künftig Merker-Zeit, gewollt),
Alarm-Vorschau `alert_preview_hours.py:69`.

### Open Questions
Keine Produktfrage: Regel ist PO-Entscheid #1987 (2026-08-19); 4-h-Merker-Grenze bleibt S1-Verhalten.
Testhinweis: `_kanal_anker_kandidat` nutzt Wanduhr `datetime.now` → Merker-Zeit im Test relativ zur Wanduhr setzen.
