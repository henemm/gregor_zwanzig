---
entity_id: kompass_metric_format_4076
type: fast
created: 2026-12-27
status: draft
supersedes: []
---

# Mini-Spec: Windrichtung als Kompass-Text über metric_format (#4076)

**Issue #4076**, Scheibe S6d4a von #4018 (Fund-Art `VERARBEITUNG_AUSSEN` auf
null, #3825 / AC-P1 aus #3260). Reiner Umbau ohne sichtbare Änderung.

## Ist

Die Umrechnung Grad → 8-Sektor-Kompass existiert zweimal und wird an sieben
Stellen außerhalb des Verarbeitungsmoduls aufgerufen (9 Funde
`VERARBEITUNG_AUSSEN`):

- Definitionen: `src/utils/geo.py` (`degrees_to_compass`, Sektor-Daten
  `_COMPASS_LABELS` EN/DE) und die aufruferlose Altmethode
  `WeatherMetricsService.degrees_to_compass` in `src/services/weather_metrics.py`.
- Aufrufe: `src/services/windrichtung.py:33` (DE, `or None`),
  `src/services/trip_command_processor.py:761` und `:966`,
  `src/output/renderers/email/helpers.py:868` und `:939`,
  `src/output/renderers/email/compare_html.py:1338`,
  `src/output/renderers/email/outlook.py:704`.
- `metric_format._kompass` importiert selbst noch `utils.geo.degrees_to_compass`.

## Soll

- Neu `metric_format.himmelsrichtung(grad, *, lang="en", leer="") -> str`:
  `None` → `leer`; sonst `int(grad) % 360`, Sektor `round(grad / 45) % 8`
  (identisch zur bisherigen Logik, auch für negative Werte, Werte ≥ 360 und
  Kommazahlen). Unbekannte Sprache fällt auf EN zurück.
- Sektor-Bezeichnungen als Daten `KOMPASS_SEKTOREN = {"en": (...), "de": (...)}`
  in `src/app/metric_catalog.py` (Werte unverändert aus `_COMPASS_LABELS`).
- `metric_format._kompass` nutzt `himmelsrichtung` direkt.
- Alle sieben Aufrufer rufen `metric_format.himmelsrichtung` mit denselben
  Argumenten wie bisher (Sprache und Leerwert unverändert; die Anzeigen
  bleiben bei den EN-Kürzeln, `windrichtung.py` bei DE).
- Gelöscht: `utils.geo.degrees_to_compass`, `_COMPASS_LABELS`,
  `WeatherMetricsService.degrees_to_compass`.
- `degrees_to_compass` bleibt in `VERARBEITUNGS_FUNKTIONEN` des Scans, damit
  eine Wiedereinführung außerhalb erkannt wird.
- Ausnahmeliste `tests/unit/ein_katalog_ausnahmen.json` neu erzeugt
  (`uv run python -m tests.helpers.katalog_verarbeitung_scan --schreibe-ausnahmen`),
  `HOECHSTSTAND` 223 → 214 mit Vermerk #4076 (bei Rebase auf neueren
  `main` entsprechend mitgesenkt).

## Scope

Dateien App-Code: `src/output/metric_format.py`, `src/app/metric_catalog.py`,
`src/utils/geo.py`, `src/services/weather_metrics.py`,
`src/services/windrichtung.py`, `src/services/trip_command_processor.py`,
`src/output/renderers/email/helpers.py`, `compare_html.py`, `outlook.py`
(je 1–3 Zeilen, Summe deutlich unter 100 Zeilen; Dateizahl über 5, aber rein
mechanische Import-/Aufruf-Umstellung, vom Issue so zugeschnitten).
Tests: `tests/unit/test_utils_geo.py` (Kompass-Teil nach neuem Test
verschoben, haversine bleibt), `tests/integration/test_friendly_format_and_alerts_config.py`,
`tests/tdd/test_adhoc_metrik_formatierung.py`, `tests/tdd/test_outlook_darstellungsform.py`,
Ratsche + Ausnahmeliste. Kommentar in `.claude/hooks/briefing_mail_validator.py:1012`.

Nicht dabei: Übersetzung der Anzeige-Kürzel auf DE (wäre sichtbare Änderung),
andere `VERARBEITUNG_AUSSEN`-Funde (#4077–#4082).

## Test Plan

- Gleichlauf-Test: für jeden Grad −360…720 (ganze Zahlen) und ausgewählte
  Kommazahlen liefert `himmelsrichtung` in EN und DE dasselbe wie eine im Test
  von Hand geführte Sektortabelle (kein Import aus dem Produkt als Soll);
  `None` → `""` bzw. gesetzter Leerwert.
- Katalog-Scan: keine `VERARBEITUNG_AUSSEN`-Funde zu `degrees_to_compass` mehr,
  Ratsche mit Höchststand grün; Wiedereinführungs-Probe in einer Kopie wird erkannt.
- Bestehende Tests der Aufrufer (Befehls-Antwort, Outlook, Ad-hoc-Formatierung,
  Mail-Helfer, Windrichtungs-Hinweis) bleiben unverändert grün.
- Staging: Trip-Briefing-Validator und Orte-Mail-Validator gegen echt
  zugestellte Mail grün.

## Definition of Done

- AC-1 bis AC-4 durch Tests belegt, AC-5 nach Deploy per `workflow.py nachweis`.

## Acceptance Criteria

- **AC-1:** Given eine Windrichtung in Grad (ganze Zahlen von −360 bis 720 sowie Kommazahlen) oder `None`, When `metric_format.himmelsrichtung` in EN oder DE aufgerufen wird, Then liefert sie genau den Sektor der von Hand geführten Testtabelle (EN `N NE E SE S SW W NW`, DE `N NO O SO S SW W NW`) bzw. den Leerwert, und unbekannte Sprache liefert EN.
- **AC-2:** Given der Katalog-Scan über `src/`, When er läuft, Then meldet er keinen `VERARBEITUNG_AUSSEN`-Fund zu `degrees_to_compass` mehr, `utils.geo.degrees_to_compass` und `WeatherMetricsService.degrees_to_compass` existieren nicht mehr, und die Ratsche ist mit neuer Ausnahmeliste und gesenktem Höchststand grün.
- **AC-3:** Given eine Kopie einer Aufrufer-Datei, in die eine eigene Funktion `degrees_to_compass` wieder eingeführt und aufgerufen wird, When der Scan läuft, Then erkennt er den Fund und die Ratsche wird rot.
- **AC-4:** Given die bestehenden Tests von Befehls-Antwort, Outlook-Darstellung, Ad-hoc-Formatierung, Mail-Helfern und Windrichtungs-Hinweis, When sie nach dem Umbau laufen, Then sind sie ohne Änderung ihrer erwarteten Ausgaben grün (Wind-Kürzel in Mail, SMS und Telegram unverändert).
- **AC-5 (nachgelagert):** Given der Stand auf Staging, When ein Trip-Briefing und eine Orte-Mail echt zugestellt werden, Then sind `briefing_mail_validator.py` und `email_spec_validator.py` grün und die Windrichtungs-Spalten zeigen dieselben Kürzel wie vorher.
