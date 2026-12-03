# Kontext: #2799 S7b2d1 — Orte Klartext, Telegram, SMS/Premium-SMS, Kompakt: Nullgrad-/Schneefallgrenze relativ zur Ortshöhe

Workflow `feat-2799-s7b2d1-orte` · Epic #2791 · Gesamt-Spec `docs/specs/modules/feat_2799_s7_ampel_weitere.md` (freigegeben, E2, Nachtrag Teil S7b2 mit Teiltabelle und Entscheiden 1–4) · Vorgänger S7b2a/b/c live (S7b2c: PR #3748).

## Request Summary

Lieferplan-Teil S7b2d1 (Teiltabelle Gesamt-Spec Z. 173): Die Orte-Kanäle außer HTML werden Verbraucher von Marker `bezug_m`, `bezug_rel_sms`, `fmt_bezug_wert(…, "ort", …)` und `fmt_bezug_hinweis` (S7b2a). Gesamt-AC-9 (Ort ohne Höhe: ungefärbt, Hinweis in allen Kanälen, keine falsche Farbe) und der Orte-Teil von AC-10 („über Ortshöhe“). Bis S7b2f byte-gleich (Gesamt-AC-22), Wirkungstests patchen `app.ampel.AMPEL_LESER`.

## Related Files

- `src/output/renderers/comparison.py`
  - Klartext-Übersicht der Orte-Mail: Schleife Z. ~285–301, `_fmt_overview_cell` (622) ohne Ampel; `ampel_ort` je Ort entsteht erst Z. 358 (Stunden/Ausblick) → für die Übersicht vorziehen.
  - Telegram: `render_compare_telegram` reicht `ampel_mit_bezug(...)` im Tupel `outlook` an `_telegram_location_block` (856); Zellen über `_plain_metric_cell` (701, nutzt `ampel` bisher nur für `@h`).
  - SMS: `_render_compare_sms_body` (1235) reicht `ampel_mit_bezug` je Ort an `orte_sms`.
  - `_ampel_stunde` (673): `@h` über `ampel_seite` — mit bereinigter Ampel automatisch richtig.
- `src/output/renderers/orte_sms.py`: `orte_forecast` (≈160) baut `DailyForecast` ohne `snowfall_limit_hourly` (Feld seit S7b2c im DTO, Trip füllt es in `sms_trip.py:477`). `FZ` aus `freezing_level_hourly` (Tiefst je Stunde) wirkt über `builder._bezug_wert` schon automatisch; `SL` fällt ohne Stundenreihe auf den Tageswert (Aggregat MIN) zurück.
- `src/output/renderers/email/compact_compare.py`: `_ortszeile` (90–123) formatiert über `_fmt_overview_cell` ohne Ampel; `ampel_ort` entsteht nur für den Ausblick (238).
- Formatierer: `email/helpers.fmt_bezug_wert` 2289, `fmt_bezug_hinweis` 2298; Katalog `geteilt.bezug.{ueber,unter}_ortshoehe`, `keine_hoehe` (DE/EN vorhanden).
- Ampel: `app/ampel.py` `ampel_mit_bezug`, `bezug_fuer` (Ort: `elevation_m`), `faerbt_an("orte_uebersicht"|"sms"|"telegram_stunde", …)`, `ampel_schaerfe`, `schlimmster_index`.
- Werte: `compare_html._metric_value` (Aggregate: `freezing_level_m` = AVG, `snowfall_limit_m` = MIN, `weather_metrics.py:919/938`); `metric_format.messwerte` (fehlende und bei `NULL_KEIN_WERT` Werte ≤ 0 fallen weg).
- Trip-Vorbild: `helpers._pille_bezug` 1799 (schärfster Wert nach Ampel, gerundeter Bezug), `builder._bezug_wert`/`_sl_bezug` (S7b2c).

## Existing Patterns

- Aktivierungsbedingung je Stelle: `faerbt_an(stelle, metric)` UND Ampel vorhanden; mit `"bezug_m" in ampel` relativ, sonst Hinweis (Mail/Telegram) bzw. `*` (SMS).
- Tests: `tests/tdd/test_2799_s7b2c_telegram_sms.py`, `test_2799_s7b2b_tripmail.py` (Muster `monkeypatch.setattr(app.ampel, "AMPEL_LESER", … | RELATIV)`), Orte-Goldens `tests/golden/test_orte_kompakt_golden.py`, `vergleichs_mail/*`, Orte-SMS-Goldens.

## Dependencies / Dependents

- Abhängig: S7b2a (Formatierer, Marker), S7b1c (Ampel je Ort), S7b2c (`snowfall_limit_hourly`, `*`-Marker im Builder).
- Abhängige: S7b2d2 (Orte HTML + `email_spec_validator.py`) muss dieselbe Wertquelle für die Übersicht nutzen (siehe Analysis Punkt 2); S7b2f (Aktivierung, Goldens, Doku).

## Risks

1. Wertquelle Übersicht: heute AVG (Nullgrad) bzw. MIN (Schneefall); SMS nutzt den schärfsten Stundenwert → bei Aktivierung unterschiedliche Stufe je Kanal (ADR-0095).
2. Kompakt ist reines ASCII (`_ascii`): U+2212 und Umlaute werden gefaltet; Zeilenlänge im Byte-Budget.
3. Orte ohne Preset (Telegram ohne `preset`) haben keine Ampel → nicht aktiv, Bestand.
4. Byte-Gleichheit aller Orte-Goldens im inaktiven Zustand.

## Analysis

**Type:** Feature-Teil (freigegebene Gesamt-Spec, Teil S7b2d1). Score 2 (Scope mittel, Blast Radius mittel, Unsicherheit niedrig: Muster aus S7b2b/c).

### Technical Approach (verbindlich für die Teil-Spec)

1. **Aktiv** heißt: Ampel vorhanden UND `faerbt_an("orte_uebersicht", metric)` (Klartext, Telegram, Kompakt) bzw. `faerbt_an("sms", metric)` (SMS, im Builder schon so).
2. **Wertquelle (Tech-Lead-Entscheid):** aktiv mit Bezug zeigt die Übersicht den **schärfsten Stundenwert** des Ortstages nach Ampel (`messwerte` + `schlimmster_index`/`ampel_schaerfe`, gerundeter Bezug), wie die Trip-Pille und die Orte-SMS. Grund: gleiche Stufe in allen Orte-Kanälen (ADR-0095); das Tagesmittel der Nullgradgrenze kann gelb verdecken, was die SMS als orange meldet. Ohne Stundenwerte Rückfall auf das Aggregat `_metric_value`. S7b2d2 übernimmt dieselbe Funktion für HTML-Übersicht und Validator. Ein gemeinsamer Helfer in `comparison.py` (z. B. `_bezug_zelle(loc_result, metric_id, ampel, lang)`) liefert Text für Klartext, Telegram und Kompakt (kein Pendant je Kanal).
3. **Text:** Klartext und Telegram `fmt_bezug_wert(wert, round(bezug_m), "ort", lang)` → „+250 m über Ortshöhe (2650 m)“ / „+250 m above location elevation (2650 m)“, Minus U+2212. Kompakt: derselbe Text über `_ascii` gefaltet. Ohne Bezug: `fmt_bezug_hinweis(lang)` in der Zelle („keine Höhe bekannt, nicht bewertet“), Kompakt gefaltet. Telegram-`@h` bleibt über `_ampel_stunde` (nur Einfach).
4. **SMS/Premium-SMS:** `orte_forecast` füllt `snowfall_limit_hourly` aus `messwerte("snowfall_limit", hourly_data)` je Ortszeit-Stunde (Tiefstwert je Stunde, wie Trip `_dedup_by_hour_min`), damit `SL` den schärfsten Stundenwert nimmt (Parität zu Trip und zur Übersicht). `FZ` wirkt bereits; Ort ohne Höhe → `FZ2650*@14`, `SL2280*` über den Builder. Inaktiv: Feld wird vom Builder nicht gelesen → byte-gleich (Builder liest `snowfall_limit_hourly` nur in `_sl_bezug`, also nur aktiv).
5. **Inaktiv** (Stand bis S7b2f): alle Ausgaben byte-gleich, Goldens unverändert.
6. Dateien: `comparison.py`, `orte_sms.py`, `compact_compare.py` (3 Produktivdateien, ca. 80–120 LoC), neue Testdatei `tests/tdd/test_2799_s7b2d1_orte.py`.

### Strategische Bewertung (Plan/Sonnet, 2026-12-03) — Variante B, gehärtet

| Variante | Dateien | LoC | byte-gleich inaktiv | Kanal-Parität |
|---|---|---|---|---|
| A Aggregat bleibt, nur Format relativ | 3 | ~60 | ja | nein (Stufe weicht von SMS ab, ADR-0095) |
| **B schärfster Stundenwert, ein Helfer** | 3 + Test | ~90–110 | ja | ja |
| C eigenes Modul | 4 + Test | ~150 | ja | ja, ohne Mehrwert |

Härtungen (verbindlich):
- **SL-Reihe eigenständig:** `snowfall_limit_hourly` NICHT über `_PROBEN_TIEFST` (sonst Werte ≤ 0 als Messwert und `?`-Verhalten über `_STUNDENFELD` verändert), sondern eigene Zeile in `_stundenreihen` mit `nur_positiv=True, tiefst=True`. Inaktiv wirkungslos (nur `builder._sl_bezug` hinter `faerbt_an` liest es, `builder.py:422/424/445`).
- **Helfer liefert Text UND Stufe aus demselben `schlimmster_index`-Treffer** (Text und Farbe laufen nie auseinander); liegt in `comparison.py`, ohne Import von `compare_html` (Zirkelbezug).
- **Rückfall ohne Stundenwerte:** Übersicht zeigt relativ zum Aggregat (`_metric_value`); SMS zeigt dann wie bisher kein `FZ`-Wert. Kleine Inkonsistenz, in der Teil-Spec als Known Limitation festgeschrieben.
- **Kompakt:** `_ascii` faltet Umlaute (ue/oe) und U+2212 → `-`; Test prüft `-120`, `ueber Ortshoehe`. Byte-Budget-Test mit Maximalbelegung (Zelle wächst ~6 → ~31 Zeichen; Kürzung wirft früher Orte weg, erst nach S7b2f sichtbar).
- **Telegram ohne Preset:** `ampel is None` → nicht aktiv, Bestand; testen.
- **Folge für S7b2d2:** HTML-Übersicht färbt über `sev(v)` mit Aggregat (`compare_html.py:121-145`, Zeile `freezing_level` ohne `sev` `:363-365`) → d2 braucht Sonderzweig, der Text und Ton aus demselben Helfer holt (nicht nur `sev` ergänzen).

Reihenfolge in d1: Helfer + Unit-Test → Klartext (`ampel_ort` vorziehen) → Telegram (`_plain_metric_cell`) → Kompakt (`ampel_ort` an `_ortszeile`) → SMS (`snowfall_limit_hourly`) → Golden-Lauf inaktiv.

### Open Questions

Keine für den PO (Formatdetails delegiert, von der Gesamt-Spec gedeckt).

## Nachtrag nach Rebase auf #3710 (Telegram-Orte je Ort eine Nachricht, ADR-0134)

- `render_compare_telegram` liefert jetzt `list[str]` (Kopf + je Ort eine Nachricht); `_telegram_location_block` heißt `_telegram_ort_nachricht`.
- Wertzeilen: `_telegram_wertzeilen(loc_result, dedup_ids, lang, metric_formats, *, ampel)` ruft `_plain_metric_cell`, Zeile über `telegram_blocks.wert_zeile(zelle, stufe, symbol=…)`.
- Ampelpunkt je Zeile aus `_telegram_stufe(...)` (Tageswert über `build_cv2_metrics`). Aktiv mit Bezug muss der Punkt aus derselben `_bezug_zelle`-Stufe kommen (Text und Stufe aus demselben Treffer); Hinweiszeile ohne Höhe ohne Punkt.
- `@h` der Spec (AC-2) erscheint in Telegram jetzt als „ · 14 Uhr“; für Nullgrad-/Schneefallgrenze ohne Wirkung (nicht in `STUNDEN_MARKE`).
- Spec-Funktionsnamen sind Orientierung; maßgeblich sind ACs und Tests.
