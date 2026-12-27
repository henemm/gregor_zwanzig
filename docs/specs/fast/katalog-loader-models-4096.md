---
entity_id: katalog_loader_models_4096
type: fast
created: 2026-12-27
status: draft
supersedes: []
---

# Mini-Spec: Konfiguration und Datenmodell lesen Metrik-Kennungen aus dem Katalog (#4096)

**Issue #4096**, Teil von #4019 (Ratsche „ein Katalog, eine Verarbeitung" auf null,
#3825 / AC-P1 aus #3260). Reine Umstellung: Verhalten, gespeicherte Daten und
Ausgabe in Mail, SMS und Telegram bleiben unverändert.

## Ist

Fund-Art `ID_SAMMLUNG`, 9 Funde: `src/app/loader.py` 8 (Alarm-Grundauswahl als
Literal, `_ALT_ALERT_LEVEL_KEYS`, `_DERIVED_METRIC_RULES` mit 6 Zeilen),
`src/app/models.py` 1 (dieselbe Alarm-Grundauswahl als `default_factory`).

## Soll

- **Katalog** (`src/app/metric_catalog.py`) führt die drei Fakten als Eigenschaft:
  die Grundauswahl der Tages-Summe (Reihenfolge wie bisher), die Zuordnung
  Alt-Schlüssel → Alarm-Name (inkl. verworfenem `wind_chill_min_c`) und je
  abgeleiteter Größe ihre Elterngröße.
- **Ableitung** der Regeln in `src/output/metric_format.py` (z. B. Liste der
  abgeleiteten Größen samt Eltern in bisheriger Reihenfolge).
- **Loader und Modell** enthalten keine Kennungs-Literale mehr, sondern lesen
  diese Ableitung. Kein Umbenennen oder Umformen als Umgehung (eine Kennung in
  einer Variablen statt im Literal gilt nicht).
- **Ratsche:** `src/app/loader.py` und `src/app/models.py` verschwinden aus
  `tests/unit/ein_katalog_ausnahmen.json`; `HOECHSTSTAND` in
  `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` sinkt um 9 (187 → 178)
  mit Kommentar „#4096: -9". Andere Teile von #4019 ändern dieselben Dateien
  parallel: vor dem Merge auf aktuellen `main` bringen und Höchststand neu
  berechnen.
- Nebenwirkungen: keine neuen Abhängigkeiten, keine neuen Berechtigungen, keine
  geänderten Speicher-Schlüssel; der Katalog importiert `app.models` nicht
  (kein Importkreis).

## Scope

Dateien: `src/app/metric_catalog.py`, `src/output/metric_format.py`,
`src/app/loader.py`, `src/app/models.py`, `tests/unit/ein_katalog_ausnahmen.json`,
`tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` (App-Code unter 250
Zeilen).

## Test Plan

Rot zuerst: Ratschen-Test mit gesenktem Höchststand und entfernten Ausnahmen
schlägt an; Unit-Tests für die neuen Katalog-Ableitungen (Grundauswahl,
Alt-Schlüssel, abgeleitete Größen samt Reihenfolge). Danach grün; dazu die
bestehenden Tests zu Loader, Modell und Katalog. Prüfnachweis über den
Prüfzugang (Staging-Deploy, Mail-Prüfung beider Sprachen, Telegram live).

## Acceptance Criteria

- **AC-1:** Given ein Trip ohne gespeicherte `daily_summary_metrics`, When er
  geladen oder neu angelegt wird, Then lautet die Auswahl unverändert
  Niederschlag, Wind, Sicht, Gewitter in dieser Reihenfolge, und Loader und
  Modell enthalten dafür kein eigenes Kennungs-Literal.
- **AC-2:** Given gespeicherte `metric_alert_levels` mit Alt-Schlüsseln (z. B.
  `temp_max_c`, `snow_line`, `wind_chill_min_c`), When der Trip geladen wird,
  Then werden sie wie bisher auf die Alarm-Namen verschoben bzw. verworfen,
  ein vorhandener Neu-Schlüssel gewinnt, alle anderen Einträge bleiben
  unverändert (Read-Modify-Write, kein Replace).
- **AC-3:** Given eine Metrik-Liste mit Elterngrößen Temperatur und/oder
  Windchill, When abgeleitete Größen angehängt werden, Then entstehen dieselben
  sechs Tag/Nacht-Einträge in derselben Reihenfolge, mit `enabled`, `bucket`
  und `order` der Elterngröße und `derived=True`; ohne Elterngröße entsteht
  nichts, vorhandene Einträge bleiben unberührt.
- **AC-4:** Given die Ausnahmeliste und der Höchststand der Ratsche, When der
  Ratschen-Test läuft, Then ist er grün, `loader.py` und `models.py` stehen
  nicht mehr in der Liste und der Höchststand ist um genau 9 gesenkt.
- **AC-5:** Given die bestehenden Unit-Tests zu Loader, Modell und Katalog sowie
  der Prüfnachweis auf Staging (Mail beider Sprachen, Telegram), When sie
  laufen, Then sind sie ohne Änderung der Erwartungswerte grün.

## Definition of Done

- AC-1 bis AC-5 durch Tests und Prüfnachweis belegt, Ratsche grün, Issue #4096 geschlossen.
