# Kontext: #2799 S7b2f – Aktivierung Nullgrad-/Schneefallgrenze relativ zur Höhe

Workflow `feat-2799-s7b2f-aktivierung`, Stand 2026-12-04, Basis `origin/main` @ `ff804b06c`.

## Request Summary

Letzter Teil der Lieferplan-Zeile S7b2 (Gesamt-Spec `docs/specs/modules/feat_2799_s7_ampel_weitere.md`, Teiltabelle Z. 166–176): `freezing_level` und `snowfall_limit` in `AMPEL_LESER` aufnehmen. Danach färben alle vier Kanäle beide Grenzen relativ zur höchsten Stelle der Etappe bzw. zur Ortshöhe; ohne Höhe Hinweis statt Farbe. Gesamt-ACs: AC-1, AC-9, AC-10, AC-11, AC-12, AC-23. Vorarbeit S7b2a–e ist live (byte-gleich), Analyse der Zeile: `docs/context/feat-2799-s7b2-aktivierung.md`.

## Messlauf (Schalter testweise umgelegt, 182 benannte Testdateien, Netz aus)

72 rot / 4057 grün; ohne Schalter 4129 grün, 0 rot. Volle Offline-Suite nicht gelaufen → in Phase 6/CI vollständig laufen lassen.

### Zusätzliche Code-Schalter (laut S7b2b-Spec Z. 88/176 Teil von S7b2f)
- `src/app/ampel.py` `AMPEL_LESER` (~Z. 339): beide Metriken. Ausblick (AC-12) braucht keinen weiteren Schalter: `faerbt_an("ausblick", …)` (`outlook.py:887`) liest `AMPEL_LESER`, Ausnahme leer.
- `src/output/renderers/email/helpers.py` `_PILL_CATALOG_ORDER`: `snowfall_limit` ergänzen (sonst keine Schneefallgrenzen-Pille in der Trip-Mail; Tests hatten es nur per monkeypatch).
- `.claude/hooks/_soll_aus_konfiguration.py` `_KACHEL_SCHLUESSEL`: `"snowfall_limit": ("snowfall_limit_bezug",)`.

### Echte Fehler, die die Aktivierung freilegt
1. **Orte-SMS-Vorschau:** `src/services/placements_view_service.py::_orte_sms_reihen` (~Z. 831) übergibt die Preset-Ampel ohne Ortshöhe → Vorschau `FZ2700*@9`, versendet `FZ+2700@9`, alle Reihen „passt nicht mehr“. Fix: `ampel_mit_bezug(ampel, bezug_fuer(ort.location))` wie `comparison.py:1209`. Rot: `test_placements_tabelle_endpoint.py::test_f002…[1]`, `::test_ac17_orte_sms_beispiel…[1]`.
2. **Telegram-Fuß „0°C-Grenze“** (`narrow.py` ~Z. 398) entfällt, wenn das Tagesfenster keine Stundenwerte, aber einen Tageswert hat (vorher Tageswert gezeigt). Rot: `test_telegram_footer_metric_gating::test_footer_complete_when_all_three_enabled`. In der Analyse klären: Regression oder Fixture-Artefakt.

### Goldens (nutzersichtbar → fachliche Freigabe `tests/golden/FREIGABE.json`, Werkzeug `tests/golden/freigabe.py`)
- `vergleichs_mail/ortsvergleich_3orte.{de,en}.{html,txt}`: „Nullgradgrenze: 2400 m“ → „+1826 m über Ortshöhe (2400 m)“ / EN „above location elevation“; Schneefallgrenze analog.
- `vergleichs_mail/ortsvergleich_3orte_kompakt.{de,en}.txt`: „FZ 2400 m“ → „FZ +1826 m ueber Ortshoehe (2400 m)“, auch im 3-Tage-Ausblick; Zeilen deutlich länger (Kompakt-Lesbarkeit prüfen).
- `amtliche_warnungen/vergleich_mit_warnungen.{de,en}.html`: Übersichtszelle wie oben.
- `scheduler_texte/texte.{de,en}.txt`: `SL2200` → `SL+1500`.
- `telegram_briefing` de/en Blase 2: „0°C-Grenze 2800 m“ → Hinweis „keine Höhe bekannt, nicht bewertet“ (Fixture ohne Bezug; Zeilenumbruch mitten im Hinweis).
- `sms/arlberg_winter_morning`, `text_report/stubaier-skitour-evening`: `SL1800` → `SL1800*` (Stern = ohne Bezug, absolut, unbewertet).
- Trip-Mail-Goldens `tests/golden/email/*`: unverändert.
- Nicht-Golden-Schnappschüsse `tests/fixtures/s7a1_ampel/*` (13 Dateien, mit Bezug): Pille „0°-Linie 2.300 m · Max 04:00“ → „0°-Linie +900 m über höchster Stelle (2300 m) · 04:00“, Ton blau→grün; SMS/Premium `FZ2300@4` → `FZ+900@4`; Telegram neue Zeile; Orte „+800 m über Ortshöhe (2300 m)“.
- Neu schreiben: `GOLDEN_S7A1_SCHREIBEN=1`, `GZ_GOLDEN_SCHREIBEN=de|en` (Scheduler), `PYTHONPATH=.:src uv run python tests/golden/test_orte_kompakt_golden.py`; übrige ohne Writer (Render-Helfer der Tests oder von Hand).
- **Reihenfolgeregel** (S7b2-Kontext Z. 90): Trip-Golden-Fixtures ohne `stage_stats`/`max_elevation_m` (telegram_briefing, sms, text_report; ebenso `test_issue_912::TestAC9…tausenderpunkt`, `test_trip_empty_metric_selection::…seven_target_metrics`) vorher mit Bezug versehen, ein Hinweis-Golden behalten.

### Übrige rote Tests nach Ursache
- **Byte-gleich-solange-inaktiv-Wächter** (in Aktiv-Zusicherungen umschreiben oder löschen): s7a1 `test_golden_ac22_trip…[allgemein|alpen-trekking]`, `…orte…`; s7b2a `test_ac10_rueckfall…`; s7b2b `test_ac6_inaktiv…`, `test_ac8_ohne_aktivierung…`×2; s7b2c `test_ac1_ohne_patch…`, `test_ac8_orte_kompakt…`×2, `test_ac9_marker_stern…`; s7b2d1 `test_inaktiv…`; s7b2d2 `test_inaktiv_html…`×2; s7b2e `…byte_gleich_vorher_nachher`×2, `test_stelle_ausblick_gate…`×2; s7a3b `test_ac9_orte_mail…`; `test_3373::test_ac6…`, `test_kuerzel_eindeutig::…t_umstellung`, `test_3645::test_klartext…`×2.
- **Ratschen:** s7a2 `test_ac10_validator_prueft_genau…`, `test_ac10_drift_ratsche…`, s7a3a `test_ac9_validator_nimmt…` (`_AMPEL_SPALTEN == faerbt_an("stundentabelle")` → `briefing_mail_validator.py:1174` beide Metriken; schaltet dort auch `_soll_bezug` scharf); s7a2 `test_ac9_stundentabelle_toenung…`, s7a1 `test_ratsche_stundentabelle_toenung…` (Fixture ohne Bezug); `test_3645::test_ratsche_ausnahme_ist_aktuell`×2 (AUSNAHMEN Z. 92–93 entfernen); `test_profil_ampel_durchreichen`×2.
- **Alte absolute Erwartungen:** `test_873::test_ac3…`, `test_sms_snow_symbols`×2 (#873-Invers-Filter auf SL entfällt aktiv, gewollt laut S7b2c-Spec Z. 98); Stern-Marker: `test_sms_extended_metric_tokens::test_ac5`, `test_s1c4b::test_fz_ohne…`, `test_channel_metric_matrix::test_ac15…[snowfall_limit]`; Soll ohne Ortshöhe: `test_compare_sms_kuerzel`×2, `test_compare_sms_gsm7_charset`; `test_3172` ac3/ac4; `test_3047_r8py`×2 (zweiter: Ausblick-/Kanal-Liste, ungeklärt); relative Zelle als Zahl geparst: `test_channel_metric_matrix::test_ac_s2_6`, `test_compare_extra_daily_metrics`×2, `test_compare_metric_parity`×2, `test_compare_mail_metric_format_from_register`×2.

### Validatoren
- `briefing_mail_validator._AMPEL_SPALTEN`: beide Metriken (Ratsche).
- `email_spec_validator` / `_ORTE_AMPEL`: keine Änderung nötig (relative Zeilen über `ORTE_RELATIV`); Orte-Stundenspalten werden getönt, vom Validator nicht geprüft (Lücke, ggf. Nebenbefund).

### Referenzdokumente, die falsch werden
- `docs/reference/renderer_email_spec.md` Z. 396, 499–500 („bis S7b2f byte-gleich“); S7b2d2-Abschnitt aus Entwurf (#2799-Kommentar 2026-12-03 22:20) und Ausblickzelle (Kommentar 2026-12-04 07:08: Schneefallgrenze ≤ 0 zeigt „0 m“, ungetönt).
- `docs/reference/mail_validators.md`: Entwurf vom 2026-12-03 22:20 einspielen.
- `docs/reference/telegram_format.md`: relativer Fuß, Hinweis, Ausblickzelle.
- `docs/reference/sms_format.md` Z. 283, 499, 594/598, 872: relative `FZ±N@h`/`SL±N`, Stern-Marker, #873-Filter entfällt.
- `docs/reference/premium_sms_format.md`: Marker und relative Form ergänzen.

## Existing Specs / Patterns
- Gesamt-Spec und Teil-Specs `feat_2799_s7b2{a,b,c,d1,d2,e}_*.md`; Vorbild einer Aktivierung: `feat_2799_s7a2_ampel_aktivierung.md` (+ Kontext `feat-2799-s7a2-aktivierung.md`).
- Bezug: `ampel_mit_bezug`, `bezug_fuer` (`src/app/ampel.py`), Marker `bezug_m`, Wächter in `schwellen_aus_ampel`.

## Risks
1. **Umfang:** Produktiv ~4 Dateien/~10 LoC, Validatoren 2/~5, ~25 Testdateien/150–250 LoC, ~25 Golden-/Schnappschussdateien, 5 Doku-Dateien/~80 LoC → über 5 Dateien/250 LoC. Teilung nötig, z. B. **f1** (byte-gleich: Orte-SMS-Vorschau-Fix, Fixture-Bezüge für Trip-Goldens, Telegram-Fuß-Klärung) und **f2** (Schalter, `_PILL_CATALOG_ORDER`, Validator, Goldens + Freigabe, Tests, Doku), ggf. Doku als f3.
2. **Kompakt-Lesbarkeit:** relative Langform in der Orte-Kompakt-Mail verlängert Zeilen stark („FZ +1826 m ueber Ortshoehe (2400 m)“) – Darstellungsentscheid (an Claude delegiert) in der Analyse treffen.
3. **Telegram-Fuß ohne Stundenwerte** möglicherweise Regression.
4. Volle Suite ungeprüft; Live-E2E: beide Validatoren gegen echte Staging-Mails (AC-23).

## Analysis

**Type:** Feature (Aktivierung) mit zwei freigelegten Fehlern. Strategische Bewertung (Plan-Agent, Code-Lektüre) 2026-12-04.

### Befunde zu den offenen Fragen
1. **Telegram-Fuß „0°C-Grenze“ = echte kleine Regression (S7b2c):** `narrow.py:346-347` setzt `rep_freeze` aus dem Tagesaggregat; aktiv greift der relative Zweig `narrow.py:398-405` → `_tg_bezug_teil` (`narrow.py:292-301`) liest nur Stundenwerte (`messwerte()`, `metric_format.py:449`) und gibt bei leerer Liste `None` → Teil fällt weg, Tageswert-Rückfall fehlt (Orte haben ihn laut S7b2d1 AC-9). Fix: `rep_freeze` durchreichen, bei leerer Stundenliste `[rep_freeze]` verwenden (nur `freezing_level`; `snowfall_limit` hat kein Aggregat). ~+6 LoC. Test `test_telegram_footer_metric_gating::test_footer_complete_when_all_three_enabled` braucht zusätzlich Bezug im Fixture (f2a).
2. **`test_3047_r8py_luecken::test_f1_altbestand_leer_jeder_kanal_folgt_editor`:** Kompakt-Ausblickzeile wird am Doppelleerzeichen zerlegt; die relative `0Line`-Zelle („+… m ueber …“) bricht den Testparser. Testproblem, kein Produktfehler → Assertion in f2a auf Zellenpräfix umstellen (im f2a-Lauf verifizieren).
3. **Orte-Kompakt-Langform bleibt** (entschieden in `feat_2799_s7b2d1_orte.md` Z. 28, 97, AC-3/AC-4 Z. 118-121, Risiko Z. 182-183). Lesbarkeit mit der Golden-Vorschau in f2b beim PO abfragen; Kurzform wäre neue Entscheidung.
4. **Fixture-Bezug:** Die Trip-Goldens (`tests/golden/test_telegram_briefing_golden.py`, `tests/golden/text_report/test_text_report_golden.py`) übergeben `ampel=AMPEL_ALLGEMEIN` direkt; Hebel ist `ampel_mit_bezug(AMPEL_ALLGEMEIN, <Höhe>)` im Test, nicht `stage_stats` (steuert nur Kennzahl-Kopf `plain.py:215`, `html.py:805`). Vor Aktivierung byte-gleich (Bezug wird nur hinter `faerbt_an` gelesen, `narrow.py:395-405`); Rest-Risiko #873-Invers-Filter auf SL → im f1-Lauf der Goldens prüfen. Hinweis-Golden bleibt: `tests/golden/sms` arlberg ohne Bezug (`SL1800*`).

### Varianten
| Variante | Prod.-Dateien | LoC | Bewertung |
|---|---|---|---|
| A alles in einem PR | ~8 | ~600+ | über Limit |
| B f1 / f2 / f3 | 2 / 4 / 0 | 85 / 400 / 80 | f2 zu groß |
| **C f1 / f2a+f2b (ein PR) / f3** | 2 / 4 / 0 | 85 / 160+220 / 80 | **empfohlen** |

Schalter, Test-Umschreiben und Goldens müssen in denselben PR (sonst `main` rot) → f2a (Schalter + Validator + Tests) und f2b (Goldens + `FREIGABE.json`) als Stapel auf einem Branch, gemeinsam gemergt; Goldens zählen nicht zum 5-Prod.-Dateien-Limit. Golden-Änderungen sind **fachlich** (`docs/reference/gates_und_ratschen.md:986-995`): Vorher/Nachher-Vorschau an den PO, Vermerk erst nach seinem Ja – im Auto-Modus nicht technisch freigebbar. Vorschau früh anfragen (Engpass).

### Entscheidung: dieser Workflow = **f1 (byte-gleich, keine sichtbare Änderung)**

| Datei | Change Type | LoC |
|---|---|---|
| `src/services/placements_view_service.py` | MODIFY `_orte_sms_reihen` (~Z. 831): `ampel_mit_bezug(ampel, bezug_fuer(ort.location))` wie `comparison.py:1209`, Imports | ~+5 |
| `src/output/renderers/narrow.py` | MODIFY Tageswert-Rückfall im relativen Fuß-Zweig (Z. 292-301, 398-405) | ~+6 |
| `tests/golden/test_telegram_briefing_golden.py` | MODIFY Ampel mit Bezug | ~+3 |
| `tests/golden/text_report/test_text_report_golden.py` | MODIFY Ampel mit Bezug | ~+3 |
| `tests/tdd/test_issue_912.py` (`…tausenderpunkt`), `tests/tdd/test_trip_empty_metric_selection.py` (`…seven_target_metrics`) | MODIFY Bezug ins Fixture | ~+6 |
| `tests/tdd/test_2799_s7b2f1_vorarbeit.py` | CREATE: Orte-SMS-Vorschau mit gepatchtem `AMPEL_LESER` zeigt `FZ+…@h` und passt zur versendeten SMS; Telegram-Fuß-Rückfall ohne Stundenwert zeigt relativen Tageswert; Goldens byte-gleich | ~+50 |

Summe 2 Prod.-Dateien, ~75-90 LoC, keine Golden-Änderung, keine PO-Freigabe von Goldens. Abdeckung: Vorbau für Gesamt-AC-1, AC-9, AC-23, AC-22 (byte-gleich).

**Folge:** f2 (Schalter `AMPEL_LESER`, `_PILL_CATALOG_ORDER`+`snowfall_limit`, `_KACHEL_SCHLUESSEL`, `briefing_mail_validator._AMPEL_SPALTEN`, ~25 Testdateien umschreiben laut Liste oben, Goldens + PO-Vorschau + `FREIGABE.json`), dann f3 (5 Referenzdokumente inkl. Entwürfe aus #2799-Kommentaren). Für f2/f3 je eigener Workflow unter #2799.

### Open Questions
Keine für f1 (rein technisch, unsichtbar). Für f2: PO-Vorschau der Goldens inkl. Lesbarkeit Orte-Kompakt.
