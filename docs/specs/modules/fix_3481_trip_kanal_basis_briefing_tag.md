---
entity_id: fix_3481_trip_kanal_basis_briefing_tag
type: bugfix
created: 2026-11-29
updated: 2026-11-29
status: draft
workflow: fix-3481-kanal-anker
issue: 3481
version: "1.0"
tags: [alerts, trips, channels, anchor, issue-3481, issue-1987, notification]
---

# Trip-Alarm: Vergleichsbasis je Kanal auch an Tagen mit Briefing (Issue #3481)

## Approval

- [ ] Approved

## Purpose

Der Abweichungsalarm eines Trips vergleicht die aktuelle Vorhersage gegen einen
Referenzstand. Nach PO-Entscheid vom 2026-08-19 (#1987) ist das die Meldung, die der
Empfänger auf diesem Kanal zuletzt tatsächlich zugestellt bekam, Briefing oder Alarm.
An Tagen mit Briefing gibt der Code den Briefing-Anker aber sofort zurück und liest den
kanalscharfen Alarm-Merker nie; ein zwischenzeitlich zugestellter Alarm wird ignoriert,
und derselbe Unterschied würde erneut gemeldet. Dieser Fix wählt je Kanal den
neuesten gültigen Stand aus Briefing und Kanal-Merker. Betroffen sind alle vier Kanäle
(E-Mail, Telegram, SMS, Premium-SMS), gleicher Inhalt, kanalgerechte Form.

Herleitung, Varianten, Risiken: `docs/context/fix-3481-kanal-anker.md`.

## Source

- **File:** `src/services/trip_alert.py`
- **Identifier:** `TripAlertService._get_cached_weather` (Zweig mit
  `load_dated(trip, heute)` und sofortigem `return dated`, ca. Zeile 1426);
  Hilfen `_kanal_anker_kandidat`, `_rollierender_anker_kandidat`

> **Schicht-Hinweis:** ausschließlich Python-Core (`src/services/`). Kein Frontend,
> keine Go-API-Änderung.
>
> **Trip/Ortsvergleich-Teilung:** Pendant ist Ortsvergleich S2
> (`fix_1987_s2_compare_kanal_anker.md`, `compare_alert.resolve_compare_anchor`,
> `alarm_anchor_basis.py`). Gleiche Regel (Variante B'), aber bewusst nicht dieselbe
> Funktion: `alarm_anchor_basis.kanal_basis` kennt nur ein `max_age`; für den Trip würde
> das Briefing nach 4 h verworfen (Regression). Begründung dokumentiert, spätere
> Konsolidierung (`merker_max_age`) möglich.
>
> **Mandantentrennung:** Pfade laufen über die `user_id` des Dienstes, nie `"default"`.

## Scope

Geändert wird allein die Auswahl der Vergleichsbasis des Trip-Alarms an Tagen mit datiertem
Briefing-Anker (`_get_cached_weather`, Zweig `tagesgleicher_anker_noetig=True`). Schreibpfade,
Ortsvergleich, amtliche Warnungen, Radar-Unterdrückung und die Kette ohne Briefing-Anker bleiben
unverändert.

## Estimated Scope

- **LoC:** ca. 40 Produktivcode, ca. 150 Test
- **Files:** 1 Produktivdatei, 1 neue Testdatei, diese Spec
- **Effort:** low bis medium (kritischer Alarmpfad, deshalb sorgfältige Tests)

### Affected Files

| Datei | Änderungstyp | Beschreibung |
|---|---|---|
| `src/services/trip_alert.py` | MODIFY | `_get_cached_weather`: bei `tagesgleicher_anker_noetig=True` und vorhandenem datierten Anker Auswahl je Kanal; kleine Hilfsmethode |
| `tests/tdd/test_trip_alert_kanal_basis_briefing_tag.py` | CREATE | RED-Tests, echte Dateien im tmp-Datenbaum |
| `tests/tdd/test_alert_channel_anchor_*.py`, `test_alert_rolling_anchor.py`, `test_issue_937_staging_rolling_trip.py` | prüfen | bleiben unverändert grün |

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `WeatherSnapshotService.load_dated` / `load_alarm_anchor` / `alarm_anchor_target_date` | service | Briefing-Anker und Kanal-Merker (nur lesend) |
| `TripAlertService._kanal_anker_kandidat` | method | Gültigkeit des Merkers: Datei, `target_date == heute`, Alter höchstens 4 h (`_ALARM_ANCHOR_CEILING`) |
| `_effective_alert_channels(trip)` | function | rohe Kanalliste ohne Schwellenfilter |
| `DeviationAlertEngine.evaluate` (ADR-0021) | function | bleibt EIN gemeinsamer Lauf; Signatur unverändert |
| Footer `reference_at` (#1916), Alarm-Vorschau `alert_preview_hours.py` | consumer | lesen dieselbe `cached`-Basis |
| Radar-Unterdrückung (`trip_alert.py` ca. Zeile 2617, eigenes `load_dated`) | consumer | bleibt unberührt |
| ADR-0056 (+ Amendment), `fix_1987_kanal_anker.md` (S1) | doc | Rahmen |

## Implementation Details

Nur im Zweig `tagesgleicher_anker_noetig=True` und `dated is not None`:

- Je Kanal der rohen Kanalliste: Kandidat per `_kanal_anker_kandidat`. Kanal-Basis ist
  der Merker, wenn sein Zeitstempel strikt jünger ist als der des Briefing-Ankers,
  sonst das Briefing (Gleichstand gewinnt das Briefing).
- Gemeinsamer Lauf gegen den **ältesten** Kanal-Stand (Minimum über die Zeitstempel).
  Ohne Kanäle: Briefing.
- Der Merker eines anderen Kanals fließt nie ein (Kontaminationsverbot).
- Rein lesend: keine Schreib- oder Protokoll-Effekte.
- `tagesgleicher_anker_noetig=False` (amtliche Warnungen): unverändert `return dated`.
- Kein datierter Anker: bisherige Kette (rollierender Anker, undatierter Rückfall)
  wortgleich.

## Expected Behavior

- **Input:** Alarmlauf eines Trips an einem Tag mit datiertem Briefing-Anker und
  gegebenenfalls kanalscharfen Alarm-Merkern.
- **Output:** `cached` ist der älteste der je Kanal neuesten gültigen Stände; der Footer
  zeigt dessen Zeit.
- **Side effects:** keine.

## Acceptance Criteria

- **AC-1:** Given ein datierter Briefing-Anker von heute 07:00 und ein jüngerer, gültiger
  Merker (target_date heute, höchstens 4 h alt) des einzigen Alarm-Kanals / When der
  Trip-Alarm seine Vergleichsbasis bestimmt / Then ist die Basis der Merker und die
  Referenzzeit im Alarm-Footer zeigt die Merker-Zeit statt 07:00.
  - Test: Kern. Echte Dateien, Merker relativ zur Wanduhr; Basis und Footer-Referenzzeit
    prüfen. Vor dem Fix rot (Bug-Reproduktion).

- **AC-2:** Given zwei Alarm-Kanäle, einer mit jüngerem Merker, einer ohne Merker / When
  die Basis bestimmt wird / Then wird gegen das Briefing (ältester Kanal-Stand)
  verglichen, damit der Kanal ohne Merker keine Änderung verpasst.
  - Test: Kern. Mutation „jüngste statt älteste Basis“ muss den Test rot machen.

- **AC-3:** Given zwei Kanäle mit Merkern unterschiedlichen Alters, beide jünger als das
  Briefing / When die Basis bestimmt wird / Then gilt der ältere der beiden Merker.
  - Test: Kern. Zwei Merker mit verschiedenen Zeiten; übergebene Basis prüfen.

- **AC-4:** Given ein Merker, der älter als das Briefing ist (Nacht-Alarm vor dem
  Morgen-Briefing), oder ein Merker mit gleichem Zeitstempel / When die Basis bestimmt
  wird / Then gilt das Briefing.
  - Test: Kern. Beide Fälle, Basis ist das Briefing.

- **AC-5:** Given ein Merker, der älter als 4 Stunden ist oder dessen target_date nicht
  heute ist / When die Basis bestimmt wird / Then wird er ignoriert und das Briefing
  gilt (Gültigkeitsregel aus S1 unverändert).
  - Test: Kern. Merker 5 h alt und Merker mit gestrigem Datum, je mit Briefing von heute.

- **AC-6:** Given ein Kanal ohne eigenen Merker, während ein anderer Kanal einen
  frischeren Merker hat / When die Basis des Kanals ohne Merker einfließt / Then gilt
  für ihn allein das Briefing; der fremde Merker fließt nie in seine Basis ein.
  - Test: Kern. Merker nur für E-Mail, zweiter Kanal SMS; Basis des SMS-Anteils ist das
    Briefing. Mutation „Rückfall auf anderen Kanal“ muss rot werden.

- **AC-7:** Given ein Alarm, der nur amtliche Warnungen prüft
  (`tagesgleicher_anker_noetig=False`) und ein jüngerer Merker / When die Basis bestimmt
  wird / Then bleibt der datierte Briefing-Anker die Basis wie bisher.
  - Test: Kern. Merker vorhanden, Ergebnis identisch zum Briefing-Anker.

- **AC-8:** Given kein datierter Briefing-Anker für heute / When die Basis bestimmt wird
  / Then gilt unverändert die bisherige Kette (ältester gültiger Kanal-Merker, sonst
  undatierter Rückfall).
  - Test: Kern. Bestehende S1-Fälle ohne datierten Anker ergeben dasselbe Ergebnis.

- **AC-9:** Given die Alarm-Vorschau (nur lesend) und ein Alarmlauf mit gleichem
  Dateizustand / When beide die Basis bestimmen / Then liefern beide dieselbe Basis, der
  Datenbaum bleibt nach der Auflösung unverändert, und die Radar-Unterdrückung liest
  weiter allein das Briefing.
  - Test: Kern. Verzeichnisinhalt und Dateizeiten vor/nach gleich; Vorschau-Basis gleich
    Alarm-Basis.

- **AC-10:** Given die bestehenden S1-Tests zum Kanal-Anker / When sie nach dem Fix
  laufen / Then bleiben sie unverändert grün.
  - Test: Kern. `test_alert_channel_anchor_*.py`, `test_alert_rolling_anchor.py`,
    `test_issue_937_staging_rolling_trip.py` laufen ohne Anpassung.

## Test Plan

### Automated Tests (TDD RED)

Kern-Schicht, deterministisch, echte Dateien über `WeatherSnapshotService` im
tmp-Datenbaum, kein `Mock()`/`patch()`-Theater. Merker-Zeit relativ zur Wanduhr, weil
`_kanal_anker_kandidat` `datetime.now` nutzt. Datei:
`tests/tdd/test_trip_alert_kanal_basis_briefing_tag.py`.

- [ ] AC-1: GIVEN Briefing 07:00 und jüngerer Merker WHEN Basis THEN Merker, Footer-Zeit = Merker
- [ ] AC-2/AC-3: GIVEN zwei Kanäle WHEN Basis THEN ältester Kanal-Stand
- [ ] AC-4/AC-5: GIVEN alter, gleicher, über 4 h alter oder gestriger Merker WHEN Basis THEN Briefing
- [ ] AC-6: GIVEN Merker nur auf einem Kanal WHEN Basis des anderen THEN Briefing
- [ ] AC-7/AC-8: GIVEN amtliche Warnungen bzw. kein datierter Anker WHEN Basis THEN bisheriges Verhalten
- [ ] AC-9: GIVEN Vorschau WHEN Basis THEN identisch und ohne Schreibeffekt
- [ ] Zwei verschiedene Nutzer: Merker des einen beeinflusst die Basis des anderen nicht

Mutations-Gegenprobe (Pflicht): „jüngste statt älteste“, Rückfall auf anderen Kanal,
`>=` statt `>` beim Gleichstand, Merker ohne Gültigkeitsprüfung.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue; Anwendung von ADR-0056 (Amendment S2) und PO-Entscheid #1987.
- **Rationale:** Der Fix stellt die bereits entschiedene Regel an Tagen mit Briefing her;
  ADR-0021 (ein gemeinsamer Lauf) bleibt unangetastet.

## Non-goals

- Keine Änderung am Schreiben der Merker (Zustellung je Kanal, #1669-Pfad).
- Keine Änderung der 4-h-Grenze, des Melde-Gedächtnisses oder der Radar-Unterdrückung.
- Keine Konsolidierung mit `alarm_anchor_basis.kanal_basis`.
- Kein Frontend-, Go- oder Migrationsanteil.

## Known Limitations

- Das Briefing zählt als Basis aller Kanäle, auch wenn es auf einem Kanal nicht
  zugestellt wurde (gleiche Vereinfachung wie S2).
- Verfällt ein Merker nach 4 h, fällt der Kanal auf das ältere Briefing zurück
  (S1-Verhalten, kein neuer Entscheid).
- Die Basis berücksichtigt die rohe Kanalliste vor dem Schwellenfilter; ein gefilterter
  Kanal kann die Basis nur nach hinten ziehen, Wiederholungen verhindert das
  Melde-Gedächtnis.

## Definition of Done

- Alle 10 ACs durch Kern-Tests (echte Dateien, ohne Mock-Theater) abgedeckt und grün; vorher RED-Nachweis (AC-1 rot ohne Fix).
- Mutations-Gegenprobe des Adversary: jede Verfälschung gefangen; Verdict VERIFIED.
- Zwei-Nutzer-Test (Isolation `user_id`) grün; bestehende S1-Anker-Tests unverändert grün.
- CI 6/6 grün, Staging-Verifikation (`/e2e-verify`) bestanden, Prod-Deploy mit Selftest-Exit 0.
- Issue #3481 erst danach geschlossen.

## Changelog

- 2026-11-29: Initiale Spec für Issue #3481 (Variante B2), Nebenbefund aus #1987.
