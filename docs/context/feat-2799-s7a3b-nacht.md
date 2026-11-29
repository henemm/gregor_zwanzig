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
