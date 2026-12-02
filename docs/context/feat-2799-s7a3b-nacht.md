# Kontext: #2799 S7a3b – Nacht-Tiefsttemperatur färben (nur Trip)

Workflow `feat-2799-s7a3b-nacht` · Branch `feat/2799-s7a3b-nacht` (von `origin/main` @ 6976cada3, S7a3a gemergt als efe02a83 und live) · Gesamt-Spec `docs/specs/modules/feat_2799_s7_ampel_weitere.md` (freigegeben), Vorgänger-Teil-Spec `docs/specs/modules/feat_2799_s7a3a_schneehoehe.md`, Vorgänger-Kontext `docs/context/feat-2799-s7a3-nacht-schnee.md` (Abschnitt `temperature_night` gilt weiter, Zeilennummern vor S7a3a-Merge, beim Lesen nachprüfen).

## Request Summary

Zweite Hälfte von Lieferplan-Teil S7a3: `temperature_night` (Nacht-Tiefsttemperatur, Skalar `day_window.night_temp_min_c`) wird nach der Vorlagen-Ampel gefärbt. ACs der Gesamt-Spec: AC-2, AC-3 (Färbung), AC-15 (nur Färbung, Alarm folgt S7c2), AC-23 — **nur Trip** (Befund: Metrik im Orte-Vergleich weder wählbar noch sichtbar).

### PO-Entscheid 2026-11-29 (AskUserQuestion, Issue-Kommentar #2799 issuecomment-7251889180)
1. **Trip-Mail:** neues Kästchen (Pille) „Nacht“ im Tagesüberblick (z. B. „Nacht −3°“), nach Vorlagen-Ampel eingefärbt (Pillen-Muster wie andere Tageswerte, `_pille_ampelton`).
2. **SMS/Premium-SMS:** Nachtwert **immer mit Zahl** (`N4`, `N-3`), **keine** Null-Form `N-` bei Grün. Hervorhebung nur über die Ampel-Stufe (wie andere hervorgehobene Token).

## Related Files (aus Vorgänger-Kontext, nachprüfen)
- Wert: `src/.../day_window.py:303` (`night_temp_min_c`, min `t2m_c` Ankunft–06:00), Katalog `metric_catalog.py:193` (`TN`, SMS `N`).
- Trip-Mail heute: nur Untergrenze im Zusammenfassungssatz (`compact_summary.py:88, 335`), ungefärbt; aus Stundentabelle ausgeschlossen (`helpers.py:97`, `FENSTER_METRIC_IDS` `metric_catalog.py:1298`). Pillen-Bau: Tagesüberblick in `output/renderers/email/html.py` (Muster `_pille_ampelton`).
- Telegram: `narrow.py:952-959` feste Zeile `TN {val:.1f}` ohne Ampel; bei aktiver `temperature` Untergrenze der T-Zeile (`narrow.py:644-656`, `lo_is_night`, ohne Marke).
- SMS: `builder.py` `("N", night_temp_min_c, …)` ohne Metrik/Stunde; `N` nicht in `SMS_SYMBOL_BY_METRIC`.
- Ampel: beidseitig (Skitouren/Wintersport unten −25/−18/−12, oben 0/2/5); `severity_from_thresholds` (`metric_format.py:160-190`), `ampel_seite/ampel_schaerfe` (`ampel.py:398-430`). Aufnahme in `AMPEL_LESER` (`src/app/ampel.py`) schaltet abgeleitete Stellen (S7a1).
- Validator: `briefing_mail_validator.py` `_AMPEL_SPALTEN`/`AMPEL_BESTANDSAUSNAHMEN` (`temperature_night` heute in Ausnahme `stundentabelle`; Pille neu prüfen).

## Existing Patterns
- S7a2: Tageswert-Färbung Sonnenstunden (SU) inkl. Pille; S7a3a: Aufnahme `snow_depth` in `AMPEL_LESER` + SMS-Regel in `builder.py`.
- `wind_chill_night` (`FN`/`TFN`) bleibt ungefärbt (keine Vorlagenzeile).

## Dependencies / Dependents
- Kippende Tests voraussichtlich: Ratsche `test_ampel_vorlagen_gleich_einstellungen_doku.py`, `test_2799_s7a1_ampel_ableitung.py`, `test_2799_s7a2_ampel_aktivierung.py`, `test_2799_s7a3a_schneehoehe.py` (Ausnahmelisten), `test_profil_ampel_durchreichen.py`, Mail-Goldens mit Pillenleiste, `N`-Token-Tests (`test_token_builder.py`, `test_sms_golden.py`).
- Docs: `renderer_email_spec.md` (Pillen), `sms_format.md`, `premium_sms_format.md`, `telegram_format.md`.

## Risks
1. Neue Pille = neuer sichtbarer Mail-Inhalt → Renderer-Commit-Gate, Modus-Matrix-Test, `briefing_mail_validator` muss die Pille kennen.
2. Datei-Limit ≤5 Produktivdateien (Pille + Telegram + SMS + Ampel + Validator).
3. Telegram: TN-Zeile vs. T-Zeile-Untergrenze (`lo_is_night`) — Färbung/Marke an beiden Stellen konsistent; Nachtwert hat keine Stunde → keine `@h`-Marke.
4. Beidseitige Ampel (Frost unten, warme Nacht oben) → Pille/SMS müssen beide Seiten korrekt tönen.
5. AC-15/AC-23 der Gesamt-Spec nennen „Trip und Orte“ — Teil-Spec korrigiert auf „nur Trip“ (Orte-Vergleich führt die Metrik nicht).

## Analysis

**Type:** Feature (Teil S7a3b von #2799, nur Trip). Geprüft im Worktree @ c6db9544a.

### Kernbefunde (verifiziert)
- **Grenzen vorhanden:** `src/app/ampel_templates.py:27,49,71,93,115,137,159`, alle 7 Vorlagen haben `temperature_night`. Nur unten bei Alpen-Trekking/Wandern (−8/−3/0), Radtour (−5/0/5), Wassersport (0/5/8), Allgemein (−10/−5/0, Briefing-Flag False); **beidseitig** bei Skitouren/Wintersport (unten −25/−18/−12, oben 0/2/5). Keine Stammdaten-Änderung nötig.
- **Aktivierung:** `AMPEL_LESER` (`src/app/ampel.py:291`) um `temperature_night` ergänzen. Keine neue `AMPEL_BESTANDSAUSNAHMEN`: Stundentabelle, Orte-Übersicht und Telegram-Stundenzeile haben nie eine Nacht-Spalte (`NO_HOURLY_COLUMN_METRIC_IDS`, `email/helpers.py:99`). `pille` hat keine Ausnahme, färbt also sofort.
- **Mail-Pille:** Pillen entstehen in `email/helpers.py` (nicht html.py): `_PILL_CATALOG_ORDER` :1532, `_PILL_CLASS2` :1545, `_pille_ampelton` :1751 (Tönung je Seite über `ampel_schaerfe`, beidseitig ohne neuen Code), `_pill_for_metric` :1762 (Sonnen-Zweig ~:1887 als Muster, S7a2), `build_metrics_summary_pills` :2130. Der Nachtwert lässt sich dort aus den schon übergebenen `night_weather`+`segments` per `day_window.night_temp_min_c(...)` (:303) berechnen, derselbe Wert wie SMS `N`. Kleiner Helfer `_pille_nacht` empfohlen (Funktion `_pill_for_metric` ist schon lang).
- **Nur Abendbriefing:** `night_weather` wird für beide Briefing-Arten geholt (`trip_briefing_aufbau.py:114`). Ohne Sperre käme die Pille auch morgens. Daher neues Kwarg `report_type` in `build_metrics_summary_pills`, durchgereicht von den drei Aufrufern `html.py:1312`, `compact.py:225`, `plain.py:255` (haben `report_type` bereits). Telegram sperrt ebenso (`narrow.py:953`).
- **Beschriftung:** Katalog `src/i18n/messages/{de,en}/mail.json`, neuer Key `mail.pille.nacht` (de „Nacht {wert}°“, en „Night {wert}°“), Vorbild `mail.pille.sonne`.
- **SMS/Premium-SMS:** `N` (`tokens/builder.py:443`) trägt keine Metrik/Stunde; in Kurzkanälen zeigt sich die Ampel-Stufe nur als Stundenmarke `@h` (bei `N`/`FN` laut Regel nie) oder als Null-Form (vom PO für `N` ausgeschlossen). **Folge des PO-Entscheids: im SMS-Text ändert sich nichts Sichtbares**, `N` steht immer mit Zahl (`N4`, `N-3`), nur bei Datenlücke `N?` wie bisher. Kein Eingriff in `builder.py`; Test schreibt `N`-Zahl bei Grün/Gelb/Orange fest; Doku `sms_format.md`, `premium_sms_format.md`.
- **Telegram:** Ampel zeigt sich dort ebenfalls nur als `@h`-Marke (`telegram_format.md:55-56`); Nachtwert hat keine Stunde → TN-Zeile (`narrow.py:952`) und `lo_is_night` (:647-658) bleiben unverändert. Doku-Vermerk in `telegram_format.md`. Damit Parität (AC-23): alle Kurzkanäle nennen denselben Wert, Farbe nur dort, wo das Medium Farbe hat (Mail).
- **Validator:** `_AMPEL_SPALTEN` (`briefing_mail_validator.py:1142`) gleicht die Stundentabellen-Menge ab; Nacht hat keine Stundenspalte → keine Änderung. Pillen-Tönung wird vom Validator nicht geprüft (nur Sonne/Regen-Plausibilität :373-430); Gegenprobe über echte Staging-Mail bleibt Pflicht.
- **Orte-Vergleich:** Metrik dort weder wählbar noch sichtbar → kein Eingriff; ein Test sichert, dass die Orte-Mail unverändert bleibt.

### Affected Files (Change Type)
| Datei | Typ | Grund |
|---|---|---|
| `src/app/ampel.py` | MODIFY | `temperature_night` in `AMPEL_LESER` |
| `src/output/renderers/email/helpers.py` | MODIFY | Pillen-Liste, Klasse, `_pille_nacht`, Kwarg `report_type` |
| `src/output/renderers/email/html.py` | MODIFY | `report_type` durchreichen |
| `src/output/renderers/email/compact.py` | MODIFY | `report_type` durchreichen |
| `src/output/renderers/email/plain.py` | MODIFY | `report_type` durchreichen |
| `src/i18n/messages/{de,en}/mail.json` | MODIFY | Key `mail.pille.nacht` (Katalogdaten, kein Code) |
| Tests (`tests/tdd/test_2799_s7a3b_nacht.py` neu; Anpassung `test_profil_ampel_durchreichen.py:52` `_OHNE_LESER`, ggf. s7a1/s7a2-Soll-Listen, Ratsche `test_ampel_vorlagen_gleich_einstellungen_doku.py`) | CREATE/MODIFY | RED + Nachzug |
| Doku `renderer_email_spec.md`, `sms_format.md`, `premium_sms_format.md`, `telegram_format.md` | MODIFY | Nachzug |

### Scope / Risk
- 5 Python-Produktivdateien + 2 Katalogeinträge, geschätzt ~60 LoC Produktivcode, jede Funktion < 50 LoC. Im Limit.
- Varianten (Plan-Agent): A Kwarg + 3 Aufrufer (korrekt, ~60 LoC) · C ohne Abendsperre (Pille auch morgens, falsch) · D Sperre nur HTML (Kanal-Inkonsistenz). **Entscheidung: A.**
- **Risiko: mittel** — neuer sichtbarer Mail-Inhalt (Renderer-Commit-Gate, Modus-Matrix, Goldens mit Abend + Nacht-Metrik), Minuszeichen in Plain-Mail (ASCII prüfen), Datenlücke → Pille entfällt (kein Platzhalter).

### Technical Approach / Reihenfolge
1. RED: Pille Ton je Stufe und Seite (Wandern −4 orange, Skitouren −20 gelb, Skitouren +3 orange oben, Allgemein-Grenzen), nur abends, Datenlücke ohne Pille, de/en-Text, Plain/Compact gleich, zwei Nutzer mit verschiedenen Vorlagen, SMS-`N` immer Zahl, Telegram unverändert, Orte-Mail unverändert.
2. Katalog-Keys → `AMPEL_LESER` → helpers → drei Aufrufer.
3. Doku, Goldens, Validator-Lauf gegen Staging-Mail (de + en, Abendbriefing).

### Open Questions
- Keine an den PO. AC-15 „Alarm“-Teil gehört zu S7c2 (nur Färbung hier); AC-15/AC-23 in der Teil-Spec auf „nur Trip“ korrigiert, Kurzkanäle nennen den Wert ohne Färbung (Folge PO-Entscheid 2, Medium ohne Farbe).
