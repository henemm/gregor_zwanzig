# Kontext: #2799 S7b2 — Aktivierung Nullgrad-/Schneefallgrenze relativ zur Höhe

Workflow `feat-2799-s7b2-aktivierung` · Epic #2791 · Gesamt-Spec `docs/specs/modules/feat_2799_s7_ampel_weitere.md` (freigegeben 2026-11-28, PO-Entscheide E1/E2) · Vorgänger S7b1a/b/c live (PR #3669, #3694, #3722).

## Request Summary

Lieferplan-Zeile S7b2: `freezing_level` und `snowfall_limit` in `AMPEL_LESER` aufnehmen, damit alle vier Kanäle (Mail HTML/Klartext/Kompakt, Telegram, SMS, Premium-SMS) sie für Trip und Orte färben, bewertet relativ zur höchsten Stelle der Etappe bzw. zur Ortshöhe. Dazu Anzeigewert nach E2, Hinweis ohne Höhe, Validatoren. ACs der Gesamt-Spec: AC-1, AC-9, AC-10, AC-11, AC-12, AC-23 (Gesamt-Spec Z. 176–242).

- **E2 (PO, 2026-11-28):** Mail/Telegram relativ als Hauptwert, absolut in Klammern: „+250 m über höchster Stelle (2650 m)“ / „über Ortshöhe“, „−120 m unter …“; EN „above highest point“, „above location elevation“, „below …“. SMS/Premium-SMS `FZ+250`, `SL-120`, `FZ+0`; ohne Bezug absoluter Wert neutral wie bisher.
- **Ohne Bezugshöhe:** „keine Höhe bekannt, nicht bewertet“ / „no elevation known, not rated“, ungefärbt, alle vier Kanäle.
- Offene LOW-Hinweise aus S7b1a/S7b1c für S7b2: SMS-Verhaltenstest mit Bezugshöhe (Trip); Telegram-Wirkung am Ergebnis statt am Eingang `_telegram_location_block`; AC-6 n/a-Ort in HTML/Klartext direkt prüfen.

## Related Files (Kartierung 2026-12-02)

**Kern `src/app/ampel.py`:** `AMPEL_RELATIV` 234, `ampel_mit_bezug` 237-256 (ohne Bezug: beide Metriken entfernt), `bezug_fuer` 263-270, `AMPEL_LESER` 331-341, `hat_ampel` 350, `AMPEL_BESTANDSAUSNAHMEN` 359-367, `faerbt_an` 370, `schwellen_aus_ampel` 395 (liefert `{}` außerhalb `AMPEL_LESER` → heute byte-gleich).

**Färbt nach Aufnahme automatisch:** Trip-Stundentabelle `html.py:517-527`, Ausblick `outlook.py:443/859/874`, Telegram `_overview_line` `narrow.py:546/612/653`, Orte-Stunden `compare_html.py:504`, Orte-Übersicht `compare_html.py:472-481` (an Preset-Ampel gebunden, Haken `sev_loc` 849-850 vorhanden), Orte `_ampel_stunde` `comparison.py:673`. **Nicht automatisch:** Pille (`helpers.py:1883-1897` `_PILL_NEUTRAL_TONE` für freezing_level; snowfall_limit ohne Pille), SMS `FZ` (`INVERS_MIN_AMPEL_METRIK` `tokens/builder.py:277`) und `SL` (`_wintersport` 370-407).

**Ungefilterte `resolve_ampel`-Pfade (würden relative Offsets als absolute Grenzen lesen → falsche Farbe!):** Renderer-Rückfälle `html.py:815`, `plain.py:152`, `compact.py:131`, `narrow.py:806` (Goldens, `validator_render_service.py:221/304`); `trip_report_scheduler.py:456` (`trend_zeile`); `compare_html.py:1964`; `trip_command_processor.py:1936/2059/2102`; `placements_view_service.py:476/816`; `cli.py:236`; `notification_service.py:1202/2053`; `radar_alert_service.py:69`; `alert_channel_texts.py:77/108`; `compare_alert.py:975`; `trip_alert.py:826`. Kein Alarm-Risiko (`ampel_alarm.py:66-80` ohne freezing_level-Feld).

**Bezugshöhe an den Formatierstellen:**
- Trip: `trip_report.py:195` rechnet `_ampel`, reicht nur die Ampel weiter (Stunden 197, Mail 259 + `stage_stats` 278, Telegram 352/380, SMS `_sms_kwargs` 485). Mail-Renderer haben `stage_stats` (Bezug ableitbar); Telegram und SMS brauchen einen neuen Parameter `bezug_m`.
- Stundenzellen: `helpers.fmt_val` 758 (`freeze_lvl` 933-934, `snow_limit` 885-886: 0 → „–“, Randfall).
- Pille: `helpers._pill_for_metric` 1804 (Zweig 1883-1897), über `build_metrics_summary_pills` 2163.
- Telegram-Fuß: `narrow._tg_day_footer` 287, 328-329, 376-377 (`telegram.fuss.nullgradgrenze`).
- SMS: `sms_trip.py:343/401-402/469/509-514/537/553`, DTO `tokens/dto.py:34/72`, `builder.build_token_line` 553-567 → `_mk_inverse_min_metric` 280 → `tokens/metrics.render_inverse_min_value` 156; `SMSTripFormatter.format_sms` 596/737-742.
- Orte: `comparison.py` (`_PLAIN_FMT` 99/104, `_fmt_overview_cell` 622, `_plain_metric_cell` 701, Plain-Übersicht 285-301, Telegram-Tupel 836-841, SMS 1209) — `loc_result.location` überall greifbar; `orte_sms.py` (SL 54/179, FZ 69, `orte_token_reihen` 241); `compare_html.py` (`CV2_ZEILEN` 377/394, `_render_overview_row` ~820-870, `_make_hour_fmt` 443, `_per_location` 2025-2028 mit `ampel_ort`); `compact_compare.py` 222/238, Ausblick 167/172.

**AC-12 Ausblick:** `trip_report_scheduler.trend_zeile` 422-470 ohne Bezug; Aufrufschleife 3164-3222 hat `stage` (→ `bezug_fuer(stage)`). Beim Rendern nutzt `helpers.format_trend_tokens` 997 die Ampel der aktuellen Etappe für alle Folgezeilen (Aufrufer outlook 173/232/376/399/822, narrow 751/762, compact 291/299, compact_compare 167/172) → je Zeile eigener Bezug nötig.

**i18n:** `src/i18n/messages/{de,en}/*.json`, `t(key, lang, **params)` (`src/i18n/__init__.py:31`). Vorhanden: `mail.pille.nullgradlinie`, `telegram.fuss.nullgradgrenze`, `vergleich.zeile.freezing_level/.snowfall_limit`. **Neu nötig:** über/unter höchster Stelle, über/unter Ortshöhe, keine Höhe bekannt (kanalübergreifend, z. B. `geteilt.json`).

**Validatoren:** `briefing_mail_validator.py` `_AMPEL_SPALTEN` 1174-1175 (Ratsche `tests/tdd/test_2799_s7a2_ampel_aktivierung.py:831` verlangt Gleichheit mit `faerbt_an("stundentabelle")`), `_soll_ampel` 1242-1290 / `_ampel_diff` 1215 lesen relative Grenzen → brauchen Bezug; Zahlen-Regex ohne `−`/`+`. `email_spec_validator.py` `_OVERVIEW_METRIC_SPEC` 732/738 (`^\d+ m$`), `_soll_ampel_orte` 1625, `_soll_ampel_stunden` 1776, `_ORTE_AMPEL` 1019-1020.

**Goldens, die kippen:** `tests/golden/email/*` (Trip, ohne `stage_stats` gerendert → Pfad „keine Höhe“!), `tests/golden/sms/arlberg-winter-morning.txt`, `tests/golden/telegram_briefing/briefing_normalstil.*`, `tests/golden/text_report/stubaier-skitour-evening.txt`, `tests/golden/trip_briefing_aufbau/*`, `tests/golden/vergleichs_mail/*` (Fixture mit `elevation_m` → relative Werte), `ortsvergleich_3orte_kompakt.*`, `tests/golden/amtliche_warnungen/vergleich_mit_warnungen.*`, `tests/golden/compare_briefing_aufbau/*`.

**Doku:** `sms_format.md` (33-34, 95, 110, 114, 283, 437, 487, 582, 586, 720-725, 860 + Changelog), `premium_sms_format.md` (37, 56), `telegram_format.md` (51-58, 64, 78), `renderer_email_spec.md` (349, 375-391).

## Existing Patterns

- Vorbau ohne sichtbare Änderung, dann ein Schalter (`AMPEL_LESER`) schaltet alle Kanäle gleichzeitig (Gesamt-Spec, Ansatz 1).
- Teil-Specs je Teil-PR: `feat_2799_s7b1b_bezug.md`, `feat_2799_s7b1c_orte.md` (Frontmatter, Approval, Purpose, Source, Dependencies, Scope mit Affected Files, Implementation Details, Expected Behavior, ACs mit „Test:“-Zeile, Test Plan inkl. Mutationen, DoD, Known Limitations, ADR, Changelog).
- Pro Ort `ampel_mit_bezug(basis, bezug_fuer(ort))` (S7b1c), per-Ort-Haken `sev_loc` (#3228).

## Dependencies

S7b1a/b/c (live). Danach S7f-ADR-Nachtrag vor S7c1 (Alarm). Uncorrected Alarm-/Befehls-/CLI-Pfade sind laut Gesamt-Spec S7c1, müssen aber bei Aktivierung neutral bleiben (Absicherung über „ohne Bezug“-Form in S7b2).

## Existing Specs

Gesamt-Spec (s. o.), Teil-Specs S7a1, S7a2, S7a3a, S7a3b, S7b1a, S7b1b, S7b1c in `docs/specs/modules/`.

## Risks

1. **Umfang:** ca. 15–17 Produktivdateien + i18n + 2 Validatoren + 4 Referenzdokumente — weit über 5 Dateien/250 LoC → Aufteilung in Teile S7b2a…f nötig (Nachtrag zur Gesamt-Spec, wie bei S7b1).
2. **Falsche Farben** über die ungefilterten `resolve_ampel`-Pfade nach Aktivierung (Skitouren: 2300 m wäre rot) → vor der Aktivierung alle Pfade auf „ohne Bezug“ (`ampel_mit_bezug(x, None)`) oder echten Bezug umstellen.
3. **Trip-Goldens ohne Bezug** würden nach Aktivierung den Hinweis-Pfad zeigen statt relativer Werte → Golden-Erzeugung mit `stage_stats` prüfen.
4. **Formatänderung SMS** (`FZ` absolut → relativ mit Vorzeichen): Doku und Zeichenbudget.
5. **Offene Darstellungsfragen**, von E2 nicht gedeckt: Stundentabellen-Zellen relativ oder absolut mit Farbe; Platz des Hinweises in der Mail; `snowfall_limit` 0 → „–“.
6. Validator-Regexe kennen `−`/`+` nicht.

## Analysis

**Type:** Feature (Teil der freigegebenen Gesamt-Spec, Lieferplan-Zeile S7b2). Analyse 2026-12-02 (Kartierung Explore + strategische Bewertung Plan; Kernaussagen im Code gegengeprüft: `ampel.py:228-270, 331-397`, `helpers.py:885/933`, `tokens/builder.py:80/276/556`).

**Befund:** `schwellen_aus_ampel` (`ampel.py:395-397`) ist der EINZIGE Leser der Schwellen je Metrik (sonst nur `ampel_alarm.py:108` für `alarm_ab` und Gültigkeitsprüfungen `ampel.py:138/382`). Rund 25 Aufrufe von `resolve_ampel` in ~17 Dateien sind nicht bezugsbereinigt.

### Variantenvergleich: Schutz der ungefilterten Pfade

| Variante | Dateien | Ausfallsicher | LoC |
|---|---|---|---|
| A: jede Aufrufstelle mit `ampel_mit_bezug(x, None)` umhüllen | ~17 | nein (vergessene/neue Stelle färbt still falsch) | ~60, über Limit |
| B: `resolve_ampel` entfernt relative Metriken standardmäßig | 1, aber Schalter nötig, ändert `resolve_entwurf`/`ampel_for` | ja, größere Wirkfläche | ~20 |
| **C: Marker `bezug_m` in `ampel_mit_bezug`, Wächter in `schwellen_aus_ampel`** | **1 (`ampel.py`)** | **ja, Standard = neutral** | **~15** |

**Entscheid (Tech Lead): Variante C.** `ampel_mit_bezug` schreibt bei bekanntem Bezug `bezug_m` (Zahl, auch 0) oben in die Kopie; `schwellen_aus_ampel` liefert für `AMPEL_RELATIV` `{}`, solange `bezug_m` fehlt. Unbereinigte Pfade (Renderer-Rückfälle, Scheduler, Befehle, CLI, Alarm) bleiben neutral und absolut wie heute; S7c1 übernimmt sie. Zusatznutzen: Renderer lesen `ampel["bezug_m"]` für den Anzeigewert, Telegram/SMS brauchen keinen neuen Parameter.

### Aufteilung S7b2 (jeder Teil ≤5 Produktivdateien, bis f byte-gleich; Anzeige-Zweige hängen an `faerbt_an(...)` und `"bezug_m" in ampel`)

| Teil | Produktivdateien | LoC | ACs | Risiko |
|---|---|---|---|---|
| **S7b2a** Wächter, Marker, Formatierer, i18n | `src/app/ampel.py`, `src/i18n/messages/{de,en}/geteilt.json`, `src/output/renderers/email/helpers.py` | ~70 | AC-22 (byte-gleich), Voraussetzung AC-1, AC-9–11 | niedrig |
| S7b2b Trip-Mail | `helpers.py` (Pille, Zelle), `html.py`, `plain.py`, `compact.py` + `briefing_mail_validator.py` | ~150 | AC-1, AC-10, AC-23 | hoch |
| S7b2c Trip Telegram + SMS/Premium-SMS | `narrow.py`, `sms_trip.py`, `tokens/builder.py`, `tokens/metrics.py`, `tokens/dto.py` | ~120 | AC-1, AC-11 | mittel |
| S7b2d1 Orte Klartext/Telegram/SMS/Kompakt | `comparison.py`, `orte_sms.py`, `compact_compare.py` | ~120 | AC-9 | hoch |
| S7b2d2 Orte HTML | `compare_html.py` + `email_spec_validator.py` | ~100 | AC-9, AC-10, AC-23 | hoch |
| S7b2e Ausblick je Etappe | `trip_report_scheduler.py`, `helpers.format_trend_tokens`, `outlook.py` | ~80 | AC-12 | mittel |
| S7b2f Aktivierung | `ampel.py` (2 Einträge `AMPEL_LESER`), Goldens, 4 Referenzdokumente, Ratschen | 2 | AC-1, AC-9–12, AC-23 | mittel |

Reihenfolge a → b → c → d1 → d2 → e → f. Ratsche `test_2799_s7a2_ampel_aktivierung.py:831` (`_AMPEL_SPALTEN == faerbt_an`) verlangt, dass die Validatoren (b, d2) vor f stehen. Goldens kippen erst in f; vorher die Trip-Golden-Fixtures um `stage_stats`/`max_elevation_m` ergänzen (sonst nur Hinweis-Pfad), ein eigenes Hinweis-Golden behalten.

### Darstellungs-Entscheide (Tech Lead, Formatdetail an Claude delegiert; Nachtrag in Gesamt-Spec)

1. **Stundenzellen** (Trip-Stundentabelle, Orte-Stunden): absoluter Wert, gefärbt nach relativer Stufe. Relativer Hauptwert nach E2 in den Zusammenfassungen (Pille, Telegram-Tagesfuß, Orte-Übersicht) und SMS. Grund: eine Zelle „+250“ ohne Bezug ist unlesbar; Kanal-Parität (ADR-0095) verlangt gleiche Stufe und Information, nicht gleichen Text.
2. **Minuszeichen:** U+2212 in Mail/Telegram (E2), ASCII `-` in SMS (GSM). Validator-Regexe akzeptieren beide und `+`.
3. **Hinweis ohne Höhe:** Mail ersetzt den Pillen-/Übersichtszellentext, einmal je Mail (nicht je Stunde); Telegram im Tagesfuß; Orte in der Zelle. SMS-Form wird in der Teil-Spec S7b2c festgelegt (AC-9 fordert Hinweis auch in SMS, E2 sagt absoluter Wert neutral; Satz passt nicht in SMS, Kürzel unübersetzt nach ADR-0042).
4. **`snowfall_limit` = 0** bleibt in Zellen „–“ (Bestand); relative Formatierung nur bei `val is not None`.

### Scope dieses Workflows

Nur **S7b2a** (4 Produktivdateien, ~70 LoC, byte-gleich). Teil-Spec `docs/specs/modules/feat_2799_s7b2a_vorbau.md` + Nachtrag „Teil S7b2“ in der Gesamt-Spec (Teiltabelle, Entscheide 1–4). Keine neue PO-Freigabe nötig (technisch, keine sichtbare Änderung, von der Gesamt-Spec gedeckt). Tests: `ampel_mit_bezug` setzt `bezug_m` (auch 0, nicht bei None); `schwellen_aus_ampel` auf unbereinigtem `resolve_ampel`-Ergebnis liefert `{}` für beide Metriken auch bei gepatchtem `AMPEL_LESER`, mit Marker die absoluten Grenzen; Formatierer exakt DE/EN (über/unter höchster Stelle, über/unter Ortshöhe, U+2212, `+0`), Hinweistext DE/EN; Verhaltensnachweis: Trip über Renderer-Rückfall `html.py:815` bleibt bei gepatchtem `AMPEL_LESER` ungefärbt; Goldens byte-gleich.

### Open Questions

Keine für den PO in S7b2a. Für S7b2c: SMS-Form des Hinweises ohne Höhe (Formatdetail, Tech Lead).
