# Kontext: #2799 S7b2c – Trip Telegram und SMS/Premium-SMS, Nullgrad-/Schneefallgrenze relativ

Workflow `feat-2799-s7b2c-telegram-sms` · Branch `feat/2799-s7b2c` · Score 3 (Context + Analyse kombiniert)

## Request Summary

Dritter Teil der Lieferplan-Zeile S7b2 (Gesamt-Spec `docs/specs/modules/feat_2799_s7_ampel_weitere.md`,
Nachtrag Teil S7b2, Zeile „S7b2c Trip Telegram und SMS/Premium-SMS“, ACs Gesamt-AC-1 und AC-11).
Telegram und SMS/Premium-SMS des **Trips** werden Verbraucher von Marker `bezug_m`, `bezug_rel_sms`
und `fmt_bezug_wert`/`fmt_bezug_hinweis` (S7b2a, live). Bis S7b2f stehen beide Metriken nicht in
`AMPEL_LESER`: alle Ausgaben bleiben byte-gleich (AC-22); Wirkungstests patchen `app.ampel.AMPEL_LESER`.
Vorgänger S7b2b (Trip-Mail) ist live (37d1e325). Keine neue PO-Freigabe nötig (wie S7b2a/b).

## Related Files (Ist-Stand, origin/main 37d1e325)

| Datei | Stelle | Heute |
|---|---|---|
| `src/output/tokens/builder.py` | `_mk_inverse_min_metric` (l.287-319), Schleife l.560-575 | `FZ` = Tages-Tiefstwert mit Stunde `FZ{min}@{h}`, kein Ampel-Leser (`INVERS_MIN_AMPEL_METRIK` nur VS/TF) |
| `src/output/tokens/builder.py` | `_wintersport` (l.384-412) | `SL{m}` = Tageswert (MIN der Segmente) ohne Stunde, Invers-Filter über `spec.threshold` (#873) |
| `src/output/tokens/builder.py` | `ampel_metrik_je_kuerzel` (l.185) | Kürzel → Metrik nur bei `faerbt_an("sms", …)` |
| `src/output/tokens/dto.py` | `DailyForecast` | `freezing_level_hourly`, `snowfall_limit_m` (nur Tageswert, keine Stundenreihe) |
| `src/output/renderers/sms_trip.py` | l.347-406, 513-541, 557 | Stunden-Samples Tagesfenster; `day_snowfall_limit = min(segments.aggregated)`; `ampel` (bezugsbereinigt, S7b1a) an `build_token_line` |
| `src/output/tokens/metrics.py` | `render_inverse_min_value` | `{min}@{h}` |
| `src/output/renderers/narrow.py` | `_tg_day_footer` (l.287-381) | „0°C-Grenze {hoehe} m“, `rep_freeze` = erster Segment-Aggregatwert; kein `ampel`-Parameter |
| `src/output/renderers/narrow.py` | Kurzübersicht-Zeile (l.550-700) | generisch: Zellen absolut über `fmt_val`, `@h` nur an Hälften gelb oder schlechter (`faerbt_an("telegram_stunde")`) → wirkt mit bereinigter Ampel automatisch |
| `src/i18n/messages/{de,en}/telegram.json` | `telegram.fuss.nullgradgrenze` | „0°C-Grenze {hoehe} m“ / „Freezing level {hoehe} m“ |
| `src/app/ampel.py` | `AMPEL_RELATIV`, `ampel_mit_bezug`, `bezug_rel_sms` (l.262), Wächter l.403 | Vorbau S7b2a |
| `src/output/renderers/email/helpers.py` | `_pille_bezug` (l.1799), `messwerte`, `fmt_bezug_wert`/`fmt_bezug_hinweis` | Muster der Mail (S7b2b): schärfster Wert über `schlimmster_index`/`ampel_schaerfe`, Bezug gerundet |
| `src/output/renderers/trip_report.py` | l.195, 380, 485 | bezugsbereinigte `_ampel` geht an Telegram und SMS |

Orte-SMS (`orte_sms.py`) nutzt denselben `build_token_line`; deren Bezug (Ortshöhe) kommt aus S7b1c. Eine
Änderung im Builder wirkt also auch dort, inaktiv bis S7b2f, fachlich gewollt (S7b2d1 prüft den Orte-Teil).

## Existing Patterns

- Aktivierung je Stelle über `faerbt_an(stelle, metrik)` (S7a1); SMS-Stelle `"sms"`, Telegram `"telegram_stunde"`.
- Wächter (S7b2a): ohne Marker `bezug_m` liefern relative Metriken keine Grenzen → neutral.
- Mail-Pille S7b2b: Wert/Stunde = schärfster Wert, Anzeige gegen `round(bezug_m)`, Ton aus ungerundeten Grenzen.
- Invers-Min mit Ampel-Leser (VS/TF): zeigt `-`, wenn nicht gelb oder schlechter.

## Analyse und Entscheide (Tech Lead, Formatdetails an Claude delegiert)

1. **SMS `FZ` aktiv mit Bezug:** `FZ{rel}@{h}` mit `rel = bezug_rel_sms(wert, round(bezug_m))`, Wert/Stunde =
   schärfster Wert nach Ampel (wie Mail-Pille; bei nur unterer Grenze = Tiefstwert, also heutige Stunde).
   Zeit-Anhang bleibt (E2). **Keine Null-Form bei grün**: anders als VS/TF bleibt der Wert immer sichtbar,
   weil `FZ-` neben `FZ-120` zweideutig läse und `FZ` heute immer einen Wert zeigt.
2. **SMS `SL` aktiv mit Bezug:** `SL{rel}` ohne Stunde (Format bleibt Tageswert). Wert = schärfster Stundenwert
   des Tagesfensters (neues DTO-Feld `snowfall_limit_hourly`, Werte `<= 0` gefiltert, Entscheid 4), damit
   die Stufe der Mail-Pille gleicht (Parität ADR-0095). Der Invers-Filter über `spec.threshold` (#873) entfällt
   im aktiven Fall (Ampel ersetzt Schwelle, E1). Kein Stundenwert → Rückfall auf den Tageswert.
3. **Aktiv ohne Bezug (SMS):** absoluter Wert wie heute, neutral (Gesamt-Spec E2: „entfällt nicht stumm,
   absoluter Wert wie bisher“). Kein eigener SMS-Hinweis: `?` ist Datenlücke, ein Freitext wäre übersetzt;
   Kürzel bleiben unübersetzt (ADR-0042). Der Hinweis steht in Mail und Telegram. **Offener Punkt für
   S7b2d1:** Gesamt-AC-9 nennt den Hinweis auch in SMS; dort mit dieser Festlegung abgleichen.
4. **Telegram-Tagesfuß:** mit `ampel`-Parameter. Aktiv mit Bezug: „0°C-Grenze {fmt_bezug_wert}“, Wert =
   schärfster Wert der Tagesfenster-Punkte (gleiche Quelle wie Mail-Pille, `messwerte`); aktiv ohne Bezug:
   „0°C-Grenze keine Höhe bekannt, nicht bewertet“ (Entscheid 3). Neu: Teil Schneefallgrenze bei aktiver
   und gewählter Metrik, gleiches Muster (Parität zur neuen Mail-Pille). Inaktiv: Bestand byte-gleich.
   Minus U+2212 (Entscheid 2) über `fmt_bezug_wert`.
5. **Telegram-Kurzübersicht und Stundentabelle:** keine Code-Änderung; absolute Zellen, `@h` nach relativer
   Stufe über die bereinigte Ampel (Entscheid 1). Per Wirkungstest festhalten.
6. **Premium-SMS:** dieselbe Token-Zeile (kürzer gekappt) → automatisch paritätisch; Test über den echten
   Premium-Pfad.

## Dependencies / Dependents

- Abhängig: S7b2a (`bezug_rel_sms`, Formatierer, Wächter), S7b1a (Durchreichung `_ampel` an Telegram/SMS).
- Abhängige: S7b2d1 (Orte, teilt Builder), S7b2f (Aktivierung, Goldens, Doku `sms_format.md`,
  `premium_sms_format.md`, `telegram_format.md`).

## Voraussichtlicher Umfang

`builder.py`, `dto.py`, `sms_trip.py`, `narrow.py`, `telegram.json` (de/en zählt als Katalog) → 5 Produktivdateien,
ca. 120-170 LoC; `tokens/metrics.py` voraussichtlich unverändert. Neue Testdatei `tests/tdd/test_2799_s7b2c_telegram_sms.py`.

## Risks

- Builder wird von Orte-SMS geteilt: inaktiv byte-gleich, aktiv mit Ortshöhe korrekt; Golden der Orte-SMS muss grün bleiben.
- `SL`-Wert wechselt aktiv von MIN der Segment-Aggregate auf schärfsten Stundenwert: bei Skitouren (obere Seite) kann das ein höherer Wert sein, gewollt (Parität).
- Telegram-Fuß nutzte den ersten Segmentwert; aktiv wird es der schärfste Tagesfenster-Wert (Parität mit Mail).
- Renderer-Commit-Gate (#811) greift evtl. auch für Telegram/SMS-Pfade nicht, aber `src/i18n`-Änderung verlangt Telegram-Live-Nachweis auf dem Server (wie S7b2b).
- Mock-Theater vermeiden: Tests über echte `build_token_line`/`render_telegram_bubbles_mit_ampel` mit gepatchter `AMPEL_LESER`.

## Analysis

Phase 2 (2026-12-03), Explore ×3 (Dateien, Specs, Abhängigkeiten) + Plan-Bewertung. Bestätigt die obigen Entscheide 1, 2, 4, 5, 6; **Entscheid 3 wird ersetzt** (siehe unten).

**Type:** Feature (Teil S7b2c der Gesamt-Spec `feat_2799_s7_ampel_weitere.md`, ACs Gesamt-AC-1, AC-9 (SMS-Teil), AC-11, AC-22).

### Affected Files (Change Type)

| Datei | Change | Grund |
|---|---|---|
| `src/output/tokens/builder.py` | MODIFY | `FZ` (l.286-313, Schleife l.560-577) und `SL` (`_wintersport` l.384-412) relativ mit Bezug bzw. absolut mit Marker `*` ohne Bezug; nur bei `faerbt_an("sms", …)` |
| `src/output/tokens/dto.py` | MODIFY | neues Feld `DailyForecast.snowfall_limit_hourly` (heute nur Tageswert l.34) |
| `src/output/renderers/sms_trip.py` | MODIFY | SL-Stundenproben aus `dp.snowfall_limit_m` (analog l.405), Werte `<= 0` gefiltert, an DTO (l.521-557); `bezug_m` kommt über die schon durchgereichte `ampel` (l.741) |
| `src/output/renderers/narrow.py` | MODIFY | `_tg_day_footer` (l.287-381) mit `ampel`; Aufruf l.1007; Import `fmt_bezug_wert`/`fmt_bezug_hinweis` aus `email/helpers` (narrow importiert dort schon `fmt_val`, l.47) |
| `src/i18n/messages/{de,en}/telegram.json` | MODIFY (nur falls nötig) | Schlüssel für Schneefallgrenze im Tagesfuß; Bezugstexte selbst kommen aus `geteilt.json` über `fmt_bezug_*` |
| `tests/tdd/test_2799_s7b2c_telegram_sms.py` | CREATE | Wirkungstests mit gepatchtem `app.ampel.AMPEL_LESER` (Muster `_aktiviert` aus `test_2799_s7b2b_tripmail.py:55`), Byte-Gleichheit inaktiv |

Unverändert: `tokens/metrics.py`, `app/ampel.py` (`bezug_rel_sms` l.262 existiert, bisher ohne Aufrufer), `email/helpers.py` (nur Import-Quelle), `orte_sms.py` (teilt `build_token_line` l.253 → wirkt automatisch mit Ortshöhe, S7b2d1 prüft).

### Scope / Risk

- 4-5 Produktivdateien (Katalog de/en als eine), ca. 150-190 LoC → im Limit.
- Risiko **mittel**, vor S7b2f aber byte-gleich (AC-22): Goldens `tests/golden/test_sms_golden.py`, `test_telegram_briefing_golden.py`, `test_orte_kompakt_golden.py` müssen unverändert grün bleiben.
- Premium-SMS läuft über `sms_trip`/`orte_sms` (nicht über `channels/premium_sms.py` direkt) → automatisch paritätisch; Test über echten Premium-Pfad.
- i18n-Änderung → Telegram-Live-Nachweis auf Staging wie S7b2b.

### Technical Approach

1. SMS `FZ`: aktiv mit Bezug `FZ{bezug_rel_sms(wert, round(bezug_m))}@{h}`, Wert/Stunde = schärfster nach Ampel; keine Null-Form bei grün.
2. SMS `SL`: aktiv mit Bezug `SL{rel}` ohne Stunde, Wert = schärfster Stundenwert (neues DTO-Feld), Rückfall Tageswert; Invers-Filter #873 entfällt im aktiven Fall.
3. **Neu (ersetzt Entscheid 3): aktiv ohne Bezug in SMS/Premium-SMS = absoluter Wert wie bisher plus Marker `*` direkt hinter dem Wert**, ungefärbt: `FZ2650*@14`, `SL2280*`. Begründung:
   - Gesamt-AC-9 verlangt den Hinweis „keine Höhe bekannt, nicht bewertet“ ausdrücklich auch in SMS und Premium-SMS; ohne Marker (alter Entscheid 3) wäre AC-9 verletzt.
   - Der Wortlaut passt nicht ins SMS-Budget (≈30-35 Zeichen von 160/153) und wäre übersetzter Text in der Token-Zeile (ADR-0042: Kürzel unübersetzt). Formatdetails sind vom PO delegiert → Marker statt Wortlaut; die Bedeutung („absolut, nicht bewertet, keine Höhe bekannt“) steht in `sms_format.md`/`premium_sms_format.md` (Teil S7b2f).
   - Varianten geprüft: `!` (Plan-Vorschlag) ist **ausgeschlossen**, weil `!` der reservierte Warn-Block-Marker ist („Vorhersage-Tokens tragen nie ein `!`“, sms_format §3.4c, `tokens/render.py:24`); `?` heißt Datenlücke (#1328); übersetzter Text am Ende kollidiert mit ADR-0042 und Kürzung. `*` ist GSM-7-Grundzeichen (1 Zeichen) und in SMS-Token bisher unbelegt (grep geprüft).
   - Ein Relativwert trägt immer ein Vorzeichen (`FZ+0`), der absolute nie → zusätzlich eindeutig.
4. Telegram-Tagesfuß: mit `ampel`; aktiv mit Bezug „0°C-Grenze {fmt_bezug_wert}“ (schärfster Tagesfensterwert, Quelle wie Mail-Pille `messwerte`), aktiv ohne Bezug Hinweistext über `fmt_bezug_hinweis`; neu Schneefallgrenze bei aktiver und gewählter Metrik; inaktiv byte-gleich.
5. Telegram-Kurzübersicht/Stundentabelle: keine Code-Änderung, per Wirkungstest fixiert.
6. Premium-SMS: dieselbe Token-Zeile.

Import-Entscheid (a): `fmt_bezug_*` aus `email/helpers` importieren (Bestandsmuster, +1 LoC) statt Umzug (+25-40 LoC, 3 Dateien mehr).

### Dependencies

- Abhängig: S7b2a (`bezug_rel_sms`, `fmt_bezug_*`, Wächter), S7b1a (`_ampel` an Telegram/SMS), S7b2b (Mail-Muster, live).
- Abhängige: S7b2d1 (Orte, teilt Builder; dort Marker `*` mit Ortshöhe-Fehlen = AC-9 im Original-Kontext), S7b2f (Aktivierung, Goldens, Doku `sms_format.md` inkl. `*`, `premium_sms_format.md`, `telegram_format.md`).

### Open Questions

- Keine an den PO (Formatdetail delegiert, Memory „PO delegiert Formatfragen“). In der Spec den Marker `*` als SMS-Form des AC-9-Hinweises festhalten und im Issue vermerken.
- Für die Implementierung prüfen: liefert `messwerte` (metric_format.py:357) die SL-Stundenwerte schon aus `dp.snowfall_limit_m`, sodass Telegram-Fuß und SMS dieselbe Quelle nutzen (keine Dublette).
