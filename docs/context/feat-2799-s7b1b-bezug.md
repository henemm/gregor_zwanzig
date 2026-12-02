# Kontext: #2799 Teil S7b1b — bezugsbereinigte Ampel an Trip-Mail Klartext/Kompakt und alle Orte-Renderer (noch nicht aktiv)

## Request Summary

Zweiter Teil der Lieferplan-Zeile S7b1 (Gesamt-Spec `docs/specs/modules/feat_2799_s7_ampel_weitere.md`, „Nachtrag Teil S7b1“, Tabelle Zeile S7b1b). S7b1a ist live (PR #3669, `ampel_mit_bezug`, `bezug_fuer`, Trip-Briefing reicht die bezugsbereinigte Ampel an Stundenzeilen, SMS/Premium-SMS, Telegram, Mail-HTML).

S7b1b liefert:
- **Trip:** Mail-Klartext (`email/plain.py`) und Kompakt-Mail (`email/compact.py`) übernehmen die bezugsbereinigte Ampel statt selbst `resolve_ampel(dc)` aufzulösen.
- **Orte:** je Ort `ampel_mit_bezug(basis, bezug_fuer(loc_result.location))` in Klartext, Telegram, SMS (= Premium-SMS), Kompakt-Mail und den Ortsabschnitten der HTML-Mail.
- **Keine sichtbare Änderung:** Nullgrad-/Schneefallgrenze stehen weiter NICHT in `AMPEL_LESER`; Nachweis AC-22 (alle Ausgaben byte-gleich). Keine neue PO-Freigabe (Gesamt-Spec deckt S7b1, PO-Auftrag 2026-12-01).

## Related Files

**Funktionen aus S7b1a (`src/app/ampel.py`)**
- `:234` `AMPEL_RELATIV = ("freezing_level", "snowfall_limit")`
- `:237` `ampel_mit_bezug(ampel, bezug_m)` — tiefe Kopie; `None` entfernt beide Metriken; 0 gültig.
- `:263` `bezug_fuer(quelle)` — Mapping (`max_elevation_m`), Etappe (`highest_waypoint`), Ort (`elevation_m`).

**Trip-Mail (Klartext/Kompakt)**
- `src/output/renderers/email/__init__.py:37-48` `render_email` / `render_email_mit_ampel`: die Ampel geht heute NUR an den HTML-Teil (`partial(render_html_mit_ampel, ampel=ampel)`); `_render_email` ruft `render_compact` (`:134`, bei `email_format == "compact"`) und `render_plain` (`:205`) ohne Ampel. Signatur-Spiegel `:244-252` (`_ZIEL`, `_PARAMS`).
- `src/output/renderers/email/plain.py:194` `ampel = resolve_ampel(dc)` → Weitergabe an Tabellen (`:259`, `:311`, `:337`, `:384`); `render_plain(**_ignored)` schluckt unbekannte Argumente (Falle wie bei `render_html` in S7b1a).
- `src/output/renderers/email/compact.py:225` `ampel = resolve_ampel(dc)` → Pillen (`:231`), Trend-Tokens (`:282`, `:290`).
- Aufrufer: nur `trip_report.py:256` (`render_email_mit_ampel(..., ampel=_ampel)`).

**Orte-Renderer (je Kanal eine Auflösung aus dem Preset, heute EINE Ampel für alle Orte)**
- `src/output/renderers/comparison.py:225` Klartext-Mail (`render_comparison_text`): Ortsschleife `:344ff`, Ampel an `_build_location_outlook_rows` (`:354`), `hour_cell_texts` (`:397`), `render_outlook_plain` (`:410`).
- `comparison.py:831` Telegram (`render_compare_telegram`): Ampel im Tupel `outlook=(enabled, metrics, formats, ampel)` an `_telegram_location_block` je Ort (`:888`, `:969-979`); `ampel is None` ohne Preset.
- `comparison.py:1166` SMS = Premium-SMS (`render_compare_sms`) → `_render_compare_sms_body(ampel=…)` → `_sms_location_variants(loc, …, ampel=ampel)` je Ort (`:1201-1204`).
- `src/output/renderers/email/compact_compare.py:222` Kompakt-Mail: Ortsschleife `:233-238`, Ampel nur an `_ausblickzeile`.
- `src/output/renderers/email/compare_html.py:1962` HTML-Mail: Übersichtstabelle (`:1999`, Zeilen = Metriken, Spalten = Orte, `sev` über `build_cv2_metrics(ampel)` vorgebunden) und Ortsabschnitte `_per_location(loc, i)` (`:2023-2038`: `_render_location_section(…, ampel=)`, `_render_location_outlook(…, ampel=)`). Kopf nutzt `ampel["template"]` (`:1972`, bleibt unberührt, `ampel_mit_bezug` lässt `template` gleich).

**Bezugsquelle Orte:** `src/app/user.py:60` `SavedLocation.elevation_m: int` = `LocationResult.location`.

## Existing Patterns

- S7b1a: eine Auflösung am Einstieg, Weitergabe per Parameter; Einstiege `*_mit_ampel` mit Pflicht-`ampel`, alter Einstieg löst selbst auf (Ratsche F002); Signatur-Spiegel über `inspect.signature` (`email/__init__.py`, `html.py:1655`, `narrow.py:1082`).
- `compare_html._mit_ampel` / `build_hour_metrics(ampel=…)` / `build_cv2_metrics(ampel=…)`: Farbe je Rendern neu gebunden — Ortsabschnitte können je Ort eine eigene Ampel binden.
- Golden byte-gleich: `tests/tdd/test_2799_s7a1_ampel_ableitung.py` mit `tests/fixtures/s7a1_ampel/` (Trip `allgemein`/`alpen-trekking`: Mail HTML/Klartext, Telegram, SMS, Premium-SMS; Orte: Mail HTML/Klartext, Telegram, SMS), `tests/tdd/test_3237_golden_vier_kanaele.py`. Kompakt-Mail (Trip und Orte) ist in diesen Goldens NICHT abgedeckt → Analyse klärt Nachweis.
- Durchreichungs-Nachweis S7b1a: `tests/tdd/test_2799_s7b1a_bezug.py` (Laufzeit-Patch `app.ampel.AMPEL_LESER`, dann Farbe/Marker beobachten).

## Dependencies

- Upstream: `resolve_ampel`, `ampel_mit_bezug`, `bezug_fuer` (S7b1a, live).
- Downstream: S7b2 (Aktivierung, Anzeigewert „m über höchster Stelle“, Hinweis „keine Höhe“, Übersichtstabelle Orte je Spalte, SMS-Verhaltenstest aus Nebenbefund F001), S7c1 (Alarm mit Bezug).

## Existing Specs

- Gesamt-Spec `docs/specs/modules/feat_2799_s7_ampel_weitere.md` (Nachtrag S7b1 Z. 150-161, AC-22 Z. 238).
- Teil-Spec S7b1a `docs/specs/modules/feat_2799_s7b1a_bezug.md` (Muster für die Teil-Spec `feat_2799_s7b1b_bezug.md`).
- Vorgänger-Kontext `docs/context/feat-2799-s7b1-bezug.md` (Aufteilungsentscheidung D, PO-Auftrag).

## Risks

- **Datei-Limit (≤ 5 Produktivdateien):** Der Nachtrag nennt fünf Dateien, aber damit Klartext und Kompakt der Trip-Mail die Ampel erhalten, muss auch `email/__init__.py` (`_render_email` → `render_plain`/`render_compact`) die Ampel weitergeben → **sechs Dateien**. Analyse muss entscheiden (z. B. Renderer-Einsetzen wie beim HTML-Teil über `partial` nur in `__init__.py`, oder weitere Teilung Trip/Orte).
- **`**_ignored`-Falle:** `render_plain` (und ggf. `render_compact`) schlucken unbekannte Argumente — ein vergessener Parameter bleibt still wirkungslos; Test muss Wirkung beobachten, nicht nur Aufruf.
- **Orte-Übersichtstabelle:** bleibt in S7b1b bei der Preset-Ampel (je Spalte erst S7b2); nur Ortsabschnitte je Ort bezugsbereinigt. Kopfzeile `ampel["template"]` unverändert.
- **Telegram ohne Preset:** `ampel is None` → `ampel_mit_bezug` darf nicht auf `None` gerufen werden.
- **Ort auf Meereshöhe** (`elevation_m = 0`) ist gültiger Bezug; Orte mit Fehler (`loc_result.error`) überspringen ohnehin.
- **Byte-Gleichheit:** Alles, was über `ampel["metrics"]` iteriert, sähe ohne Bezug entfernte Metriken nicht; im Orte-Briefing-Pfad prüfen (bisher nur `ampel_alarm.py:108`, Alarmpfad).
- **Mail-Validatoren:** Trip-Mail (`briefing_mail_validator.py`) und Orte-Mail (`email_spec_validator.py`) im Umfang; Renderer-Commit-Gate beachten.

## Analysis

**Type:** Feature (Vorbau, keine sichtbare Änderung)

**Befund Datei-Limit:** Die Trip-Mail braucht neben `plain.py`/`compact.py` zwingend auch `email/__init__.py` (`_render_email` ruft `render_compact` `:134` und `render_plain` `:205` ohne Ampel; einzige Aufrufkette `trip_report.py:256`). Zusammen mit den drei Orte-Dateien wären es sechs Produktivdateien (> 5).

| Variante | Prod.-Dateien | LoC ca. | Bewertung |
|---|---|---|---|
| A eine Scheibe | 6 | 65 | verletzt Limit |
| **B Teilung Trip / Orte** | 3 + 3 | 16 + 35 | regelkonform, je Teil byte-gleich, Muster S7b1a |
| C `partial` in `__init__` | — | — | unmöglich, plain/compact brauchen trotzdem `ampel` |
| D Selbstableitung aus `stage_stats` in plain/compact | 2 | 8 | doppelte Auflösung, Drift-Risiko, weicht vom Muster ab |

**Entscheidung (Tech Lead): Variante B.**
- **S7b1b (dieser Workflow `feat-2799-s7b1b-bezug`)** = Trip-Mail Klartext und Kompakt: `src/output/renderers/email/__init__.py` (MODIFY), `email/plain.py` (MODIFY), `email/compact.py` (MODIFY).
- **S7b1c (Folge-Workflow, direkt danach bis Prod)** = Orte: `comparison.py` (Klartext, Telegram, SMS = Premium-SMS), `email/compact_compare.py`, `email/compare_html.py` (nur Ortsabschnitte `_per_location`; Übersichtstabelle und Kopf bleiben bei der Preset-Ampel bis S7b2). Vorab Orte-Kompakt-Golden aus heutigem Code (heute nicht byte-abgedeckt, nur `tests/tdd/test_orte_kompakt_mail.py` Zeilen/Header). Telegram ohne Preset: `ampel is None` → `None` durchreichen, `ampel_mit_bezug` nicht rufen.
- Lieferplan-Nachtrag S7b1 in der Gesamt-Spec um die Dreiteilung S7b1a/b/c ergänzen.

**Technical Approach S7b1b (Muster S7b1a, Ratsche F002):**
- `plain.py` / `compact.py`: neuer Einstieg `render_plain_mit_ampel` / `render_compact_mit_ampel` mit Pflicht-`ampel`; bisheriger Einstieg `render_plain`/`render_compact` löst weiter `resolve_ampel(dc)` auf und ruft den `_mit_ampel`-Einstieg (Signatur-Spiegel wie `html.py:1655`). Grund: `**_ignored` (`plain.py:181`, `compact.py:151`) würde ein optionales, vergessenes `ampel=` still schlucken.
- `email/__init__.py`: `_render_email` bekommt neben `html_renderer` auch `plain_renderer`/`compact_renderer` (Default die bisherigen Einstiege); `render_email_mit_ampel` setzt alle drei per `partial(..._mit_ampel, ampel=ampel)`; Signatur-Spiegel `:244-252` filtert die Renderer-Parameter heraus.
- Scope: 3 Produktivdateien, ca. 20-30 LoC; Risiko niedrig (keine Wirkung, solange `freezing_level`/`snowfall_limit` nicht in `AMPEL_LESER`; im Pfad keine Iteration über `ampel["metrics"]`).

**Tests:**
- RED (Wirkung, Muster `tests/tdd/test_2799_s7b1a_bezug.py`): Laufzeit-Patch `app.ampel.AMPEL_LESER` um `freezing_level`; über `format_email` mit `stage_stats.max_elevation_m = 2400` vs. ohne Höhe muss sich die Stufe im Klartext (Stundenzeile) und in der Kompakt-Mail (Pille/Trend-Token) unterscheiden bzw. bezugsbereinigt sein; Einstiege `render_plain_mit_ampel`/`render_compact_mit_ampel` existieren mit Pflicht-`ampel` (TypeError ohne).
- GREEN byte-gleich: `tests/tdd/test_2799_s7a1_ampel_ableitung.py` (Trip-Klartext), `tests/golden/email/test_email_compact_golden.py` (Trip-Kompakt DE/EN), `tests/tdd/test_3237_golden_vier_kanaele.py`, `tests/tdd/test_2799_s7b1a_bezug.py`, Ratsche `test_profil_ampel_kette.py`; Validator `briefing_mail_validator.py` gegen Staging.

**Dependencies:** keine neuen. **Open Questions:** keine (technischer Zuschnitt, keine sichtbare Änderung, Gesamt-Spec deckt S7b1; PO-Auftrag 2026-12-01 gilt sinngemäß für S7b1c).
