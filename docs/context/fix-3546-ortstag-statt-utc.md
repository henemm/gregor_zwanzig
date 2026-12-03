# Context: fix-3546-ortstag-statt-utc

Issue #3546 (Teil von Epic #2733 Wetterdaten-Qualität), Nebenbefund aus #2015
(Muster-3-Wächter: `.date()` auf UTC-Zeitstempel). ADR-0044: Kalendertage folgen
der Ortszeit.

## Request Summary

Drei im Issue genannte Stellen vergleichen einen UTC-Kalendertag mit einem Ortstag.

| # | Stelle | Stand auf `origin/main` (2026-12-03) |
|---|--------|--------------------------------------|
| 1 | `src/services/trip_selection.py` `resolve_active_target` (Z. 244) und `resolve_trip_only_target` (Z. 286): `heute = now_utc.date()` → `_vergleich_ist_aktiv(p, heute)` | **offen** |
| 2 | `src/services/stage_weather.py::_derive_is_day` (Z. 75–90): `_to_utc_date(pt.ts) != stage_date` | **offen** |
| 3 | `src/services/weather_pattern.py::compute_for_trip` (`dp_ts.date() > target_date`) | **bereits behoben** durch #3396 (bc30c88a0): Zuordnung über `stage.date`, Docstring Z. 71 nennt #3546. Kein Handlungsbedarf, nur im Issue vermerken. |

Folge: Ortsvergleich mit `end_date` gilt bei Eingangsbefehlen (Telegram/SMS/Mail)
westlich von UTC am Abend des letzten Tages schon als abgelaufen bzw. östlich nach
Mitternacht noch als aktiv → falsches Ziel/Rückfrage. Tag/Nacht-Kennzeichen der
Etappe (`is_day` im Trip-Hub, `StageDetailRow.svelte`) verliert in NZ die
Morgenstunden (fallen auf den UTC-Vortag).

## Related Files

- `src/services/trip_selection.py` — `_vergleich_ist_aktiv(preset, heute)` (Z. 126), Docstring sagt ausdrücklich „Referenztag ist der UTC-Kalendertag“; Aufrufer Z. 244, 286; `resolve_command_target` Z. 300ff. leitet weiter.
- Aufrufer (müssen ggf. Orte mitgeben):
  - `src/services/inbound_telegram_reader.py` Z. 272 (Presets laden), 327 (`resolve_command_target`), 548–554
  - `src/services/inbound_sms_reader.py` Z. 469, 493
  - `src/services/trip_command_processor.py` Z. 1456/1489 (Namensgleichheit Trip/Vergleich, AC-7 #2615)
- `src/services/compare_slot_scheduler.py` — **Referenzmuster**: `preset_ortstag(preset, all_locations, now_utc)` (Z. 136), Zone = erster auflösbarer Ort (`first_resolvable_tz`, #1726); Cron prüft `end_date < today` gegen diesen Ortstag (Z. 202–204).
- `src/services/trip_command_processor.py::_compare_ortstag` (Z. 1594) — nutzt bereits `preset_ortstag` mit `load_all_locations(user_id=...)`.
- `src/services/stage_weather.py` — `_to_utc_date` (Z. 69), `_derive_is_day` (Z. 75), Aufruf Z. 131 `_derive_is_day(ok, stage.date)`; `_compute_one_stage(trip, stage, ...)` hat `trip` zur Hand.
- `src/services/trip_day.py` — `display_tz(trip, day_date)` (Ortszone des Wegpunkts der Etappe an diesem Tag), `trip_tz`, `trip_local_today`.
- `src/utils/timezone.py` — `local_dt`, `first_resolvable_tz`, `UTC`.
- `tests/test_output_timezone_guard.py` Z. 978–990 — drei Register-Einträge `OFFEN(#3546)` (`stage_weather.py::_to_utc_date::0`, `trip_selection.py::resolve_active_target::0`, `...::resolve_trip_only_target::0`); Schrumpf-Ratsche meldet sie nach dem Fix als veraltet → entfernen.

## Existing Patterns

- Ortstag eines Vergleichs = `preset_ortstag` (Cron, Befehl HEUTE/MORGEN #2282 S2). Damit treffen Befehl und planmäßiges Briefing denselben Tag (ADR-0044/0051).
- Ortstag eines Trips = `trip_local_today`; Anzeige-Zone eines Etappentags = `display_tz`.
- Zeitstempel → Ortszeit: `local_dt(ts, tz)` (naive = UTC per Hausnorm #1345).

## Dependencies / Dependents

- `_vergleich_ist_aktiv` ist modul-intern; Signaturänderung der `resolve_*`-Funktionen trifft 3 Reader + Tests (`tests/tdd/test_eingangsauswahl_trip_und_vergleich.py`, `test_befehle_pausierte_vergleiche.py`, `test_trip_eingang_regressionskontrolle.py`, `tests/unit/test_inbound_sms_reply_learning.py`).
- `is_day` wird vom Frontend (`StageDetailRow.svelte`) angezeigt; der frühere Go-Spiegel `computeIsDay` (internal/handler/stage_weather.go) existiert nicht mehr → nur Python ändern.

## Existing Specs

- `docs/specs/modules/feat_2282_ortsvergleich_eingangskanaele.md` (Zielauflösung, `_vergleich_ist_aktiv`)
- `docs/specs/modules/fix_2615_befehle_pausierte_vergleiche.md`
- `docs/specs/modules/fix_1697_ortstag_statt_servertag.md` (Ortstag-Baustein)
- `docs/specs/_archive/modules/issue_203_stage_weather_risk.md`

## Risks

- **Dritte Referenzzone:** `compare_alert_guard._end_date_passed` prüft `end_date` gegen den **Wiener** Kalendertag (freigegebene AC #2422 S5) — Alarmpfad. Nicht Teil dieses Issues; der Eingangspfad soll dem **Versand-Cron** (`preset_ortstag`) folgen, damit Befehl und Briefing übereinstimmen. Abweichung zum Alarmpfad bleibt bestehen (bewusst, eigenes ADR/Issue nötig, falls vereinheitlicht werden soll).
- Orte müssen in den Readern zusätzlich geladen werden (eine Datei je Nutzer, Kosten gering). Kein stiller UTC-Rückfall: fehlt jede Ortszone, loggt `first_resolvable_tz` eine Warnung.
- Mehrzonen-Vergleich: es zählt der erste auflösbare Ort (wie Cron) — Known Limitation, konsistent.
- `display_tz` braucht `trip`; `_derive_is_day` bekommt Zone als Parameter (rein, testbar).
- Tests: zwei Nutzer nicht nötig (keine Datenbewegung), aber Orte außerhalb Mitteleuropas (Auckland, Los Angeles) aus Nutzersicht.

## Analysis

**Type:** Bug (Ortstag-Verletzung ADR-0044). Stelle 3 (`weather_pattern.py`) bereits durch #3396 behoben → nur Issue-Vermerk. Kein Duplikat (Suche „UTC Ortstag“). Kein Go-Gegenstück mehr (`computeIsDay` existiert nicht; Docstring-Verweis in `stage_weather.py:76` veraltet → korrigieren).

### Affected Files (Change Type)

| Datei | Änderung |
|---|---|
| `src/services/trip_selection.py` | MODIFY — `resolve_active_target`, `resolve_trip_only_target`, `resolve_command_target` bekommen **Pflicht-Keyword** `all_locations: dict` (ohne Default); Filter je Preset `_vergleich_ist_aktiv(p, preset_ortstag(p, all_locations, now_utc))`; Docstring „UTC-Kalendertag“ korrigieren. Import von `preset_ortstag` ggf. lokal (Zirkularität prüfen). |
| `src/services/inbound_telegram_reader.py` | MODIFY — Orte laden (`{o.id: o for o in load_all_locations(user_id=user_id)}`) im Nachrichtenpfad (Z. ~272/327) und im Callback-Pfad (Z. ~548–554). |
| `src/services/inbound_sms_reader.py` | MODIFY — Orte laden in `_befehl_ergebnis` (Z. ~469/493). |
| `src/services/trip_command_processor.py` | MODIFY — Z. ~1489 (Namensgleichheit AC-7) Orte mitgeben; kleinen privaten Helfer für `load_all_locations` teilen mit `_compare_ortstag` (Z. ~1594). |
| `src/services/stage_weather.py` | MODIFY — `_derive_is_day(weather_list, stage_date, tz)` mit Pflicht-`tz`, Vergleich `local_dt(pt.ts, tz).date() != stage_date`; `_to_utc_date` LÖSCHEN; Aufruf Z. 131 mit `display_tz(trip, stage.date)`; Docstring-Verweis auf Go entfernen. |
| `tests/test_output_timezone_guard.py` | MODIFY — drei `OFFEN(#3546)`-Einträge (Z. 978–990) entfernen. |
| Bestandstests mit Direktaufrufen | MODIFY — `all_locations=` ergänzen: `tests/tdd/test_eingangsauswahl_trip_und_vergleich.py` (inkl. Z. 270–296, kodiert UTC-Vertrag über `tests.helpers.ortstag.utc_tag` → auf Ortstag umstellen), `test_befehle_pausierte_vergleiche.py`, `test_orte_befehlsantworten_ohne_alten_namen.py`, `test_ortsvergleich_befehle_versand.py`, `test_vergleich_befehlsablehnung.py`, `tests/tdd/_telegram_live_fixture.py`, `tests/helpers/inbound_sprache_fixture.py` (per grep bestätigen). |
| Neue Tests | CREATE — Auckland/Los Angeles am Tagesrand für Zielauflösung (Vergleich mit `end_date` = Ortstag) und `_derive_is_day` (NZ-Morgenpunkte auf UTC-Vortag zählen). |

### Scope / Risk

~30 LoC Produktivcode in 5 Dateien, ~30–60 LoC Tests. Risiko mittel: Signaturänderung auf Eingangsbefehls-Pfaden aller Kanäle (Telegram, SMS, Premium-SMS, Mail via Processor). Pflicht-Keyword macht vergessene Aufrufer laut (TypeError) statt still UTC.

### Technical Approach (Entscheidung)

Variante A (Tabelle Plan-Agent): A Orte durchreichen + `preset_ortstag` (~30 LoC, passt zum Versand-Cron) · B Ortstag ans Preset-Dict hängen (~25 LoC, implizit, stiller UTC-Rückfall bei vergessenem Reader) · C Wiener Zone (~8 LoC, verletzt ADR-0044, weicht vom Cron ab). **Gewählt: A**, weil Befehl und planmäßiges Briefing dann denselben Tag sehen (eine Rechnung, `preset_ortstag`) und Vergessen laut scheitert.

stage_weather: `display_tz(trip, stage.date)` (Projektkonvention). Known Limitation: zwei Etappen am selben Datum → `get_stage_for_date` kann die andere treffen (unkritisch, Zone praktisch gleich).

### Known Limitations / bewusst außerhalb

- Alarmpfad `compare_alert_guard._end_date_passed` prüft `end_date` weiter gegen **Wien** (freigegebene AC #2422 S5). Nicht Teil dieses Fixes.
- Mehrzonen-Vergleich: erster auflösbarer Ort entscheidet (wie Cron, #1726).
- Kein Ort mit auflösbarer Zone → UTC mit Warnung (`first_resolvable_tz`), nicht still.

### Reihenfolge

Spec → RED (Auckland/LA für Zielauflösung und Tag/Nacht; Bestandstests auf neue Signatur) → stage_weather → trip_selection + 3 Aufrufer → Register bereinigen → Eingangstests + Zeitzonen-Wächter.

### Open Questions

Keine Produktfrage offen (ADR-0044 entscheidet; Ortstag-Referenz = Versand-Cron).
