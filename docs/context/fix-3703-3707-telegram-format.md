# Context: fix-3703-3707-telegram-format

Paket aus zwei kleinen Telegram-Darstellungsfehlern (Epic #3047, Refs #3404), ein Durchlauf.

## Request Summary

- **#3703:** Englische Telegram-Trip-Nachricht zeigt den Hinweis „Amtliche Warnungen aktuell nicht abrufbar" auf Deutsch.
- **#3707:** Telegram-Orte-Nachricht zeigt `Temp max -0°C` (negative Null nach Rundung) und `Windrichtung 131 °` (Leerzeichen vor dem Gradzeichen, anders als `4°C`).

## Ursachen (belegt)

- `src/output/renderers/narrow.py:937` ruft `render_official_alerts_unavailable_plain(ascii_safe=False)` **ohne** `lang=lang`; Default `lang="de"` in `src/output/renderers/email/unavailable_hint.py:54`. Alle anderen Aufrufer (comparison.py, plain.py, compact.py) geben `lang` mit. `lang` ist im narrow-Renderer vorhanden.
- `src/output/metric_format.py:140` `text = f"{v:.{decimals}f}"` → `-0.3` wird `"-0"`. Keine Normalisierung der negativen Null.
- `src/output/metric_format.py:94` `_NO_SPACE_UNITS = ("°C", "%")` → Einheit `°` (wind_direction) bekommt ein Trennleerzeichen: `131 °`.

## Related Files

- `src/output/metric_format.py` — `format_value` (zentrale Formatierung, ~30 Aufrufer: comparison.py, narrow.py, compact_summary.py, email/helpers.py, email/compare_html.py, trip_command_processor.py).
- `src/output/renderers/narrow.py` — Telegram-Trip-Renderer.
- `src/output/renderers/comparison.py:84-93` — Orte-Formatierer über `format_value`.
- Weitere eigene Rundungsstellen mit `:.0f` und Temperatur (Kandidaten für -0): `email/outlook.py:252-253`, `email/compare_html.py:192`, `trip_command_processor.py:2127`, `comparison.py:95ff` (nicht Temperatur).

## Existing Patterns

- Kanal-Parität (ADR-0095): eine Formatierungsquelle für alle Kanäle. `#3431` hat die Klartext-Übersicht auf Katalogformate (`213 °`) gezogen — die Form mit Leerzeichen ist bisher in Mail **und** Telegram einheitlich.
- i18n: Nutzertexte nur über Katalog (`t(key, lang)`), ADR-0104.

## Dependencies / Dependents (Formatänderung `°` ohne Leerzeichen)

Eine zentrale Änderung in `format_value` betrifft alle Kanäle (Mail-HTML, Mail-Klartext, Telegram, Befehlsantworten). Abhängig davon:
- Mail-Validator `.claude/hooks/email_spec_validator.py:718` Regex `^\d+ °$` (Windrichtung).
- Tests mit `"NNN °"`: test_3047_runde7_orte_kanaele, test_3098_telegram_resolver, test_outlook_darstellungsform, test_validator_genau_eine_form, test_feat_3228_windrichtung_validatoren, test_compare_mail_overview_plausibility_coverage, test_adhoc_metrik_formatierung, test_compare_text_html_bausteine, test_compare_mail_metric_format_from_register, Golden `tests/fixtures/compare_mail_structure_golden.json`.

## Existing Specs

- Telegram-Format: `docs/reference/telegram_format.md`; Mail: `docs/reference/renderer_email_spec.md`; i18n: `docs/reference/i18n_konventionen.md`.

## Risks

- Zentrale Formatänderung verschiebt Mail-Inhalt → Renderer-Commit-Gate / Mail-Validatoren müssen mitgezogen werden.
- Nur Telegram zu ändern würde Kanal-Parität brechen (Mail `131 °`, Telegram `131°`) — daher zentral.
- -0: auch eigene Rundungsstellen außerhalb `format_value` prüfen.

## Analysis

**Type:** Bugfix (zwei Issues, ein Durchlauf).

### Befunde (bug-intake, bestätigt per Repro)
- `format_value('temperature', -0.3)` → `-0°C`; `format_value('wind_direction', 131)` → `131 °`.
- #3703: `narrow.py:937` einziger Hinweis-Aufruf ohne `lang`. **Gleiches Muster** `narrow.py:1097` `render_outlook_state_plain(outlook_state, outlook_horizon_days)` ohne `lang` (Funktion kennt `lang`, `outlook_state_hint.py:116`) → wird mitgezogen.
- Einfach-Darstellung der Windrichtung (Himmelsrichtung) nicht betroffen, nur Roh.
- Kein Parser in `src/` liest „NNN °" zurück. `_telegram_pruefung.py:45` akzeptiert beide Formen. `compact_compare.py:120` ASCII-Faltung: `213°` → `213` (vorher `213 ` + strip) — Kommentar anpassen, Verhalten gleich.
- Bestehendes -0-Muster: `email/helpers.py:1690-1692` (#3015), `compact_summary.py:339` — daran anlehnen.

### Variante (gewählt: C)
| Variante | Prod-LoC | Parität |
|---|---|---|
| A nur Telegram | ~15 | gebrochen (Mail ≠ Telegram) |
| B zentral `format_value` | ~6 | in format_value-Pfaden |
| **C = B + -0-Helfer an Nebenstellen** | ~25-30 | voll |

### Affected Files (Change Type)
- MODIFY `src/output/renderers/narrow.py` (:937, :1097 `lang=lang`)
- MODIFY `src/output/metric_format.py` (-0-Normalisierung, `"°"` in `_NO_SPACE_UNITS`, ggf. exportierter Helfer für Rundung ohne -0)
- MODIFY `src/services/trip_command_processor.py` (:2127, :2492-2493, :2645-2646)
- MODIFY `src/output/renderers/email/outlook.py` (:252-253), `src/output/renderers/email/compare_html.py` (:192)
- MODIFY Kommentare `comparison.py:82`, `email/compact_compare.py:120`
- MODIFY `.claude/hooks/email_spec_validator.py:718` Regex `^\d+°$` (+ Kommentar 675-676)
- MODIFY Tests/Fixtures mit „NNN °" (~22 Dateien, Golden `compare_mail_structure_golden.json`, TSV-Grid, `fixtures/renderer_nachzug_3156/*`, `einstellung_gleich_mail/*`); NICHT `tests/fixtures/slf/*` (Fremddaten).

### Draußen
`adapters/trip_result.py` (Legacy), `cli.py:118`, allgemeine Umstellung weiterer Formatierer.

### Scope/Risk
Prod ~30 LoC, Tests/Fixtures 80-150 Zeilen mechanisch. Risiko mittel: zentrale Formatierung wirkt auf Mail-HTML/Klartext, Telegram, Befehlsantworten; Hauptrisiko unvollständiges Fixture-Mitziehen (CI rot). Renderer-Commit-Gate + Mail-Validatoren müssen frisch grün sein.

### Reihenfolge
1. #3703 (`lang=lang` ×2) mit Tests am echten narrow-Renderer (EN). 2. RED #3707 (`format_value`, Nebenstellen). 3. Fix `metric_format`. 4. Nebenstellen. 5. Hook-Regex, Kommentare, Fixtures/Tests. 6. Restkontrolle grep `:.0f`/`:.1f` auf Temperatur.

### Open Questions
Keine — Soll-Form `131°` / `0°C` steht im Issue (PO).
