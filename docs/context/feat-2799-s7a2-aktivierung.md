# Kontext: feat-2799-s7a2-aktivierung (Issue #2799, Teil S7a2)

Stand: 2026-11-28, Basis `origin/main` @ `bd6342793` (S7a1 via PR #3505 gemergt). Branch `feat/2799-s7a2-aktivierung`.

## Request Summary

Teil S7a2 der freigegebenen Gesamt-Spec `docs/specs/modules/feat_2799_s7_ampel_weitere.md` (Lieferplan): Aktivierung der Ampel-Färbung für **Bewölkung (`cloud_total`), tiefe Wolken (`cloud_low`), Taupunkt (`dewpoint`), Sonnenstunden (`sunshine`, nur Tageswert)** in allen vier Kanälen, plus Validator-Fälle und Ratschen. ACs der Gesamt-Spec: AC-4 bis AC-8, AC-18, AC-23. Vorbau S7a1 (`faerbt_an(stelle, metric_id)`, liest `AMPEL_LESER` zur Laufzeit) ist gemergt.

## Related Files (Ist-Stand, gemessen auf `bd6342793`)

### Ampel-Kern
- `src/app/ampel.py:291` `AMPEL_LESER` (9 ids: temperature, wind_chill, wind, gust, precipitation, rain_probability, visibility, uv_index, fresh_snow); `:300` `AMPEL_ABGELEITET={wind_direction}`; `:303` `hat_ampel`; `:312` `AMPEL_BESTANDSAUSNAHMEN` (stundentabelle: wind_chill, uv_index, fresh_snow; orte_uebersicht: wind_chill, fresh_snow; pille, sms: keine); `:320` `faerbt_an`.
- `src/app/ampel.py:336-347` `schwellen_aus_ampel` ist das zentrale Tor: liefert `{}` außer für `AMPEL_LESER | AMPEL_ABGELEITET`. Darüber laufen `severity_for` (`src/output/metric_format.py:147`), `ampel_stufe` (:378), `gelb_oder_schlechter`, `ampel_schaerfe` (:417). **Aktivierung schaltet also auch alle direkten `severity_for`/`hat_ampel`-Leser mit um, nicht nur `faerbt_an`-Aufrufer.**
- `src/app/ampel_templates.py` `_ZEILEN`: alle vier Metriken haben in allen 7 Vorlagen Grenzen, „Alarm ab“ = `NIE`. Keine Vorlagen-Änderung nötig; Doku-Ratsche `tests/tdd/test_ampel_vorlagen_gleich_einstellungen_doku.py` hält sie gleich zu `docs/context/einstellungen_neu.md` §4.4.

### Alarm (muss stumm bleiben, AC-4 bis AC-7)
- `src/services/ampel_alarm.py:60-75` `AMPEL_FELDER` feste Liste ohne die vier; `alarmfaehige_felder` (:92-105) verlangt zusätzlich `alarm_ab != nie`. Zwei unabhängige Sperren.
- `src/output/renderers/alert/hours.py:23` `_LEVEL_METRICS` aus `AMPEL_METRIC_IDS` (Form-Liste, verlangt `display_thresholds`), liest `AMPEL_LESER` nicht.
- ADR-0010: `is_precursor=True` für dewpoint (`metric_catalog.py:371`) und cloud_total (:596).

### Kanäle
- **Pille** `src/output/renderers/email/helpers.py:1751` `_pille_ampelton` (über `faerbt_an("pille")`), Sonnenstunden aus Tagessumme (:1887-1895).
- **Trip-Stundentabelle** `src/output/renderers/email/html.py:516` `_stundentabelle_metrik` → :655 `severity_for`. **Falle:** Spalte `sunshine` trägt stündlich `dni_wm2` (helpers.py ~:126); bei Aktivierung würden Nacht-/trübe Stunden orange. Sonnenstunden müssen in der Stundentabelle ausgenommen werden (Spec: nie eine Stundenzelle).
- **Orte-Übersicht** `src/output/renderers/email/compare_html.py:469-480` `build_cv2_metrics` (über `faerbt_an("orte_uebersicht")`), Zeilen :351 (`sunny_hours`, Tag), :352, :382, :387.
- **Orte-Stunden** `compare_html.py:501` `_hour_zeilen` nutzt `hat_ampel` direkt: cloud_total, cloud_low, dewpoint werden dort gefärbt (gewollt, Parität); sunshine ist über `HOURLY_EXCLUDED_METRIC_IDS` (`compare_hourly_metric_ids.py:61`) schon ausgeschlossen.
- **3-Tage-Ausblick** `src/output/renderers/email/outlook.py:463` `severity_for` direkt → Tageswerte der vier werden mit gefärbt (Tageswerte, unkritisch).
- **SMS / Premium-SMS** `src/output/tokens/builder.py:177` `ampel_metrik_je_kuerzel` (Kürzel CT, CL, DP, SU). CT/CL/DP laufen über `_mk_metric` (:524-526 → :243). **SU wird separat bei :576-588 per `render_int` ohne Ampel gerendert → Aktivierung allein färbt SU nicht; braucht eigene Verdrahtung (AC-4).**
- **CT/CL-Format (offener Punkt aus Spec Z. 146):** `src/output/tokens/metrics.py:80` `render_threshold_peak_value` springt bei gesetzter `ampel_stufe` in `_peak_per_ampel_stufe` (:51-77) und überspringt `stufe_fn` (`STUFEN_FN` CT/CL/CM/CH → `cloud_stufe`, :32). Ohne Anpassung würde `CT:SCT@10` zu Zahlform. Spec-Empfehlung: Einfach-Form behalten, nur Zeitpunkt nach Ampel; technisch `stufe_fn` an `_peak_per_ampel_stufe` durchreichen. PO-Memory: Formatdetails entscheidet Claude selbst (verständlich > Fachkürzel).
- **Telegram** `src/output/renderers/narrow.py:627` `hat_ampel` → `@h`-Marke auf Stundenwerten. **Gleiche Falle wie Stundentabelle:** sunshine (DNI 0) gälte als orange → falsche `@h`-Marke. Sonnenstunden-Ausnahme nötig.

### Validatoren
- `.claude/hooks/briefing_mail_validator.py:1138` `_AMPEL_SPALTEN = ("wind","gust","precipitation","rain_probability")` (:1190 Rohwert-Whitelist, :1213 col_label→Metrik für Zelltönung). Ableitung laut S7a1-Nachtrag in S7a2: aus `faerbt_an("stundentabelle", …)`.
- `.claude/hooks/email_spec_validator.py:1612` `_soll_ampel_orte` (Orte-Zeilen über `ampel_zeilen`), kein `_AMPEL_SPALTEN`.

## Existing Patterns
- Aktivierung = Aufnahme in `AMPEL_LESER`; Ausnahmen je Stelle als benannte Konstante in `AMPEL_BESTANDSAUSNAHMEN` (S7a1). Für Sonnenstunden naheliegend: Ausnahme „nur Tageswert“ für `stundentabelle` und eine Telegram-Stundenstelle, oder eine eigene Menge „nur Tageswert“, die alle Stundenleser respektieren.
- Pillen-Stufe aus schärfstem Tageswert je Seite (`ampel_schaerfe`).
- Golden-Tests S7a1 mit `GOLDEN_S7A1_SCHREIBEN=1` regenerierbar.

## Dependencies / Dependents
- Abhängig von S7a1 (gemergt). S7a3 (Nacht-Tiefsttemperatur, Schneehöhe) und S7b folgen und bauen auf denselben Mechanismus.
- Kippende Tests: `tests/tdd/test_renderer_katalog_schwellen.py:295-312` (`test_ac8_dewpoint_and_sunshine_pill_stay_neutral`); in `tests/tdd/test_2799_s7a1_ampel_ableitung.py` Golden-Fixtures `tests/fixtures/s7a1_ampel/*` (14 Dateien) und die „ohne Aktivierung“-Gegentests (:439, :526, :532, :611 `HEUTE_GETOENT_STUNDENTABELLE`); `tests/helpers/metrik_listen_scan.py:298-302` (Register; neue Konstante muss eingetragen werden).

## Existing Specs
- Gesamt-Spec `docs/specs/modules/feat_2799_s7_ampel_weitere.md` (freigegeben), Teil-Spec S7a1 `docs/specs/modules/feat_2799_s7a1_ampel_ableitung.md`. S7a2 braucht eigene Teil-Spec (Lieferplan-Regel).
- Kanal-Formate: `docs/reference/sms_format.md:252,265`, `premium_sms_format.md:37` (verweist auf sms §3.2a), `telegram_format.md:55,153`, `renderer_email_spec.md:332-346`, `api_contract.md:862,2503`.

## Risks
1. **Datei-/LoC-Limit:** Produktivänderungen berühren `ampel.py`, `tokens/builder.py` (SU), `tokens/metrics.py` (CT/CL-Form), `narrow.py` oder Ausnahme-Mechanik (Sonnenstunden-Stunde), Validator → knapp an 5 Dateien. Ggf. Telegram-Sonnenstunden über `faerbt_an`-Stelle lösen, um Dateien zu sparen.
2. **Sonnenstunden-DNI-Falle** in Stundentabelle und Telegram (falsche Orange-Färbung nachts) — muss durch Tests aus Nutzersicht abgesichert werden.
3. **Sichtbare SMS-Formatänderung** CT/CL, wenn nicht gegengesteuert; Zeichenbudget SMS ≤160.
4. **Mail-Inhalt ändert sich** → Renderer-Commit-Gate (Modus-Matrix-Test + Validator frisch grün), Validatoren `briefing_mail_validator.py` und `email_spec_validator.py` im Umfang.
5. **Alarm-Stummheit** ist doppelt gesichert, muss aber als Verhaltenstest (Alarm-Lauf ohne Versand) nachgewiesen werden (AC-4 bis AC-7).
6. Doku-Nachzug in vier Format-Referenzen + api_contract.

## Analysis

**Type:** Feature (Teil S7a2 der freigegebenen Gesamt-Spec, sichtbare Änderung in allen vier Kanälen).

### Affected Files (Change Type)

| Datei | Änderung | LoC (Schätzung) |
|---|---|---|
| `src/app/ampel.py` | MODIFY: vier ids in `AMPEL_LESER`; `sunshine` in `AMPEL_BESTANDSAUSNAHMEN["stundentabelle"]`; neue Stelle `"telegram_stunde": {"sunshine"}` | ~10 |
| `src/output/tokens/metrics.py` | MODIFY: `_peak_per_ampel_stufe` nimmt optional `stufe_fn`; `render_threshold_peak_value` reicht sie durch (Einfach-Form `CT:SCT@10` bleibt) | ~12 |
| `src/output/tokens/builder.py` | MODIFY: SU-Token (:576-588) wertet `ampel_stufe` des Tageswerts aus | ~10 |
| `src/output/renderers/narrow.py` | MODIFY: :627 `hat_ampel` → `faerbt_an("telegram_stunde", …)`; in `_overview_line` Sonnenstunden-Tagessumme (`_sunny_hours`) gegen Ampel prüfen | ~25 |
| `.claude/hooks/briefing_mail_validator.py` | MODIFY: `_AMPEL_SPALTEN` aus `faerbt_an("stundentabelle", …)` ableiten | ~10 |
| Tests (nicht im Limit) | NEU `tests/tdd/test_2799_s7a2_ampel_aktivierung.py` (je Kanal über echte Renderer, Alarm-Lauf ohne Versand, Sonnenstunden nachts nicht orange, CT-Form, SU); ANPASSEN `tests/tdd/test_renderer_katalog_schwellen.py:295-312`, `tests/tdd/test_2799_s7a1_ampel_ableitung.py` + Goldens `tests/fixtures/s7a1_ampel/*` (`GOLDEN_S7A1_SCHREIBEN=1`), ggf. `tests/helpers/metrik_listen_scan.py` (neue Stelle) | – |
| Docs | `docs/reference/sms_format.md` (:252, :265), `premium_sms_format.md`, `telegram_format.md` (:55, :153), `renderer_email_spec.md` (:332-346), `api_contract.md` (:862, :2503 + Changelog) | – |

Keine Änderung nötig (nur Tests): `email/html.py`, `email/compare_html.py` (laufen schon über `faerbt_an`), Orte-Stunden `_hour_zeilen` (sunshine dort über `HOURLY_EXCLUDED_METRIC_IDS` gesperrt; cloud/dewpoint werden gewollt gefärbt), Ausblick `outlook.py:463` (färbt Tageswerte mit), `email_spec_validator.py` (`_soll_ampel_orte` hängt an `ampel_zeilen`).

### Scope / Risk
5 Produktivdateien, ~67 LoC → im Limit. Risiko **mittel-hoch** (Mail-Inhalt, SMS-Format, Validator-Ausweitung). Risiko 6. Datei: falls der Validator für den Import von `src.app.ampel` `_soll_aus_konfiguration.py` anfassen muss → dann Validator-Ableitung prüfen, ggf. Importpfad im Validator selbst lösen.

### Technical Approach
1. **Aktivierung** über `AMPEL_LESER`; Sonnenstunden nur Tageswert über die vorhandene Ausnahme-Mechanik (kein zweiter Mechanismus): ausgenommen in `stundentabelle` und neuer Stelle `telegram_stunde`; Pille, Orte-Übersicht (`sunny_hours`), Ausblick, SMS-SU färben den Tageswert.
2. **Telegram-Tageswert Sonnenstunden** (Befund Plan-Agent: heute keine Tagesfärbung in Telegram, nur DNI-Stundenzeilen): `_overview_line` prüft die Tagessumme gegen die Ampel → Marke wie bei anderen Tageswerten.
3. **SMS/Premium-SMS-Semantik** = bestehende Ampel-Form `_peak_per_ampel_stufe`: Wert erst ab Gelb, `@hh` der ersten gelben Stunde, Spitze in Klammern, sonst `-`.
4. **Alarm** bleibt stumm (zwei Sperren: `AMPEL_FELDER` ohne die vier, `alarm_ab=nie` in allen Vorlagen) → nur Verhaltenstest, keine Codeänderung.

### Tech-Lead-Entscheidungen (Formatfragen, PO delegiert sie laut Memory „PO delegiert Formatfragen“)
- **CT/CL:** Einfach-Form bleibt (`CT:SCT@10`, bei Verschlechterung `CT:SCT@10(OVC@14)`), Zeitpunkt = erste gelbe Stunde nach Ampel (Spec-Empfehlung Z. 146).
- **DP und SU:** folgen der bestehenden SMS-Ampel-Form aller Ampel-Metriken (W, G, R, PR): an Tagen unter Gelb `DP:-` / `SU:-`, sonst Wert (DP mit `@hh` und Spitze, SU als Tageswert ohne Stunde, z. B. `SU:0`). Begründung: Kanal-Parität (Mail/Telegram heben dieselben Tage hervor) und einheitliche Lesart „nur Auffälliges steht im Token“; bewusste sichtbare Änderung gegenüber heute (`SU:8`, `DP:19@14`), wird in `sms_format.md` dokumentiert und im PO-Briefing genannt.
- **Validator:** volle Ableitung aus `faerbt_an("stundentabelle", …)` (AC-18 verlangt Drift-Freiheit), dadurch zusätzlich temperature und visibility geprüft; Lauf gegen frisch gerenderte Mail vor Push, Fehlalarme (Sicht-Einheit, Wolken-Symbolform) im Validator beheben.

### Dependencies
S7a1 (gemergt). Folge-Teile S7a3, S7b nutzen denselben Mechanismus. Renderer-Commit-Gate (Modus-Matrix + Validator frisch grün) gilt.

### Open Questions
Keine offenen Produktfragen: Färbung, Grenzen und Alarm-Verhalten sind in der freigegebenen Gesamt-Spec entschieden; Formatfragen entscheidet der Tech Lead (oben).

### Reihenfolge
Teil-Spec → RED-Tests je Kanal → `ampel.py` → `metrics.py` → `builder.py` → `narrow.py` → Validator + Lauf gegen frische Mail → Goldens regenerieren und prüfen → Docs → Adversary mit Mutationen (Sunshine-Ausnahme entfernen, `stufe_fn` weglassen, SU-Ampel weglassen).

## Nachtrag RED-Phase (2026-11-28)
- **Token-Schreibweise:** Die Spec schreibt `DP:-`, `SU:0`, `SU:-`; das echte Format dieser Kürzel hat keinen Doppelpunkt (`sms_format.md` §3.2a). Maßgeblich und getestet: `DP-`, `SU0`, `SU-`, Null-Form CT `CT-`; CT/CL-Einfach-Form behält den Doppelpunkt (`CT:SCT@10`). Doku-Nachzug in dieser Schreibweise.
- **Exakte Erwartungen aus dem Code:** AC-2 `CL:SCT@4(BKN@10)`, AC-3 `DP17@4(19@10)` (erste gelbe Stunde = Beginn Tagesfenster 04).
- **Telegram-Sonnenstunden:** Tageswert orange → SU-Zeile mit `@`; grüner Tag → kein `@`; nie `@` an stündlichem 0.0.
- **Kippende Bestandstests** (in /50-implement anpassen): `test_renderer_katalog_schwellen.py::test_ac8_dewpoint_and_sunshine_pill_stay_neutral`; in `test_2799_s7a1_ampel_ableitung.py` die Goldens ac22 trip/orte, `test_naht_pille_ohne_aktivierung_neutral`, `test_naht_sms_ohne_aktivierung_unveraendert`, `test_naht_telegram_paritaet_taupunkt_als_ampelmetrik`, `test_ratsche_ausnahmen_benannt_und_teilmenge_der_leser`, `test_ratsche_faerbt_an_liest_leser_zur_laufzeit`, `test_ratsche_stundentabelle_heute_getoente_menge`, `test_ratsche_stundentabelle_toenung_folgt_faerbt_an`; Goldens `tests/fixtures/s7a1_ampel/*` (`GOLDEN_S7A1_SCHREIBEN=1`); ggf. `tests/helpers/metrik_listen_scan.py`.
- Die neue Testdatei importiert private Helfer aus `test_2799_s7a1_ampel_ableitung.py` und `test_einstellung_gleich_mail_validatoren.py` — beim Anpassen erhalten.
- AC-11: `email_spec_validator.py` läuft erst in `/e2e-verify` gegen Staging; Kern-Test prüft den Orte-Renderer direkt.
