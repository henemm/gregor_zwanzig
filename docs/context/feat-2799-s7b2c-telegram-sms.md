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
