# Kontext: fix-3515-gewitter-roh-ampel (Issue #3515)

## Request Summary
Gewitter zeigt in der HTML-Mail bei **Roh** das Stufenwort (z. B. „mittel · CAPE, Blitzdichte · Hagel: ja“) statt des Ampelpunkts. Soll laut `feat_3122_was_steht_wo` Teil A Nr. 4 und #3260 T1: Gewitter in jeder HTML-Ausgabe der E-Mail-Stelle Ampelpunkt, in jedem Text das Stufenwort, in Roh und Einfach gleich. Betroffen: Trip-Etappen-Stundentabelle, Nachttabelle (Spalte „Thdr“), Orte-Vergleichstabelle (Zeile „Gewitter“).

## Ursache (am Code bestätigt, main 43431e244)
1. Katalog `src/app/metric_catalog.py:1230-1234`: `STELLEN_FORMEN["thunder"]["email"]["html"] = FormPaar("wort", "ampelpunkt")` – Roh = Wort. Falsche Katalog-Angabe.
2. Trip: `src/output/renderers/email/helpers.py:810-848` `fmt_val`, Zweig `key == "thunder"`: `if mode == "raw" or not html:` → Wort. Wählt die Form selbst statt über den Katalog (Verstoß ADR-0127 P2).
3. Orte-Übersicht: `src/output/renderers/email/compare_html.py:1009-1012` – `einfach_fn` nur, wenn `metric_formats[key]` gesetzt (Einfach); sonst `_fmt_thunder`-Wort (`:863-870`). `_friendly_overview_html` (`:808-812`) kann den Gewitterpunkt bereits (über `fmt_val`).

## Related Files
- `src/app/metric_catalog.py` (STELLEN_FORMEN, `form()`, `FormPaar.fuer`: unbekanntes fmt wie „symbol“ → raw-Form)
- `src/output/renderers/email/helpers.py` (`fmt_val`, `_thunder_band`, `_ampel_dot_css` mit Hagel-Doppelring)
- `src/output/renderers/email/html.py:617` (Aufruf `fmt_val` für Etappen- und Nachttabelle; Zelltönung `:677`)
- `src/output/renderers/email/plain.py:124,139` (Text: html=False → Wort bleibt)
- `src/output/renderers/email/compare_html.py` (Übersicht)
- `src/output/metric_format.py:423` `darstellung()` (eine Verarbeitung; Ampelpunkt ohne Hagel-Ring)

## Tests / Prüfcode, die Altes festschreiben
- `tests/tdd/test_feat_3260_tabelle_form_je_stelle.py:134,145` SOLL `("wort","ampelpunkt")` für trip/orte email html → `("ampelpunkt","ampelpunkt")`.
- `.claude/hooks/_soll_aus_konfiguration.py:252` `RENDERER_AUSNAHMEN` (2 Gewitter-Einträge) → leer.
- `tests/tdd/test_validator_genau_eine_form.py:106` `HOECHSTSTAND_AUSNAHMEN = 2` → 0; `test_ac10_soll_bleibt_bei_ausnahme_unveraendert` (:739) verlangt die Ausnahmen → umschreiben (Soll bleibt Ampelpunkt, keine Ausnahme mehr).
- Weitere Kandidaten, die Roh-HTML-Gewitterwort prüfen könnten: `test_thunder_output_invariance_new_signals.py`, `test_briefing_html_sprache.py`, `test_einstellung_gleich_mail_orte.py`, `test_compare_vertretungshinweis_renderer.py`.
- Ratsche `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`: darf nicht wachsen.

## Existing Patterns
- `darstellung()` / `metric_catalog.form()` als Formquelle (S1b); `_friendly_overview_html` für Orte-Einfachzellen.

## Dependencies / Dependents
- Mail-Validatoren erwarten bereits Ampelpunkt (Soll) und tolerieren über die Ausnahmen das Wort.
- Renderer-Commit-Gate: Modus-Matrix-Test muss frisch grün sein.

## Risks
- Roh-HTML verliert den Signal-Zusatz („CAPE, Blitzdichte“) und den Hagel-Text; Hagel bleibt als Doppelring am Punkt, Klartext behält beides. Laut Soll-Tabelle gewollt (gleich in Roh und Einfach).
- Konflikt mit Mac-Sitzung #2799 (Katalog): nur ein Eintrag in `STELLEN_FORMEN["thunder"]`; vor PR auf origin/main rebasen.

## Analysis

**Type:** Bugfix (Renderer folgt der freigegebenen Tabelle nicht).

**Affected Files (Change Type):**
- `src/app/metric_catalog.py` MODIFY – `STELLEN_FORMEN["thunder"]["email"]["html"]` → `FormPaar("ampelpunkt", "ampelpunkt")`.
- `src/output/renderers/email/helpers.py` MODIFY – `fmt_val` Gewitter-Zweig: Form aus `metric_catalog.form("thunder", "email", "html"|"text", mode)` statt `mode == "raw" or not html`. Netto weniger Formwahl im Renderer (Ratsche darf nur sinken).
- `src/output/renderers/email/compare_html.py` MODIFY – Übersicht: `einfach_fn` auch dann, wenn der Katalog für die Metrik bei Roh in der HTML-Mail einen Ampelpunkt verlangt (Formfrage an den Katalog, keine Metrik-ID-Verzweigung).
- `.claude/hooks/_soll_aus_konfiguration.py` MODIFY – `RENDERER_AUSNAHMEN` leer.
- Tests MODIFY: `test_feat_3260_tabelle_form_je_stelle.py` (SOLL), `test_validator_genau_eine_form.py` (Höchststand 0, AC-10-Test umschreiben), dazu jede Bestandsprüfung, die das Roh-HTML-Wort festschreibt (Kandidaten: `test_thunder_origin_trip_hour_table.py`, `test_thunder_origin_compare.py`, `test_hail_compare_fmt_thunder_and_hour_table.py`, `test_compare_mail_metric_format_from_register.py`, `test_vergleichs_mail_zweisprachig.py`, `test_2784_skalenwoerter_lang.py`, `test_friendly_format_email_and_alerts.py`). `_fmt_thunder` selbst bleibt (Klartext, Stundenverlauf).

**Scope/Risk:** ~5 Produkt-/Prüfdateien, ≤60 LoC Produkt; Risiko mittel (Mail-Renderer Trip+Orte), Verhalten nur für Roh-HTML-Gewitter.

**Technical Approach:** Katalog korrigieren, beide Renderer fragen die Form beim Katalog ab (ADR-0127 P1/P2). Ampelpunkt mit Hagel-Doppelring über den bestehenden `_ampel_dot_css(band, hail=…)`; Zelltönung unverändert. Klartext/Telegram/Stundenverlauf/Ausblick unverändert (Wort).

**Dependencies:** Mail-Validatoren erwarten bereits den Punkt; Ausnahmen fallen weg. Modus-Matrix-Test vor Renderer-Commit grün.

**Open Questions:** keine – Soll durch PO-Freigabe gedeckt (feat_3122 Teil A Nr. 4, #3260 T1). Wegfall des Signal-/Hagel-Textzusatzes in Roh-HTML ist Folge der Tabelle (Einfach zeigt ihn heute schon nicht); Hagel bleibt als Doppelring.

## Befunde aus TDD RED (Bau-Sitzung, 30.11.)

- **Alarm-Mail bleibt unverändert.** `src/output/renderers/alert/hours.py:format_cell` nutzt dieselbe Zelle (`fmt_val`). Die freigegebene Tabelle `feat_3122_was_steht_wo` (Zeile 34) sagt: „Alarme steuert die Tabelle nicht (ADR-0124 Nr. 11)“. Der Fix darf die Alarm-HTML-Gewitterzeile nicht ändern, `tests/tdd/test_2784_skalenwoerter_lang.py` bleibt unverändert grün.
- **Orte-Stundentabelle bleibt Wort** (Stelle `hourly`): `tests/tdd/test_hail_compare_fmt_thunder_and_hour_table.py:148` bleibt unverändert grün.
- **Bestandstests, die das Roh-HTML-Wort der Briefing-/Vergleichstabelle festschreiben** und nach dem Fix auf das neue Soll umgestellt werden: `tests/unit/test_briefing_html_sprache.py:108`, `tests/tdd/test_einstellung_gleich_mail_orte.py:941` (Golden), `tests/tdd/test_thunder_origin_trip_hour_table.py:460`, `tests/tdd/test_thunder_origin_compare.py` (132–312, Herkunft weiter im Text prüfen), `tests/unit/test_compare_mail_metric_format_from_register.py:345`, `tests/test_vergleichs_mail_zweisprachig.py:302,320`.
- Ampelpunkt-Merkmal in Tests: `border-radius:50%;background:`; Hagel-Doppelring `0 0 0 6px`.
