# Context: 3091-tagesfenster-fuer-alles

(Nachgeholter Workflow-Eintrag: Umsetzung, Tests und drei Adversary-Runden lagen vor dem Workflow-State vor, Inhalt aus Spec und Diff.)

## Request Summary

Issue #3091: Das Tagesfenster gilt für alles. Temperatur, gefühlte Temperatur, Wolken und Feuchte rechneten über die Gehzeit der Etappe, Wind/Böen/Regen/Gewitter über das Tagesfenster; die Stundentabellen (Mail-Etappentabelle, Telegram-Segment-Bubbles) folgten ebenfalls der Gehzeit. PO-Entscheidung 2026-11-30: eine Fensterwahl für alle Überblickswerte und Stundentabellen, in allen vier Kanälen gleich (ADR-0035, ADR-0095); die Gehzeit-Aufteilung aus #1317/#1417 ist abgelöst.

## Related Files

| File | Relevance |
|------|-----------|
| `src/output/renderers/day_window.py` | zentrale Fensterwahl: `build_day_window_points`, neu `segment_window_points`; `collect_hiking_window_points` entfällt |
| `src/output/renderers/sms_trip.py` | SMS-Token `L`/`D`/`FL`/`FD` aus Fensterpunkten (Premium-SMS trägt denselben Text) |
| `src/output/renderers/narrow.py` | Telegram-Kurzübersicht |
| `src/output/renderers/compact_summary.py` | Kurzzusammenfassung inkl. Wolkenmittel |
| `src/output/renderers/email/helpers.py`, `email/outlook.py` | Mail-Pillen, Ausblick-Zeile, Stundenzeilen |
| `src/output/renderers/trip_report.py` | `_extract_hourly_rows` (Stundentabellen) |
| `src/app/metric_catalog.py`, `src/output/renderers/compare_metric_catalog.py` | Katalog-Kommentare/Spaltenzuordnung |
| `docs/adr/0035-*` | Nachtrag: Aufteilung #1317/#1417 abgelöst |

## Existing Patterns

Fensterwahl über `report_config.day_window_*` (Standard 4–19); Nachtfenster (`N`, `FN`, „Nacht am Ziel“) bleibt eigenständig; fail-soft auf Etappenaggregat (SMS) bzw. entfällt (Telegram-Übersicht).

## Risks

- Fenster nach Etappenende: keine Phantomstunden aus der Segment-Zeitreihe (AC-8/AC-10, Adversary F001).
- Mitternachtsetappen und Fenster über Mitternacht (AC-12).
- Golden-/Schnappschuss-Dateien ändern sich fachlich begründet; Freigabe-Vermerke in `tests/golden/FREIGABE.json` (Beleg #3091).
