---
entity_id: rueckbau-3958
type: module
created: 2026-12-26
updated: 2026-12-26
status: draft
version: "1.0"
tags: [rueckbau, alarm, weather_change_detection]
supersedes: []
---

# Rückbau: from_display_config und from_trip_config (#3958)

## Approval

- [ ] Approved

## Purpose

`WeatherChangeDetectionService.from_display_config` und `from_trip_config` haben seit #3946 keinen Aufrufer im Produktivcode (Alarme laufen über `from_alert_rules` und die Alarm-Engine). Beide Methoden werden samt totem Testcode entfernt. Für Nutzer ändert sich nichts.

## Scope

- `src/services/weather_change_detection.py`: beide Methoden und der Docstring-Verweis entfallen; die nur dort benötigten Typ-Importe (`TripReportConfig`) entfallen, soweit sonst ungenutzt.
- `src/services/trip_alert.py` (Docstring), `src/app/metric_catalog.py` (Kommentare): Verweise nachziehen.
- `docs/adr/0010-...md`: Nachtrag, dass der Pfad `from_display_config` zurückgebaut ist; die Zusicherung „Vorboten lösen keinen Alarm aus“ gilt weiter über `default_change_threshold = None` und `get_change_detection_map()`.
- `docs/specs/modules/weather_change_detection.md`: die beiden Factories als entfernt vermerken.
- Tests: reine Tests der entfernten Methoden werden gelöscht, Tests, die nur einen Detektor brauchen, bauen ihn mit `WeatherChangeDetectionService()` (Katalog-Schwellen). Wächter-Baseline `test_resolution_loss_guard.py` verliert den Eintrag der entfernten Methode.

## Acceptance Criteria

- **AC-1:** Given der Quellcode unter `src/` / When nach `from_display_config` und `from_trip_config` gesucht wird / Then gibt es weder Definition noch Aufruf mehr.
- **AC-2:** Given die Vorboten-Metriken (Luftfeuchte, Taupunkt, Regenwahrscheinlichkeit, Bewölkung, Luftdruck, gefühlte Temperatur) / When ein Detektor mit den Katalog-Schwellen eine große Änderung dieser Werte prüft / Then entsteht kein Alarm-Eintrag (ADR-0010 bleibt durch Test belegt).
- **AC-3:** Given die Metriken Wind, Niederschlag und Schneefallgrenze / When ein Detektor mit Katalog-Schwellen Werte über der Schwelle vergleicht / Then werden Änderungen weiterhin erkannt (Schneefallgrenze 200 m Schwelle: -250 m erkannt, -100 m nicht).
- **AC-4:** Given die geänderten Test- und Wächter-Dateien / When die betroffenen Tests laufen / Then sind alle grün und `test_resolution_loss_guard` kennt keinen Eintrag mehr für die entfernte Methode.

## Test Plan

Betroffene Testdateien gezielt laufen lassen (unit/change_detection, snowfall_limit, issue_131, tdd/889, 3936, 2955, loader_display_config, integration friendly_format*, alert_snapshot_pipeline, resolution_loss_guard, adr-/budget-Wächter).

## Definition of Done

- [ ] AC-1 bis AC-4 belegt, betroffene Tests grün, CI grün, Issue #3958 mit Ergebnis kommentiert und geschlossen.

## Known Limitations

Archivierte Specs unter `docs/specs/_archive/` behalten ihre historischen Verweise.

## Changelog

- 2026-12-26: v1.0 Erstfassung (#3958)
