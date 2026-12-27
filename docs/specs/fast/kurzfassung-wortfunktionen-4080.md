---
entity_id: kurzfassung_wortfunktionen_4080
type: fast
created: 2026-12-27
status: draft
supersedes: []
---

# Mini-Spec: Wortfunktionen der Kurzfassung ueber metric_format (#4080)

**Issue #4080, Teil von #4018 (VERARBEITUNG_AUSSEN auf null, #3825 / #3260).**
`src/output/renderers/compact_summary.py` haelt sieben Verarbeitungsfunktionen
(Wert -> Wort/Satz) ausserhalb von `metric_format`: `_format_clouds`,
`_format_precipitation`, `_precip_adjective`/`_precip_wort`, `_find_rain_pattern`,
`_format_wind`, `_find_wind_peak`, `_format_thunder` (12 Fundstellen aus
Definitionen und Aufrufen). Die Ratsche „Ein Katalog, eine Verarbeitung“
(ADR-0127) fuehrt sie als Bestand.

## Loesung

Die Logik wandert unveraendert nach `src/output/metric_format.py` als oeffentliche
Funktionen mit ausdruecklichen Parametern (Zeitzone, Sprache, Datenluecke statt
`self._tz/_lang/_has_gap`): `wolken_satz`, `niederschlag_satz`, `wind_satz`,
`gewitter_satz` (samt Hilfen fuer Regenmuster, Niederschlagsart und Boeen-Spitze,
die dort als private Hilfen liegen). `CompactSummaryFormatter` ruft nur noch
diese vier auf; die sieben Methoden entfallen. Das ist ein Umzug, kein Umbenennen:
die Satzbau-Logik haengt an Metrik-Wissen (Regengrenze, Windstufe, Gewitterstufe,
Hagel) und gehoert damit ins Metrik-Modul; es bleibt keine Verarbeitungsfunktion
in der Kurzfassung zurueck. Die Ausnahmeliste
(`tests/unit/ein_katalog_ausnahmen.json`) verliert `compact_summary.py`
(VERARBEITUNG_AUSSEN 12 -> 0), `HOECHSTSTAND` sinkt von 213 auf 201.

**Umfang:** reine Verschiebung (~230 Zeilen aus der Kurzfassung nach
metric_format, Netto ca. +20); 2 Quelldateien App-Code plus Ausnahmeliste, Ratsche
und die Tests, die die entfernten privaten Methoden direkt riefen.

## Acceptance Criteria

- **AC-1:** Given der Ratsche-Test `test_ein_katalog_eine_verarbeitung_ratsche.py`, When er auf dem umgebauten Stand laeuft, Then ist er gruen mit `HOECHSTSTAND = 201` und ohne Eintrag fuer `compact_summary.py` in der Ausnahmeliste.
- **AC-2:** Given `compact_summary.py` nach dem Umbau, When der Scanner VERARBEITUNG_AUSSEN darauf laufen laesst, Then findet er 0 Stellen, und die Datei enthaelt keine Methode, die Wolken-, Niederschlags-, Wind- oder Gewitterwort selbst aus Messwerten baut (keine Umbenennung als Umgehung).
- **AC-3:** Given dieselben Stundendaten wie vor dem Umbau (Wolken, Regen als Dauer/Spitze/ab/bis/Fenster, Schnee/gemischt, trocken mit und ohne Datenluecke, Wind mit Kompass und Boeen, Gewitter LOW/MED/HIGH mit Herkunft und Hagel), When die Kurzfassung in DE und EN gebaut wird, Then ist jeder Satz zeichengleich zur Ausgabe vor dem Umbau (Telegram, E-Mail, SMS-Anteil unveraendert).
- **AC-4:** Given die bestehenden Tests zu Kurzfassung, Gewitter, Tagesfenster und Zeitzone, When sie nach dem Umbau laufen, Then sind sie gruen, ohne Abschwaechung ihrer Zusicherungen (Aufrufe der entfernten Methoden zeigen auf die neuen metric_format-Funktionen).

## Scope

`src/output/renderers/compact_summary.py`, `src/output/metric_format.py`,
`tests/unit/ein_katalog_ausnahmen.json`, `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`
sowie die Tests `test_utc_localtime`, `test_metric_format_slice6_scales`,
`test_hail_compact_summary_thunder`, die entfernte Methoden direkt riefen.
Nicht im Scope: neue Texte, geaenderte Schwellen, andere Dateien der Ausnahmeliste
(#4076 bis #4079 laufen parallel).

## Test Plan

Vorher-Nachher-Gleichheit: ein Golden-Test fuehrt die Kurzfassung ueber die Faelle
aus AC-3 (DE/EN) aus und vergleicht mit den vor dem Umbau erzeugten Saetzen. Dazu die
Ratsche und die betroffenen Bestandstests; Staging-Pruefung ueber `/e2e-verify`.

## Definition of Done

Ratsche gruen mit gesenktem Hoechststand, Golden- und Bestandstests gruen, Mail- und
Telegram-Pruefung auf Staging bestanden, ausgeliefert ueber `/70-deploy`, Issue #4080 zu.
