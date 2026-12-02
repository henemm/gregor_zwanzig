# Context: feat-2799-s7b1c-orte (Issue #2799, Scheibe S7b1c)

## Request Summary

Dritter Teil von Lieferplan-Teil S7b1 der Gesamt-Spec `docs/specs/modules/feat_2799_s7_ampel_weitere.md`
(Zuschnitt: `docs/context/feat-2799-s7b1b-bezug.md` Z. 75-78, Variante B). Die Orte-Renderer
(Ortsvergleich) bekommen je Ort die bezugsbereinigte Ampel: `ampel_mit_bezug(resolve_ampel(preset), bezug_fuer(loc_result.location))`.
Bezug = `SavedLocation.elevation_m` (Pflichtfeld, `src/app/user.py:60`). Übersichtstabelle (Spalten = Orte,
Zeilen = Metriken, `sev` je Zeile vorgebunden) und Kopf (`ampel["template"]`) bleiben bei der Preset-Ampel bis S7b2.
Sichtbar ändert sich nichts, solange `freezing_level`/`snowfall_limit` nicht in `AMPEL_LESER` stehen.

## Related Files (Ist, origin/main 167b3aebf)

| Datei | Stelle | Ampel-Nutzung je Ort |
|---|---|---|
| `src/app/ampel.py` | `ampel_mit_bezug` :237, `bezug_fuer` :263 | fertige Funktionen aus S7b1a; `bezug_fuer(SavedLocation)` liest `elevation_m` |
| `src/output/renderers/comparison.py` | Klartext `render_comparison_text` :225 `ampel = resolve_ampel(preset)`; Schleife je Ort :340-415 | Stundenzellen `hour_cell_texts(..., ampel=ampel)` :397, Ausblick `_build_location_outlook_rows` :350/356 und `render_outlook_plain` :410 |
| `src/output/renderers/comparison.py` | Telegram `render_compare_telegram` :831 `ampel = resolve_ampel(preset) if preset is not None else None`; Tupel `outlook` :832 an `_telegram_location_block` | Einfach-Zellen `_ampel_stunde` :671/723 (über `outlook[3]` :888), Ausblick :969-979 |
| `src/output/renderers/comparison.py` | SMS/Premium-SMS `render_compare_sms` :1166 `ampel = resolve_ampel(preset)` → `_render_compare_sms_body` → `_sms_location_variants(..., ampel=ampel)` :1203 | `@h`-Marke je Ort |
| `src/output/renderers/email/compact_compare.py` | :222 `ampel = resolve_ampel(preset)`; Schleife :236-239 | nur `_ausblickzeile(..., ampel=ampel)` :238 (Trend-Token :167/172) |
| `src/output/renderers/email/compare_html.py` | :1962 `ampel = resolve_ampel(preset)`; Kopf :1971 (`vorlage_label`); Übersicht :1999; `_per_location` :2023-2038 | Stundentabelle `_render_location_section(..., ampel=ampel)` :2025, Ausblick `_render_location_outlook(..., ampel=ampel)` :2037 |

## Existing Patterns

- Trip (S7b1a): `trip_report.py:195` `_ampel = ampel_mit_bezug(resolve_ampel(_dc_uncollapsed), bezug_fuer(stage_stats))` — einmal rechnen, durchreichen.
- Telegram ohne Preset: `ampel is None` → `None` durchreichen, `ampel_mit_bezug` NICHT rufen (Vorgabe S7b1b-Kontext Z. 77).
- Muster für Orte: je Ort einmal `ampel_mit_bezug(ampel, bezug_fuer(loc_result.location))` an der Stelle, an der heute `ampel` in den Ortsblock geht. Keine neue Komponente, kein Pendant (#1170): dieselben Funktionen wie Trip.
- RED-Muster: `tests/tdd/test_2799_s7b1a_bezug.py` / `test_2799_s7b1b_bezug.py` — `monkeypatch` von `app.ampel.AMPEL_LESER` um `freezing_level`, Wirkungsvergleich mit/ohne Höhe.

## Dependencies / Dependents

- Upstream: S7b1a (Funktionen, live), S7b1b (Trip Klartext/Kompakt, live).
- Downstream: S7b2 (Aktivierung, Übersichtstabelle je Spalte, Anzeigewert, Hinweis „keine Höhe“, SMS-Verhaltenstest F001), S7c1 (Alarm mit Bezug; `compare_alert.py`, `alert_channel_texts.py` bleiben bei `resolve_ampel`).
- Weitere Aufrufer mit `resolve_ampel(preset)` bleiben unberührt: `placements_view_service.py:816`, `compare_alert.py:975`, `alert_channel_texts.py:77/108`.

## Existing Specs / Tests

- Gesamt-Spec `docs/specs/modules/feat_2799_s7_ampel_weitere.md` (Lieferplan S7b1, Nachtrag Dreiteilung).
- Goldens: `tests/golden/test_vergleichs_mail_golden.py` (HTML + Klartext DE/EN, Telegram/SMS über `tests/helpers/vergleichs_mail_fixture.py:130 render_kanaele`; Orte mit `elevation_m` 574/674/774 und 1370). Orte-Kompakt NICHT byte-abgedeckt (nur `tests/tdd/test_orte_kompakt_mail.py` Zeilen/Header) → vorab Golden aus heutigem Code anlegen.
- Weitere Orte-Tests: `test_3172_orte_sms_token_zeile.py`, `test_3047_runde7_orte_kanaele.py`, `test_orte_kompakt_mail.py`, Ratsche `test_profil_ampel_kette.py`.
- Validator Staging: `email_spec_validator.py` (Orte-Mail), Telegram-Live.

## Risks

- Byte-Gleichheit: `ampel_mit_bezug` entfernt bei `bezug_m is None` beide relativen Metriken — heute ohne Wirkung, weil nicht in `AMPEL_LESER`; Goldens müssen byte-gleich bleiben.
- Telegram ohne Preset (`None`) darf nicht in `ampel_mit_bezug` laufen (`dict(None)` → TypeError).
- SMS-Kürzungspfad `_sms_fit_locations` bekommt Varianten je Ort; Ampel muss vor dem Variantenbau je Ort gesetzt werden, nicht global.
- Scope: 3 Produktivdateien, je wenige Zeilen (≈ 15-25 LoC) + Kompakt-Golden + RED-Test; unter dem Limit.
- Kein Schema-, Endpoint- oder Mandanten-Bezug (reine Renderer-Durchreichung).

## Analysis

**Type:** Feature (Vorbau ohne sichtbare Änderung, Teil S7b1c der Gesamt-Spec). Score 2 → Kontext und Analyse in einem Durchgang; der Zuschnitt (Variante B) ist bereits in `feat-2799-s7b1b-bezug.md` begründet und entschieden, daher keine erneute Varianten-Erkundung.

### Affected Files

| Datei | Change | Inhalt |
|---|---|---|
| `src/output/renderers/comparison.py` | MODIFY | Klartext: je Ort `ampel_ort` in der Schleife :340 für Stundenzellen und Ausblick; Telegram: `outlook`-Tupel je Ort mit `ampel_mit_bezug` (nur wenn `ampel is not None`); SMS: `_render_compare_sms_body` übergibt je Ort `ampel_mit_bezug(ampel, bezug_fuer(loc.location))` an `_sms_location_variants` |
| `src/output/renderers/email/compact_compare.py` | MODIFY | Schleife :236: `_ausblickzeile(..., ampel=<je Ort>)` |
| `src/output/renderers/email/compare_html.py` | MODIFY | `_per_location`: einmal `ampel_ort` je Ort für `_render_location_section` und `_render_location_outlook`; Kopf (`vorlage_label`) und `_render_overview_table` bleiben bei `ampel` |
| `tests/golden/...` Orte-Kompakt (DE/EN) + Testdatei | CREATE | Byte-Golden aus heutigem Code (vor der Änderung erzeugt, eigener Commit) |
| `tests/tdd/test_2799_s7b1c_orte.py` | CREATE | RED-Wirkungstests je Kanal |
| `docs/specs/modules/feat_2799_s7b1c_orte.md` | CREATE | Teil-Spec |

### Scope / Risk

3 Produktivdateien, ca. 15-25 LoC. Risiko niedrig: ohne `freezing_level`/`snowfall_limit` in `AMPEL_LESER` ist `ampel_mit_bezug` wirkungsneutral (die entfernten bzw. verschobenen Einträge liest niemand) — belegt durch byte-gleiche Goldens (Orte HTML/Klartext DE/EN, Telegram/SMS, neu Orte-Kompakt).

### Technical Approach

- Je Ort genau einmal `ampel_mit_bezug(ampel, bezug_fuer(loc_result.location))`; Bezug = `SavedLocation.elevation_m`. Kein neuer Baustein, keine neue Funktion (dieselben wie Trip, #1170).
- Telegram ohne Preset: `ampel is None` bleibt `None` (kein Aufruf).
- Fehler-Orte (`error`) bekommen die Ampel ebenfalls je Ort (unschädlich, sie rendern nur `n/a`).
- Übersichtstabelle, Kopf, Alarm-/Befehls-/Vorschau-Pfade (`compare_alert.py`, `alert_channel_texts.py`, `placements_view_service.py`) bleiben bei `resolve_ampel(preset)` (S7b2 / S7c1).

### Tests

- RED (Muster `test_2799_s7b1b_bezug.py`): `monkeypatch` `app.ampel.AMPEL_LESER` um `freezing_level`, Preset mit relativer Grenze; zwei Orte gleicher Wetterdaten, aber unterschiedlicher `elevation_m` → Stufe/Marke unterscheidet sich je Ort in: Orte-HTML Stundentabelle, Orte-Klartext, Orte-Kompakt (Ausblick), Telegram (Einfach-Zelle/Ausblick), SMS (`@h`-Marke). Zusätzlich: Übersichtstabelle bleibt bei der Preset-Ampel (unverändert gegenüber heute).
- GREEN byte-gleich: `tests/golden/test_vergleichs_mail_golden.py`, neues Orte-Kompakt-Golden, `test_3172_orte_sms_token_zeile.py`, `test_orte_kompakt_mail.py`, `test_3047_runde7_orte_kanaele.py`, Ratsche `test_profil_ampel_kette.py`, `test_2799_s7b1a_bezug.py`, `test_2799_s7b1b_bezug.py`. Staging: `email_spec_validator.py` (Orte-Mail DE/EN).

### Dependencies

Keine neuen. Import `ampel_mit_bezug, bezug_fuer` aus `app.ampel` in den drei Dateien.

### Open Questions

Keine (technischer Zuschnitt ohne sichtbare Änderung; PO-Auftrag 2026-12-01 gilt sinngemäß für S7b1c, s. S7b1b-Kontext).
