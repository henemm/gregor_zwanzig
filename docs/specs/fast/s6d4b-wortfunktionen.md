---
entity_id: s6d4b_wortfunktionen
type: fast
created: 2026-12-27
supersedes: []
status: draft
---

# Mini-Spec: Wort- und Symbolfunktionen aus weather_metrics.py nach metric_format (#4077, Teil von #4018)

Wert→Wort/Symbol wird nur noch in `src/output/metric_format.py` verarbeitet.
`weather_metrics.py` verliert die zehn Altfunktionen (`get_weather_emoji`,
`_night_emoji`, `_dni_emoji`, `_cloud_pct_emoji`, `format_wind_strength`,
`format_precip_intensity`, `format_precip_daily_sum`,
`format_rain_probability_scale`, `format_sunshine_scale`,
`WeatherMetricsService.get_weather_symbol`). Neu in `metric_format`:
`wetter_emoji(...)` (Prioritätskette WMO → Nacht → DNI → Wolken, mit der
WMO-Tabelle). Die Sonnen-Wortskala wird als Skala `sunshine` in
`metric_catalog.WORTSKALEN` Daten und läuft über `wort`. Die vier Aufrufe in
`email/helpers.py` rufen `wort`/`wetter_emoji` direkt. `degrees_to_compass`
und `fmt_val` gehören zu anderen Teilen und bleiben unberührt.

Nebenwirkungen: keine neuen Abhängigkeiten, keine Schema- oder Config-Änderung.
Geänderte Dateien: weather_metrics.py, metric_format.py, metric_catalog.py,
email/helpers.py, Ausnahmeliste + Ratsche, Tests der Altfunktionen auf die
neuen Namen umgestellt.

## Acceptance Criteria

- **AC-1:** Given der Bestand, When die Ratsche „Ein Katalog“ läuft, Then hat `weather_metrics.py` keinen Fund `VERARBEITUNG_AUSSEN` für die zehn Funktionen mehr und `email/helpers.py` 4 weniger (17 insgesamt), Ausnahmeliste und Höchststand sind entsprechend gesenkt, die Ratsche ist grün.
- **AC-2:** Given beliebige Werte an den Bandgrenzen (Wind, Niederschlag Stunde/Tag, Regenwahrscheinlichkeit, Sonnenstunden, Nacht, DNI, Wolken, WMO-Codes, None), When `metric_format.wort`/`wetter_emoji`/`wetter_symbol` aufgerufen werden, Then liefern sie exakt die Ausgaben der bisherigen Funktionen (DE und EN).
- **AC-3:** Given die Altfunktionen in weather_metrics, When ein Aufrufer sie importieren will, Then existieren sie dort nicht mehr (keine Durchreicher, kein Umbenennen als Umgehung).
- **AC-4:** Given Mail-Zellen mit Wind, Niederschlag, Regenwahrscheinlichkeit und Wetter-Emoji im Einfach-Modus, When die Mail gerendert wird, Then ist die Ausgabe unverändert (bestehende Mail-Tests grün, Staging-Mail durch den Validator geprüft).

## Scope

5 App-Dateien (weather_metrics.py, metric_format.py, metric_catalog.py, email/helpers.py plus Ausnahmeliste/Ratsche als Testdaten), Ausgabe in Mail, SMS und Telegram unverändert. Nicht im Scope: `degrees_to_compass`, `fmt_val`, andere Teile von #4018.

## Definition of Done

Ratsche und alle betroffenen Tests grün, Mail-Ausgabe unverändert, PR mit grüner CI auf aktuellem main gemergt, Staging-Prüfung (`/e2e-verify`) bestanden, Produktion ausgeliefert, Issue #4077 geschlossen.

## Test Plan

Gegenprobe vor dem Umbau: Ausgaben der Altfunktionen an allen Bandgrenzen als feste Werte festhalten (grün auf Bestand), dann gegen `metric_format` laufen lassen. Ratsche `test_ein_katalog_eine_verarbeitung_ratsche.py` (rot, solange Ausnahmeliste zu hoch steht, dann grün). Bestehende Tests `test_weather_emoji_dni`, `test_skalenwoerter_sprache`, `test_outlook_darstellungsform`, `test_4042_symbolgrenzen` auf neue Namen umgestellt. Mail-Validator auf Staging.
