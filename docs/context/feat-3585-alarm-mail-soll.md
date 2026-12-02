# Context: feat-3585-alarm-mail-soll

## Request Summary

Issue #3585 (Befund aus #3256 Abschnitt 4, von #3260 nicht abgedeckt): Alarm-Mails werden an der echt
zugestellten Staging-Mail nicht inhaltlich gegen die Einstellung geprüft. Der Abweichungs-Alarm
(`X-GZ-Mail-Type: deviation-alert`) wird übersprungen, Radar- und amtliche Warn-Mail nur auf Struktur.
Ziel: Soll-Prüfung für Alarm-Mails (Trip und Orte, inkl. Abweichungs-Alarm) analog zu den
Briefing-Validatoren; Soll **von Hand aus der Tabelle**, nicht aus Produktlisten (#3260 T6, Pflicht-Nachtrag
„Einzige zulässige Ausnahme").

## Related Files

| Datei | Relevanz |
|---|---|
| `.claude/hooks/briefing_mail_validator.py` | Trip-Briefing; überspringt `deviation-alert` bei :1361–1368 (Exit 1, `skipped`). Muster für IMAP (`_open_test_imap` :1517), `_mail_trust`, `fetch_latest_message` :1455, CLI :1602, `--konfig`/`--ampel-werte`, `pruefe_soll` :1292 |
| `.claude/hooks/email_spec_validator.py` | Orts-Vergleich; nimmt nur `compare` (:147, :255–270), Ampel-Soll `_soll_ampel_stunden` :1772 |
| `.claude/hooks/radar_alert_mail_validator.py` | nur `radar-alert`, Struktur P-1..P-4; anderer Typ ⇒ stilles Exit 0 (:145–150) |
| `.claude/hooks/official_alert_mail_validator.py` | nur `official-alert`, Struktur/Textbausteine; anderer Typ ⇒ Exit 0 (:306–310) |
| `.claude/hooks/_soll_aus_konfiguration.py` | Soll aus rohem Trip/Preset-JSON; importiert Produktlisten (:84–104) — verletzt T6; Hand-Ampelstufen `ampel_grenzen`/`ampel_stufe` :912–950 |
| `.claude/hooks/_validator_log.py` | Log-Ablage `*_<kind>_validation.yaml` |
| `.claude/hooks/renderer_mail_gate.py` | Alarm-Renderer (`alert/render.py`, `hours.py`, `project.py`, `model.py`, :60–62) brauchen nur Radar-Nachweis (:255, :547–550) — Lücke |
| `src/output/renderers/alert/render.py` | `render_email` :1599–1730, Onset-only :565–585, `_hour_lines` :1531, `_hours_html` :1554–1583, `_ampel_satz`/`_farbpaar` :246–258 |
| `src/output/renderers/alert/hours.py` | `affected_hours` :119–154, `MAX_ROWS=6`, `format_cell` :157 (über Briefing-`fmt_val`), `mode_for` :183 (Default raw) |
| `src/output/renderers/alert/model.py` | `AlertHourRow`, `AlertEvent.hours/hours_range/hours_capped`, `AlertMessage.ampel` |
| `src/services/notification_service.py` | Trip: `send_deviation_alert` :1186–1256, `_alert_format_modes` :672 (setdefault morning/evening :693), `_alert_indicator_keys` :704, `_alert_kanal_metriken` :655; Orte: `send_multi_location_deviation_alert` :1283–1355 |
| `src/services/compare_alert.py` :504, `src/services/alert_channel_texts.py` :64–77 | Orte-Alarm, heute ohne `format_modes` ⇒ immer roh |
| `src/app/ampel.py` :228 `resolve_ampel` | Ampel-Auflösung (Produkt; Validator darf sie nicht nutzen) |
| `src/services/alert_test_service.py`, `api/routers/briefings_test_alert.py:68` | Test-Alarm (#3441), echter Weg mit `[TEST]`, Werte 1,2 × Schwelle |
| `src/services/staging_weather_anchor.py`, `api/routers/internal.py:313` | Wetter-Anker (#2244) für echte Abweichung auf Staging; Runbook `docs/runbooks/staging_pruefkonto_seed.md:123–200` |
| `.claude/tools/staging_mail_pruefen.py`, `scripts/send_gate_test_mails.py` | kennen kein `deviation` (`--typ trip|compare|beide`; `--only official|briefing|compare|radar`) |
| `.claude/commands/e2e-verify.md` :93–127, :189–209 | kein Deviation-Weg dokumentiert |
| `docs/reference/mail_validators.md` | :86–97 Kopf-Tabelle, :539–594 Handtabelle/T6, :816 falsche Aussage (compare = No-Op Exit 0, tatsächlich Exit 1) |
| `tests/tdd/test_feat_3260_tabelle_form_je_stelle.py:135–154` | echte Handtabelle `SOLL` (T6), ohne Alarm-Zeilen |

## Existing Patterns

- Validator-Grundgerüst (IMAP-Test-Postfach, Absender-/DKIM-/Alter-Vertrauen, `--eml`, `--lang`, `--to-contains`,
  `--subject-contains`, Exit 0/1/2, YAML-Log) in `briefing_mail_validator.py` und `radar_alert_mail_validator.py`.
- No-Op ≠ Bestanden: `tests/tdd/test_briefing_validator_noop_not_pass.py` (u. a. :81 für deviation-alert).
- Hand-Soll nach T6: `SOLL`-Tabelle in `test_feat_3260_tabelle_form_je_stelle.py`; `soll_form` :273–292 und
  Ampelstufen in `_soll_aus_konfiguration.py`.
- Fachliches Soll der Alarm-Stundenzeilen: `docs/specs/modules/feat_1737_alarm_stundenzeilen.md` (AC-1..AC-14).

## Dependencies / Dependents

- Upstream: Alarm-Renderer, `notification_service` (Form-/Indikator-Auflösung), `resolve_ampel`, Test-Alarm-Endpunkt,
  Wetter-Anker.
- Downstream: `/e2e-verify` (Alarm-Pfade), `renderer_mail_gate.py` (Nachweis für Alarm-Renderer-Commits),
  `staging-validator`-Agent, Doku `mail_validators.md`.
- Verwandt: #3260 Schritt 2 (AC-2.3: Orte-Alarm folgt Roh/Einfach — **noch nicht geliefert**, Orte-Alarm heute
  immer roh), #3090 (Kanal-Parität Telegram/SMS/Premium-SMS), ADR-0127 „Ein Katalog, eine Verarbeitung".

## Existing Specs

- `feat_1737_alarm_stundenzeilen.md` (Stundenzeilen im Alarm), `feat_3260_s1d_validator_eine_form.md`,
  `feat_3260_s1d2_validator_ampelfarbe.md`, `feat_3260_s1e_pruefkatalog_erwartete_form.md` (T6). Keine Spec zu #3585.

## Risks & Considerations

1. Trip und Orte teilen den Kopf `deviation-alert`; Kontext nur über Betreff/Überschrift oder CLI (`--kontext`)
   erkennbar. Neuer Kopf wäre Renderer-Änderung (löst Renderer-Gate aus).
2. Betroffene Stunden sind datenabhängig (Anker vs. frische Reihe, Kappung auf 6 Zeilen nach Stärke). Ohne
   Rohwerte lässt sich nur Form prüfen; Werte/Farbe brauchen Eingabe à la `--ampel-werte` oder den Test-Alarm
   mit bekannten synthetischen Werten.
3. Trip-Form-Regel im Alarm (erste Form über morning/evening, abgewählte Zeilen zählen mit) muss von Hand
   nachgebildet werden — oder als Befund gemeldet, falls fachlich falsch.
4. Orte-Alarm ist heute immer roh, #3260 AC-2.3 verlangt künftig Roh/Einfach: Validator-Soll muss das jetzige
   Verhalten prüfen und beim Liefern von AC-2.3 umgestellt werden (oder AC-2.3 gleich mitliefern — Scope-Frage).
5. Radar-/Official-Validator bestehen fremde Mailtypen still (Exit 0) — widerspricht „No-Op ≠ Bestanden".
6. Renderer-Gate akzeptiert für Abweichungs-Alarm-Renderer einen Radar-Nachweis.
7. Kein Staging-Sendeweg für deviation in den Gate-Werkzeugen; `/e2e-verify` muss ihn bekommen.
8. Validator-Code ist Hook-/Gate-Code ⇒ Adversary-Risiko hoch (≥2 Runden).

## Analysis

### Type
Feature (Prüfwerkzeug / Mail-Validator). #3585 ist jetzt Epic; dieser Workflow liefert **S1 = #3625**.
Folge-Scheiben: #3626 S2 Staging-Auslösung + /e2e-verify, #3627 S3 Renderer-Gate + kein stilles Bestehen bei
fremdem Mailtyp (Radar/Official), #3628 S4 Radar-/Warn-Mail gegen Einstellung.

### Affected Files (S1)
| Datei | Change | Zweck |
|---|---|---|
| `.claude/hooks/deviation_alert_mail_validator.py` | CREATE | Prüfer: IMAP/`--eml`, `--konfig`, `--kontext trip|vergleich` (Rückfall: Betreff), `--lang`, `--to-contains`, `--subject-contains`, Alter; Exit 0/1/2; Log `deviation_alert_validation` via `_validator_log.place_exclusively`. Muster: `radar_alert_mail_validator.py` |
| `tests/fixtures/mail/deviation_alert_de.eml`, `deviation_alert_en.eml` (+ ggf. Orte-/Einfach-Varianten) | CREATE | echte Renderer-Ausgabe als Prüfmail |
| `tests/tdd/test_deviation_alert_mail_validator.py` | CREATE | Verhalten: gute Mail besteht, verfälschte Form/Farbe/Ereignismenge rot, fremder Typ kein Bestehen, zwei Nutzer |
| `tests/tdd/test_validator_log_unique_filenames.py` (:60-63, :169-178), `test_validator_log_shared_repo_path.py` (:42-45), `test_validatoren_lang_pflicht.py` (:41-46) | MODIFY | Registrierung des neuen Prüfers |
| `docs/reference/mail_validators.md` | MODIFY | neuer Abschnitt; :93 „vier"→„fünf"; Fehler :816 (compare-No-Op ist Exit 1) korrigieren |
| `.claude/hooks/briefing_mail_validator.py` :1371 | MODIFY (Text) | Meldung „erwartet … deviation-alert" bereinigen, Verhalten unverändert |

### Was S1 prüft (Soll von Hand, T6)
1. **Struktur:** je Ereignis Kopfzeile; Stundenzeilen `HH:MM | alt → neu` (ohne Anker nur `neu`), ≤ 6 Zeilen,
   zeitlich aufsteigend, Hinweiszeile bei Kappung; Kopf „Stunden (vorher → jetzt)" nur mit Anker.
2. **Form je Metrik** (render.py:1531-1583, hours.py:157-183): Trip nach `display_config` (Morgen-Stelle gewinnt,
   explizites `format_mode` > `use_friendly_format=False` → Roh > Katalog-Standard — Standardform je Metrik von Hand
   abgeschrieben); HTML Einfach = Ampelpunkt-`<span>`, Roh = Zahl (Sonderfall Roh + `use_friendly_format=True` +
   ampelfähig = Zahl + Punkt); Text = Wort/Zahl ohne Punkt. Orte: immer Roh ohne Punkt (bis #3260 AC-2.3).
3. **Kopfzeilen-Ampel** (`_ampel_satz`, render.py:246-258): Zahl + Farbwortpaar „gelb → orange"; Stufe aus
   handgeschriebener Grenztabelle (Metrik × Vorlage, ADR-0106: `ampel.template` > `preset_name` > Profil > allgemein;
   Abo-Abweichungen `metrics[mid].lower/upper`), oben `>=`, unten `<`, schärfere Seite gewinnt.
   **Nicht** `_soll_aus_konfiguration.ampel_grenzen` nutzen (importiert `AMPEL_TEMPLATES`, :101).
4. **Ereignis-Menge:** Labels ⊆ aktive Alarmregeln (Trip `alert_rules` enabled) bzw. Alarm-Stufen (Orte
   `metric_alert_levels`/Standard), Metriken ohne Regel = Fehler.

### Grenzen (dokumentieren)
- Stundenpunkt-Farbe bei Einfach nicht prüfbar (Punkt ohne Wert, metric_format.py:318-334); Stundenwerte live.
- Test-Alarm (`[TEST]`) liefert deterministische Kopfwerte (1,2 × Schwelle), Stunden aus Live-Reihe (0–6).

### Scope / Risk
~250–300 LoC Prüfcode (Hook) + Tests/Fixtures; LoC-Grenze 250 → knapp, ggf. `loc_limit_override` begründet
oder Grenztabelle schlank halten. Risiko: Hook-/Gate-Code ⇒ Adversary hoch (≥ 2 Runden). Kein Produktcode,
kein Renderer → Renderer-Gate nicht ausgelöst; Deploy-Wirkung nur Werkzeug.

### Dependencies
Bestehende Tests, die den Briefing-Prüfer für `deviation-alert` ablehnen lassen (test_issue_816 :602-667,
test_briefing_validator_noop_not_pass :81-97), bleiben unverändert.

### Open Questions
Keine Produktfrage: Umfang folgt Issue + T6; Morgen-gewinnt-Regel als Nebenbefund (#1199) vermerkt,
Orte-Roh folgt freigegebenem #3260-Plan (AC-2.3 später).
