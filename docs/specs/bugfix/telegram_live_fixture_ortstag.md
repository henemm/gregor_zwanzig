---
entity_id: telegram_live_fixture_ortstag
type: bugfix
created: 2026-12-26
updated: 2026-12-26
status: draft
supersedes: []
version: "1.0"
tags: [testaufbau, telegram, zeitzone, issue-3939]
---

# Telegram-Live-Fixture nimmt Ortstag des Trips statt Prozesstag

## Approval

- [ ] Approved

## Purpose

Die Telegram-Live-Fixture legt Test-Trip und Wetterablage für "heute/morgen" an. Sie nimmt dafür den Kalendertag des Testprozesses (`date.today()`) statt den Kalendertag am Ort des Trips (Korsika, Europe/Paris). Der Testprozess läuft bewusst in `America/St_Johns` (UTC-3:30, Wächter #1402); zwischen 00:00 und 03:30 UTC liegt sein Tag einen Tag hinter dem Ortstag, "morgen" fehlt, und der Live-Test meldet fälschlich "noch keine Wetterdaten" (Issue #3939). Reiner Testaufbau-Fehler, kein Produktcode.

## Source

- **File:** `tests/tdd/_telegram_live_fixture.py`
- **Identifier:** `ensure_test_user_with_active_trip`, `active_trip_for`, `_ensure_weather_snapshot`, `_create_active_trip` (neu: `_ortstag`)

> **Schicht-Hinweis:** Nur Testcode (`tests/tdd/`). Kein Frontend, keine Go-API, kein Python-Core-Produktcode.

> **Querschnitts-Prüfpunkte:** Kein Trip/Compare-Pendant. Keine Nutzerdaten-Bewegung im Produkt (Fixture nutzt weiter ihren eigenen Testnutzer, `user_id` aus der Fixture, nie `"default"`). Keine Änderung an Briefing-/Alarm-Inhalt; alle vier Kanäle unberührt.

## Scope

- **LoC:** ca. +70/-10 (davon rund 50 Testcode)
- **Files:** 3
- **Effort:** low

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `tests/tdd/_telegram_live_fixture.py` | MODIFY | Helfer `_ortstag`, Konstante für Trip-Koordinate, optionaler Parameter `jetzt`, vier `date.today()`-Stellen ersetzt |
| `tests/tdd/test_issue_686_telegram_functional_live.py` | MODIFY | Assertion (ca. Zeile 137) vergleicht gegen Ortstag statt Prozesstag |
| `tests/tdd/test_issue_3939_fixture_ortstag.py` | CREATE | Neuer deterministischer Rot-Test ohne Netz, `data_dir=tmp_path` |

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/utils/timezone.py` (`tz_for_coords`) | module | Ortszone aus Trip-Koordinate (bereits von der Fixture für Etappenzeiten genutzt) |
| Root-`conftest.py` (TZ-Wächter #1402) | testinfra | Prozess-TZ bleibt `America/St_Johns`, wird nicht angetastet |

Keine neuen externen Abhängigkeiten.

## Implementation Details

- Konstante für die Trip-Koordinate (42.15 / 9.13) einmal in der Fixture definieren; Etappenzeiten und neuer Helfer nutzen dieselbe Konstante.
- Helfer `_ortstag(jetzt_utc: datetime | None = None) -> date`: nimmt einen UTC-Zeitpunkt (Default `datetime.now(timezone.utc)`), rechnet mit `tz_for_coords` in die Ortszone um und liefert das Kalenderdatum dort.
- `ensure_test_user_with_active_trip`, `_create_active_trip` und `active_trip_for` nehmen optional `jetzt` (UTC-Zeitpunkt, Default jetzt) und reichen es durch; `_ensure_weather_snapshot` bekommt den Ortstag bzw. `jetzt`.
- Alle vier `date.today()`-Stellen für Trip- und Snapshot-Tage entfallen. Heute-Etappenzeiten bleiben bei `datetime.now(tz=tz_for_coords(...))`, werden aber auf `jetzt` umgestellt, damit Datum und Zeit konsistent bleiben.
- Keine Mocks, kein `patch`: Testbarkeit allein über den injizierbaren Zeitpunkt.

## Expected Behavior

- **Input:** optionaler UTC-Zeitpunkt `jetzt` (Default: aktuelle Zeit).
- **Output:** Trip mit Etappen für Ortstag heute und morgen; Wetterablage deckt dieselben Tage ab; `active_trip_for` findet den Trip am Ortstag.
- **Side effects:** keine; Produktcode, Nutzer-Oberfläche und Prozess-TZ bleiben unverändert.

## Acceptance Criteria

- **AC-1:** Given der gestellte Zeitpunkt 01:30 UTC (Prozesstag liegt einen Tag hinter dem Ortstag in Europe/Paris) / When die Fixture einen aktiven Trip anlegt (ohne Netz, `data_dir=tmp_path`) / Then enthält der Trip Etappen für den Ortstag heute und morgen und gilt am Ortstag als aktiv.
  - Test: Neuer Test `test_issue_3939_fixture_ortstag.py` stellt `jetzt` auf 01:30 UTC und prüft Etappendaten und `active_trip_for` gegen den Ortstag (Rot vor dem Fix, da Prozesstag gestern wäre).

- **AC-2:** Given der gestellte Zeitpunkt liegt zur Tagesmitte (z. B. 12:00 UTC, Prozess- und Ortstag identisch) / When dieselbe Fixture denselben Trip anlegt / Then entstehen unverändert Etappen für heute und morgen (kein Rückschritt).
  - Test: Derselbe Testaufbau mit 12:00 UTC; Etappen und Aktivität entsprechen dem gemeinsamen Kalendertag.

- **AC-3:** Given der Quelltext der Fixture nach dem Fix / When Trip-Tage und der Zieltag der Wetterablage bestimmt werden (Zieltag-Bestimmung als netzfreier Helfer, z. B. `_snapshot_zieltag(trip, jetzt)`) / Then stammen alle Tage aus dem Ortstag-Helfer und nirgends aus dem Prozesstag (`date.today()`).
  - Test: Verhaltenstest über zwei gestellte Zeitpunkte (01:30 UTC und 12:00 UTC): Trip- und Snapshot-Tage folgen jeweils dem Ortstag, auch wenn der Prozesstag abweicht. Kein Dateiinhalt-Check.

- **AC-4 (nachgelagert):** Given der Staging-Lauf `staging_telegram_live.py` zwischen 00:00 und 03:30 UTC / When alle sieben Telegram-Befehle abgefragt werden / Then liefern alle sinnvolle Inhalte, auch `timeline_morgen`, ohne "noch keine Wetterdaten".
  - Test: Live-Lauf in diesem Zeitfenster; Beleg per `workflow.py nachweis` (nachgelagert, da zeitfensterabhängig).

## Test Plan

- **Kern-Schicht (deterministisch, ohne Netz):** `uv run pytest tests/tdd/test_issue_3939_fixture_ortstag.py` — zuerst rot (01:30 UTC liefert vor dem Fix Etappen gestern/heute), nach dem Fix grün; dazu `tests/tdd/test_issue_686_telegram_functional_live.py` (Fixture-Teil mit `tmp_path`) als Regressionslauf.
- **Live-Schicht (nachgelagert, AC-4):** `staging_telegram_live.py` gegen Staging im Fenster 00:00–03:30 UTC; Ergebnis per `workflow.py nachweis` ablegen.
- Keine Mocks/`patch`; die Uhr wird allein über den Parameter `jetzt` gestellt.

## Definition of Done

- AC-1 bis AC-3 durch den neuen Test belegt, vorher rot, nachher grün.
- Betroffene bestehende Fixture-Tests grün.
- Keine `date.today()`-Stelle mehr für Trip-/Snapshot-Tage in der Fixture.
- AC-4 nach Deploy im Nachtfenster belegt (`workflow.py nachweis`), erst dann Issue #3939 schließen.

## Known Limitations

- AC-4 ist nur im Zeitfenster 00:00-03:30 UTC beweisbar und wird nachgeliefert.
- Die Prozess-Zeitzone `America/St_Johns` bleibt bewusst unverändert; `GZ_TEST_PROCESS_TZ=UTC` ist kein Ausweg.
- Kein Nutzer-sichtbarer Effekt; behoben wird allein die Zuverlässigkeit des Tests.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Reine Korrektur im Testaufbau, keine Entscheidungsfläche (Kanäle, Provider, Datenmodell, Auth, Deploy) berührt. Alternative (Prozess-TZ auf UTC stellen) verworfen: kippt den bewussten Wächter #1402.

## Changelog

- 2026-12-26: Initial spec created (Issue #3939)
