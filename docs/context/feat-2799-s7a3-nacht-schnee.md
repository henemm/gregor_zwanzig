# Kontext: #2799 S7a3 – Nacht-Tiefsttemperatur und Schneehöhe färben

Workflow `feat-2799-s7a3-nacht-schnee` · Branch `feat/2799-s7a3-nacht-schnee` (von `origin/main` @ 8df599665, S7a2 gemergt) · Gesamt-Spec `docs/specs/modules/feat_2799_s7_ampel_weitere.md` (freigegeben), Lieferplan-Zeile S7a3.

## Request Summary

Teil S7a3 des Lieferplans: `temperature_night` (Nacht-Tiefsttemperatur) und `snow_depth` (Schneehöhe absolut, je Vorlage) werden nach der Vorlagen-Ampel gefärbt, in allen vier Kanälen (E-Mail Trip/Orte, Telegram, SMS, Premium-SMS). Zugeordnete ACs der Gesamt-Spec: AC-2, AC-3 (Färbung), AC-15 (nur Färbung; Alarm folgt S7c2), AC-23. Alarm ist NICHT Teil (S7c2).

## Muster aus S7a2 (commit bf5703056)

Aktivierung = id in `AMPEL_LESER` (`src/app/ampel.py:291`); Stellen fragen `faerbt_an(stelle, id)` (`AMPEL_LESER` minus `AMPEL_BESTANDSAUSNAHMEN[stelle]`). Sonderfälle je Kanal: SU-Token (`builder.py:584-587`, Wert erst ab Gelb, sonst `-`), Telegram-Tageswert (`narrow.py:613` `_sonnen_tageswert`, sunshine-spezifisch), Validator `_AMPEL_SPALTEN` handgepflegt (`briefing_mail_validator.py:1143`) mit Gleichheitsratsche (`test_2799_s7a2_ampel_aktivierung.py:816`).

## Related Files / Befund je Metrik

### `snow_depth` (`metric_catalog.py:748`, SMS `SD`, Tageswert = max)
| Stelle | Heute | Nach Aufnahme in `AMPEL_LESER` |
|---|---|---|
| Trip-Mail Stundentabelle | `html.py:517-526`, `:665`; Text `helpers.py:880` (`0` → „–“) | färbt automatisch; Risiko: „–“-Zelle (0 cm) bekäme rot unter Skitouren |
| Trip-Mail Pille | keine (`_PILL_CATALOG_ORDER` `helpers.py:1532`) | keine Pille – bleibt so |
| Orte-Übersicht | Zeile `snow_depth_cm` `compare_html.py:357`, generische Stufe `:470-479` | automatisch |
| Orte-Stunden / Ausblick | `compare_html.py:501` (`hat_ampel`), `outlook.py:463` | automatisch |
| Telegram Trip | `_overview_line` `narrow.py:654` (`faerbt_an("telegram_stunde")`, unten → `min_hour`) | automatisch |
| Telegram Orte | `comparison.py:747`, Marke nur `STUNDEN_MARKE` | unverändert (wie S7a2) |
| SMS/Premium-SMS | `_wintersport` `builder.py:366-394`, kein `ampel`, nur totes `spec.threshold` | **Code nötig**: `ampel` durchreichen, Stufe auswerten; Format-Entscheid (Null-Form `SD-` vs. Wert immer) |

Schwellen nur unten (Skitouren 15/30/50, Wintersport 10/20/40), übrige Vorlagen ohne Grenze → `severity_for` = None (neutral). Tageswert = max: SMS/Orte-Übersicht bewerten den besten Wert des Tages.

### `temperature_night` (`metric_catalog.py:193`, `TN`, SMS `N`)
- Wert: Skalar `day_window.night_temp_min_c` (`day_window.py:303`, min `t2m_c` Ankunft–06:00), nicht `temp_min_c`, keine Stunde.
- Trip-Mail: nur als Untergrenze im Zusammenfassungssatz (`compact_summary.py:88, 335`), ungefärbt; aus Stundentabelle ausgeschlossen (`helpers.py:97`, `FENSTER_METRIC_IDS` `metric_catalog.py:1298`). **Keine Stelle, die eine Farbe tragen kann.**
- Orte-Mail: keine Übersichtszeile, aus Stunden ausgeschlossen (`compare_hourly_metric_ids.py:60`); Orte-SMS schaltet `N` aus (`orte_sms.py:47`).
- Telegram: `narrow.py:952-959` feste Zeile `TN {val:.1f}` ohne Ampel; bei aktiver `temperature` als Untergrenze der T-Zeile (`narrow.py:644-656`, `lo_is_night`, ohne Marke).
- SMS: `builder.py:430` `("N", night_temp_min_c, …)` ohne Metrik/Stunde; `N` nicht in `SMS_SYMBOL_BY_METRIC`.
- Ampel: beidseitig möglich (Skitouren/Wintersport unten −25/−18/−12, oben 0/2/5); `severity_from_thresholds` (`metric_format.py:160-190`) und `ampel_seite/ampel_schaerfe` (`ampel.py:398-430`) können beidseitig.

## Existing Patterns
- Tageswert-Färbung SU (S7a2), Pillen-Stufe `_pille_ampelton`, generische Orte-Stufe `build_cv2_metrics`.
- `wind_chill_night` (`FN`/`TFN`) bleibt ungefärbt (keine Vorlagenzeile) – Asymmetrie zu `N`.

## Dependencies / Dependents
- Validatoren: `briefing_mail_validator.py:1143` (`snow_depth` aufnehmen; `temperature_night` in `AMPEL_BESTANDSAUSNAHMEN["stundentabelle"]`, nicht in `telegram_stunde`), `email_spec_validator.py` / `_soll_aus_konfiguration.py:1014` `_ORTE_AMPEL` (Lücke seit S7a2 auch für Wolken/Taupunkt/Sonne).
- Kippende Tests: `test_2799_s7a1_ampel_ableitung.py` (:59, :69, Goldens :382/:389, Fixture `snow_depth_cm=25`, `tests/fixtures/s7a1_ampel/*`), `test_2799_s7a2_ampel_aktivierung.py:729`, SD-Tokens (`test_token_builder.py:285-311`, `test_sms_golden.py`, `test_text_report_golden.py`, `test_sms_fidelity_preview.py:443`, `test_avalanche_report_sms.py:211`), `N` in `test_kuerzel_eindeutig.py`, Golden-Sätze `tests/golden/trip_briefing_aufbau/*`, `golden_3237`.
- Docs: `sms_format.md` (§3.2 :156-175, Wintersport-Tabelle :466, Changelog), `telegram_format.md` (:55), `renderer_email_spec.md` (:413, :347), `premium_sms_format.md:37`, `api_contract.md` (:2503).

## Existing Specs
`feat_2799_s7_ampel_weitere.md` (Gesamt), `feat_2799_s7a1_ampel_ableitung.md`, `feat_2799_s7a2_ampel_aktivierung.md`, `feat_2792_s1_profil_ampel.md` (Ampel-Stammdaten).

## Risks
1. `temperature_night` hat in Trip-Mail, Orte-Mail keine farbtragende Stelle → neue Anzeige-Stelle nötig (Pille? Orte-Zeile?) – Umfang/Datei-Limit (≤5 Produktivdateien) gefährdet; ggf. Schnitt S7a3a (snow_depth) / S7a3b (temperature_night).
2. Telegram-T-Zeile bewertet die Untergrenze heute nicht nach Nachtwert.
3. SMS-Null-Form für `N`/`SD` (SU-Muster) ist sichtbare Formatänderung → Tech-Lead-Entscheid in der Teil-Spec (PO delegiert Formatfragen).
4. 0 cm Schneehöhe als „–“ mit roter Zelle.
5. Orte-Telegram färbt nicht (Bestand S7a2) – Parität AC-23 im Blick behalten.

## Analysis

**Type:** Feature (Teil-Aktivierung der Ampel, Gesamt-Spec freigegeben)

### Tech-Lead-Entscheid: Schnitt
S7a3 passt nicht in einen Teil (alles zusammen 7–8 Produktivdateien > Limit 5). Schnitt:
- **S7a3a (dieser Workflow): Schneehöhe** – 3–4 Produktivdateien, ca. 30 LoC.
- **S7a3b (Folge-Workflow): Nacht-Tiefsttemperatur** – braucht einen neuen sichtbaren Träger in der Trip-Mail (Pille „Nacht"); das ist ein **PO-Entscheid**, vor der S7a3b-Spec per AskUserQuestion einzuholen (Varianten: Pille neu vs. AC-15 für Mail zurücknehmen). Dazu Telegram TN-Zeile auch bei aktiver `temperature` ab Gelb, SMS-Zuordnung `N`. Der Nachtwert wurde vom PO am 2026-08-03 bewusst als eigene Wahl gefordert (Zelt vs. Hütte) → Null-Form `N-` ausdrücklich vorlegen.
- **Befund gegen Gesamt-Spec:** `temperature_night` ist im Orte-Vergleich weder wählbar noch sichtbar (`compare_metric_catalog.py:106` fehlt, `compare_hourly_metric_ids.py:60` Ausschluss, `orte_sms.py:47` `_IMMER_AUS`). AC-15/AC-23 („Trip und Orte") gelten für diese Metrik nur für Trip; in der S7a3b-Teil-Spec festhalten.

### Affected Files (S7a3a)
| Datei | Change | Inhalt |
|---|---|---|
| `src/app/ampel.py` | MODIFY | `"snow_depth"` in `AMPEL_LESER` |
| `src/output/tokens/builder.py` | MODIFY | `ampel` an `_wintersport` (Aufruf ~`:618`) durchreichen; SD-Regel C |
| `.claude/hooks/briefing_mail_validator.py` | MODIFY | `_AMPEL_SPALTEN` + `snow_depth` |
| `.claude/hooks/_soll_aus_konfiguration.py` (o. ä., `_ORTE_AMPEL` :1014) | MODIFY optional | `snow_depth` in Orte-Ampelzeilen |
| Tests | CREATE/MODIFY | neue `tests/tdd/test_2799_s7a3_schneehoehe.py`; kippend: `test_token_builder.py:285-311` (SD180 bleibt bei Vorlage ohne Grenze!), `test_2799_s7a1_ampel_ableitung.py` (Fixture `snow_depth_cm=25`, Goldens), `test_2799_s7a2_ampel_aktivierung.py:729/:816`, `test_sms_golden.py`, `test_avalanche_report_sms.py:211`, Goldens `tests/golden/trip_briefing_aufbau/*` |
| Docs | MODIFY | `sms_format.md` (Wintersport-Tabelle :466, Changelog), `premium_sms_format.md:37`, `renderer_email_spec.md` (:347/:413), `telegram_format.md` falls SD-Marke erwähnt |

### Technical Approach (S7a3a)
1. `snow_depth` in `AMPEL_LESER` → färbt automatisch: Trip-Stundentabelle (`html.py:517-526`), Orte-Übersicht (`compare_html.py:470-479`), Orte-Stunden/Ausblick (`hat_ampel`/`severity_for`), Telegram-Trip `@h`-Marke (`narrow.py:654`, unten → Stunde des Minimums). Orte-Telegram unverändert (nur `STUNDEN_MARKE`, wie S7a2).
2. **SMS/Premium-SMS Regel C (Tech-Lead, Formatfrage delegiert):** `SD` zeigt den Wert, wenn die Vorlage für Schneehöhe keine Grenze hat ODER die Stufe gelb oder schlechter ist; sonst Null-Form `SD-`. Begründung: nur Skitouren/Wintersport haben Grenzen; reiner SU-Stil würde `SD` in allen übrigen Vorlagen dauerhaft ausblenden. Kein `@h` (Tageswert = max).
3. Tageswert = Tagesmaximum (`snow_depth_cm`, Aggregation max) – bleibt.
4. 0 cm: Text „–“ (`helpers.py:880`), Zelle unter Skitouren rot (fachlich korrekt: 0 < 15); prüfen, dass kein `if val`-Guard die 0 vor der Tönung verschluckt. `None` bleibt neutral.
5. Alarm unverändert (S7c2).

### Scope/Risk
~30 LoC Produktiv, 3–4 Dateien. Risiko mittel: sichtbare SMS-Formatänderung nur unter Skitouren/Wintersport; Mail-Inhalt (Stundentabelle) ändert sich → Renderer-Commit-Gate, Validator `briefing_mail_validator.py` und `email_spec_validator.py` in `/e2e-verify`.

### ACs (aus Gesamt-Spec, für S7a3a)
AC-2 (Skitouren 25 cm → orange, alle Kanäle), AC-3 (Allgemein 80 cm → neutral, kein Alarm), AC-23 (Parität für Schneehöhe Trip+Orte).

### Open Questions
Keine für S7a3a. Für S7a3b: PO-Entscheid Pille „Nacht" (siehe oben).

## Stand nach TDD RED (Übergabe)
- RED-Commit 64c7a57e2: `tests/tdd/test_2799_s7a3a_schneehoehe.py`, 19/29 rot (AC-1,2,3,5,6,8,9,10,11,13), Artefakt registriert, mark-red gesetzt; Phase `phase6_implement`.
- Telegram-Soll: `SD 25@10-60` (Marke an Stunde des Minimums, unten-Seite).
- Fixture-Hinweis: Trip-SMS liest `segment.aggregated.snow_depth_cm`; Tests setzen ihn auf das Stundenmaximum; kürzere Metrikliste wegen 160-Zeichen-Budget.
- `faerbt_an("pille","snow_depth")` ist True, obwohl es keine Schneehöhen-Pille gibt (keine neue Ausnahme nötig).
- Kippende Bestandstests (s. Analysis) beim Umsetzen mit umstellen; Docs `sms_format.md`/`premium_sms_format.md`/`renderer_email_spec.md` nachziehen.
- Danach: S7a3b (Nacht-Tiefsttemperatur) braucht PO-Entscheid Pille „Nacht" per AskUserQuestion.

## Adversary F001 (Tech-Lead-Entscheid, 2026-11-28)
In Vorlagen ohne Schneehöhen-Grenze (allgemein, wandern usw.) trägt die Telegram-Trip-Zeile `SD` keine Spitzenmarke `@h` mehr (`SD 5-45@13` → `SD 5-45`). Folge von AC-7 („überall neutral“) und der Regel „Marke nur ab Gelb“ (S1c-4b); Verhalten bleibt. Dokumentiert in `docs/reference/telegram_format.md` 1.12. Die freigegebene Spec bleibt unverändert, weil AC-7 das Verhalten bereits festlegt (eine Spec-Ergänzung nach Freigabe hätte eine neue Freigabe erzwungen).
