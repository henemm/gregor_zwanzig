---
entity_id: fix_3546_ortstag_statt_utc
type: bugfix
created: 2026-12-03
updated: 2026-12-03
status: draft
version: "1.0"
workflow: fix-3546-ortstag-statt-utc
tags: [zeitzone, ortstag, adr-0044, eingangsbefehle, stage-weather, epic-2733]
---

# Kalendertag nach Ortszeit statt UTC (Zielauflösung und Tag/Nacht der Etappe)

## Approval

- [ ] Approved

## Purpose

Zwei Stellen vergleichen heute einen UTC-Kalendertag mit einem Ortstag: die Zielauflösung für Eingangsbefehle (Ortsvergleich gilt als aktiv oder abgelaufen) und die Tag/Nacht-Angabe (`is_day`) der Etappe. Beide sollen nach ADR-0044 dem Kalendertag der Ortszeit folgen, damit Befehl und planmäßiges Briefing denselben Tag sehen und Etappen außerhalb Mitteleuropas richtig angezeigt werden.

## Source

- **File:** `src/services/trip_selection.py`, `src/services/stage_weather.py`
- **Identifier:** `resolve_active_target`, `resolve_trip_only_target`, `resolve_command_target`, `_derive_is_day`

Schicht: ausschließlich Python-Core (`src/services/`). Kein Frontend- und kein Go-Code (der frühere Go-Spiegel `computeIsDay` existiert nicht mehr). Trip/Vergleich-Teilung: die Zielauflösung bedient beide Kontexte über dieselben Funktionen, kein neues Pendant. Mandantentrennung: keine Datenbewegung, `user_id` kommt wie bisher aus dem Reader-Kontext. Kanäle: Telegram, SMS und Premium-SMS (über denselben Auflöser) sowie Mail (Befehlsverarbeiter) bekommen dieselbe Ortstag-Rechnung.

## Estimated Scope

- **LoC:** ca. +30 bis +40 Produktivcode, ca. +60 bis +100 Tests
- **Files:** 5 Produktivdateien, 1 Wächter-Datei, mehrere Bestandstests, 1 bis 2 neue Testdateien
- **Effort:** medium

## Scope

- **Drin:** Ortstag statt UTC-Tag in der Zielauflösung der Eingangsbefehle (`resolve_active_target`, `resolve_trip_only_target`, `resolve_command_target` samt Aufrufern in Telegram-, SMS-/Premium-SMS-Reader und Befehlsverarbeiter) und in der Tag/Nacht-Ableitung der Etappe (`stage_weather._derive_is_day`); Bereinigung der drei `OFFEN(#3546)`-Registereinträge.
- **Nicht drin:** Stelle 3 (`weather_pattern.compute_for_trip`, bereits durch #3396 behoben); Alarmpfad `compare_alert_guard` (Wiener Tag, AC #2422 S5); keine Oberflächen- oder Textänderung.

## Definition of Done

- AC-1 bis AC-9 durch Kern-Tests belegt, vorher rot (AC-1/2/3/5/6) bzw. neu; Mutations-Gegenprobe des `implementation-validator` ohne unbemerkte Verfälschung.
- Pull Request mit allen 6 CI-Checks grün gemergt; Staging-Prüfung bestanden; Prod-Deploy mit `prod_selftest.py` Exit 0.
- Issue #3546 mit Ergebnis-Kommentar (inkl. Vermerk: Stelle 3 durch #3396 erledigt) geschlossen.

## Test Plan

- **Kern-Schicht (ohne Netz, ohne Mocks):** je AC ein Verhaltenstest wie unter dem AC als „Test:“ vermerkt, mit festen Zeitpunkten und echten Orten (Auckland, Los Angeles, Wien, Korsika); Bestandstests der Zielauflösung (`tests/tdd/test_eingangsauswahl_trip_und_vergleich.py`, `test_befehle_pausierte_vergleiche.py`, `test_orte_befehlsantworten_ohne_alten_namen.py`, `test_ortsvergleich_befehle_versand.py`, `test_vergleich_befehlsablehnung.py`, Fixtures) mit neuer Signatur grün; Zeitzonen-Wächter `tests/test_output_timezone_guard.py` grün.
- **Staging:** Eingangsbefehl per Telegram an ein Staging-Prüfkonto mit einem Ortsvergleich, dessen erster Ort außerhalb Mitteleuropas liegt, liefert das erwartete Ziel; Trip-Hub-Etappendaten (`is_day`) einer Etappe in Neuseeland abrufbar ohne Fehler.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `compare_slot_scheduler.preset_ortstag` | function | einzige Ortstag-Rechnung für Vergleiche (gleich wie Versand-Cron) |
| `utils.timezone.first_resolvable_tz` | function | Zone des ersten auflösbaren Orts, Warnung statt stillem UTC-Rückfall |
| `utils.timezone.local_dt` | function | Zeitstempel in Ortszeit umrechnen |
| `services.trip_day.display_tz` | function | Ortszone der Etappe an ihrem Tag |
| `load_all_locations` | function | Orte des Nutzers für die Reader und den Befehlsverarbeiter |
| `inbound_telegram_reader`, `inbound_sms_reader`, `trip_command_processor` | module | Aufrufer von `resolve_*`, müssen Orte mitgeben |
| `tests/test_output_timezone_guard.py` | test | Zeitzonen-Wächter mit Register und Schrumpf-Ratsche |
| ADR-0044, ADR-0051 | adr | Kalendertage folgen der Ortszeit; Befehl und Briefing teilen den Tag |

## Implementation Details

Entscheidung Variante A (siehe `docs/context/fix-3546-ortstag-statt-utc.md`):

1. **Zielauflösung** (`trip_selection.py`): `resolve_active_target`, `resolve_trip_only_target` und `resolve_command_target` bekommen das Pflicht-Keyword `all_locations: dict` ohne Default. Der Filter lautet je Preset `_vergleich_ist_aktiv(p, preset_ortstag(p, all_locations, now_utc))`. Der Docstring „Referenztag ist der UTC-Kalendertag“ wird korrigiert. Der Import von `preset_ortstag` erfolgt lokal, falls eine Zirkularität droht.
2. **Aufrufer:** Telegram (Nachrichtenpfad und Callback-Pfad), SMS (`_befehl_ergebnis`) und Befehlsverarbeiter (Namensgleichheit Trip/Vergleich) laden die Orte des Nutzers und reichen sie durch. Der Befehlsverarbeiter teilt einen kleinen privaten Helfer mit `_compare_ortstag`.
3. **Etappen-Tag/Nacht** (`stage_weather.py`): `_derive_is_day(weather_list, stage_date, tz)` mit Pflicht-`tz`; Vergleich `local_dt(pt.ts, tz).date() != stage_date`. Aufruf mit `display_tz(trip, stage.date)`. `_to_utc_date` wird gelöscht, der veraltete Go-Verweis im Docstring entfernt.
4. **Register:** Die drei Einträge `OFFEN(#3546)` in `tests/test_output_timezone_guard.py` werden entfernt (Schrumpf-Ratsche).
5. **Bestandstests** mit Direktaufrufen der `resolve_*`-Funktionen bekommen `all_locations=`; der Test, der den UTC-Vertrag kodiert, wird auf den Ortstag umgestellt.

Stelle 3 des Issues (`weather_pattern.compute_for_trip`) ist bereits durch #3396 behoben und braucht nur einen Issue-Vermerk.

## Expected Behavior

- **Input:** Eingangsbefehl mit Zeitpunkt `now_utc`; Vergleichs-Presets mit `end_date`; Orte des Nutzers. Für `is_day`: Stundenwerte einer Etappe und deren Ortszone.
- **Output:** Ein Vergleich gilt als aktiv, solange sein `end_date` nicht vor dem Ortstag seines ersten auflösbaren Orts liegt. `is_day` bewertet Stundenwerte, deren Ortsdatum dem Etappentag entspricht.
- **Side effects:** Keine. Ohne auflösbare Ortszone wird UTC verwendet und eine Warnung geloggt (bestehendes Verhalten).

## Acceptance Criteria

- **AC-1:** Given ein Ortsvergleich mit einem Ort in Los Angeles und `end_date` gleich dem heutigen Ortstag / When der Nutzer um 20:00 Ortszeit einen Befehl schickt (UTC ist dann schon der Folgetag) / Then wird der Vergleich als aktiv behandelt und als Ziel adressiert, statt fälschlich als abgelaufen zu gelten.
  - Test: Zielauflösung mit echtem Preset (Los Angeles) und festem Zeitpunkt 20:00 Ortszeit; erwartet wird der Vergleich als aktives Ziel.

- **AC-2:** Given ein Ortsvergleich mit einem Ort in Auckland und `end_date` gleich gestern Ortszeit / When der Nutzer kurz nach Ortsmitternacht einen Befehl schickt (UTC ist noch der Vortag) / Then gilt der Vergleich als abgelaufen und wird nicht als Ziel angeboten.
  - Test: Zielauflösung mit echtem Preset (Auckland) und Zeitpunkt kurz nach 00:00 Ortszeit; erwartet wird „kein aktives Ziel“.

- **AC-3:** Given dieselben Vergleiche in Los Angeles und Auckland / When ein Trip-only-Befehl eingeht / Then entspricht die Rückmeldung dem Ortstag („kein aktives Ziel“ bei abgelaufenem, Trip als Ziel bei aktivem Vergleich) und nicht dem UTC-Tag.
  - Test: `resolve_trip_only_target` mit beiden Orten an der jeweiligen Tagesgrenze; Ergebnis stimmt mit AC-1 und AC-2 überein.

- **AC-4:** Given ein Ortsvergleich in Los Angeles am Ortstag-Abend / When der Befehl über Telegram, SMS beziehungsweise Premium-SMS oder als Mail an den Befehlsverarbeiter eingeht / Then kommt jeder Kanal zum selben Ergebnis, weil alle Orte laden und denselben Auflöser mit Ortstag verwenden, und die Namensgleichheit von Trip und Vergleich nutzt ebenfalls den Ortstag.
  - Test: Befehl durch den jeweiligen Eingang (Telegram-Reader, SMS-Reader, Befehlsverarbeiter) mit demselben Vergleich; alle liefern das gleiche Ziel wie AC-1.

- **AC-5:** Given eine Etappe in Neuseeland mit Stundenwerten am Morgen, die auf den UTC-Vortag fallen / When die Tag/Nacht-Angabe (`is_day`) der Etappe berechnet wird / Then zählen diese Morgenstunden zum Etappentag und gehen nicht verloren.
  - Test: `_derive_is_day` mit echten Stundenwerten (Zeitzone Auckland) für einen Etappentag; die Morgenpunkte werden berücksichtigt.

- **AC-6:** Given eine Etappe in Los Angeles mit Abendstunden, die auf den UTC-Folgetag fallen / When die Tag/Nacht-Angabe berechnet wird / Then zählen auch diese Abendstunden zum Etappentag.
  - Test: `_derive_is_day` mit echten Stundenwerten (Zeitzone Los Angeles); die Abendpunkte werden berücksichtigt.

- **AC-7:** Given Vergleiche und Etappen in Mitteleuropa (Wien, Korsika) / When Zielauflösung und Tag/Nacht-Angabe laufen / Then ändert sich das Ergebnis gegenüber dem bisherigen Verhalten nicht.
  - Test: Regressionsfälle mit Wien- und Korsika-Orten an den Tagesgrenzen; Ergebnisse gleich den bisherigen Erwartungen.

- **AC-8:** Given ein Aufrufer der Zielauflösung, der die Orte nicht mitgibt, oder `_derive_is_day` ohne Zone / When der Code läuft / Then scheitert der Aufruf sofort laut (fehlender Pflicht-Parameter) und fällt nicht still auf UTC zurück. Hat ein Vergleich keinen Ort mit auflösbarer Zone, gilt UTC und es wird eine Warnung geloggt.
  - Test: Aufruf ohne `all_locations` beziehungsweise ohne `tz` löst `TypeError` aus; Preset ohne auflösbare Zone liefert UTC-Ergebnis und eine Warnung im Log.

- **AC-9:** Given das Zeitzonen-Wächter-Register / When der Wächter-Test läuft / Then enthält das Register keinen Eintrag `OFFEN(#3546)` mehr und der Test bleibt grün, einschließlich der Schrumpf-Ratsche.
  - Test: `tests/test_output_timezone_guard.py` läuft grün; das Register enthält die drei früheren Einträge nicht mehr.

## Known Limitations

- Der Alarmpfad `compare_alert_guard._end_date_passed` prüft `end_date` weiter gegen den Wiener Kalendertag (freigegebene AC #2422 S5). Das bleibt bewusst unverändert; eine Vereinheitlichung bräuchte ein eigenes ADR.
- Mehrzonen-Vergleich: der erste auflösbare Ort entscheidet (wie im Versand-Cron, #1726).
- Zwei Etappen am selben Datum: `get_stage_for_date` kann die andere treffen; unkritisch, da die Zone praktisch gleich ist.
- Stelle 3 (`weather_pattern.compute_for_trip`) wurde bereits durch #3396 behoben und ist nicht Teil dieser Änderung.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine neue; folgt ADR-0044 (Kalendertage nach Ortszeit) und ADR-0051
- **Rationale:** Die Entscheidung liegt bereits vor. Variante A (Orte durchreichen, `preset_ortstag`) wurde gewählt, weil Befehl und planmäßiges Briefing dann denselben Tag rechnen und ein vergessener Aufrufer laut scheitert. Keine Produktentscheidung offen.

## Changelog

- 2026-12-03: Initial spec created
