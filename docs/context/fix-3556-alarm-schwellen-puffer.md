# Context: fix-3556-alarm-schwellen-puffer (Issue #3556)

## Request Summary

Ampel-Stufenwechsel-Alarm (#2793) flattert an der Farbschwelle: Prod 29.11.2026, Orts-Vergleich Handorf,
Niederschlag-Tagessumme 4,0 (Anker) → 5,0 („auf orange gestiegen“, Orange = 5 mm, Alarm ab Orange) →
4,95 („Entwarnung orange → gelb“). Anzeige rundet 4,95 auf „5,0“: Betreff „↓ Niedersch: 5,0 mm→5,0 mm“,
„Änderung 0,0 mm“. Dazu eine unbeschriftete Stundenzeile „19:00 1.6 → 0.4“ (Dezimalpunkt) unter der
Zeile „stärkste Stunde 16:00“.

Ziele laut Issue:
1. Stufenwechsel (Verschärfung UND Entwarnung) nur bei sichtbarer Bewegung über die Schwelle hinaus
   (Puffer/Hysterese je Metrik; Größe = Produktentscheidung).
2. Sicherheitsnetz: nie einen Alarm senden, dessen gerundete Von-/Bis-Werte gleich sind (alle vier Kanäle).
3. Stundenzeilen beschriften, Zahlen im DE-Format (Komma).

## Ursache (am Code bestätigt)

- `src/services/ampel_alarm.py:130-140` `_art`: Verschärfung = `rang_neu > rang_ref and rang_neu >= ab`,
  Entwarnung = `rang_ref >= ab and rang_neu < ab`. Keine Mindeständerung; nur „sprung“ prüft `feld.sprung`.
- `_ereignis` 149-163: `old_value/new_value` roh, `delta=neu-ref`, `threshold=feld.sprung or 0.0`.
- `_farbe` 114-127 über `metric_format.severity_from_thresholds` auf dem Rohwert.
- `_bezug` 143-146: Bezug = `last_reported_value` (sonst Anker) → nach Verschärfung bei 5,0 ist Bezug 5,0,
  4,95 fällt unter Orange → Entwarnung.

## Related Files

| Datei | Rolle |
|---|---|
| `src/services/ampel_alarm.py` | Kern: `_art`, `_ereignis`, `_bezug`, `AMPEL_FELDER` (Sprung je Feld) |
| `src/services/alert_preset.py:56-83` | `_PRESET_TABLE`, Spalte standard: Böen 20, Niederschlag 10, Tmin 5, Tmax 6, Wind 25, Neuschnee 8 |
| `src/app/metric_catalog.py:1861` `get_decimals`, `:1898` `format_metric_value` | Nachkommastellen je Metrik (precip=1, visibility=1, temp/wind/gust/snow=0) |
| `src/output/renderers/alert/render.py` | `_val_raw` 71, `_val` 90, `_val_delta` 103, `_num*` 114-149, `render_subject` 1359, `_datablock_single` 1438 (Ampel-Zeile 1460-1464 „Änderung …“), `render_email` 1587, `_ampel_satz` 246, `render_telegram` 1721, `_sms_token` ~1780-1839 (`int(round())` – 0 Nachkommastellen), `_hour_lines` 1531, `_hours_html` 1545 |
| `src/output/renderers/alert/hours.py` | `affected_hours` 118, `_is_affected` 67 (Stufenwechsel je Stunde, Fallback 101-102 alle Stunden mit n≠o), `format_cell` 153 |
| `src/output/renderers/alert/project.py:444` `_hour_fields` | ruft `affected_hours` mit `threshold=ch.threshold` |
| `src/output/renderers/email/helpers.py:758` `fmt_val` → `src/output/metric_format.py:94/137` `format_value(style="bare")` | Ursache Dezimalpunkt (`f"{v:.{d}f}"` ohne Locale) |
| `src/i18n/messages/de/alarm.json` (+ en) | `alarm.ampel.gestiegen/sprung/entwarnung` 85-87, `alarm.abweichung.staerkste_stunde` 48, `alarm.abweichung.betroffen` 49 |
| `src/services/trip_alert.py:1041-1048`, `src/services/compare_alert.py:876-886` | schreiben `last_reported_value` nach Zustellung |
| `src/services/deviation_alert_engine.py:329-338` | ruft `ampel_changes` (zweimal: mit State und mit `{}` für Unterdrückungsgrund), D4-Dedup 278 |
| `src/services/weather_change_detection.py:442` `_peak_occurred_at` | „stärkste Stunde“ (anderes Kriterium als Stundenzeilen) |

## Existing Patterns

- Sprung-Mindeständerung `feld.sprung` aus `_PRESET_TABLE` (D1 der Spec #2793) – Vorbild für einen
  metrikbezogenen Puffer.
- Rundung je Metrik zentral über `get_decimals` – Basis für „gerundet gleich“-Prüfung.
- DE-Zahlformat (Komma) über `format_metric_value` / ADR-0104; die Stundenzeile umgeht es.

## Dependencies / Dependents

- Trip-Alarm und Orts-Vergleich-Alarm teilen `DeviationAlertEngine` → `ampel_changes` (ADR-0021).
- Renderer ist ein Backend für alle vier Kanäle (ADR-0011); SMS/Premium/Telegram-Kurzform aus `_sms_token`.
- Vorschau (`alert_preview_hours.py`) nutzt dieselben Stundenzeilen.

## Existing Specs / ADRs

- `docs/specs/modules/feat_2793_s2_alarm_stufenwechsel.md`: Tabelle l.99/101 (Verschärfung/Entwarnung),
  D2 l.21 „Entwarnung nur beim Fallen unter Alarm ab“, AC-3 (50→35 orange→gelb), AC-4, AC-18 (vier Kanäle).
  Keine AC zu Mindeständerung/Hysterese → muss ergänzt werden (Spec-Änderung, kein stilles Abweichen).
- `docs/specs/modules/feat_1737_alarm_stundenzeilen.md`: AC-2/3 „gleiches Format wie Briefing“ (Ursache Punkt),
  AC-6, AC-7 (Kappung 6 + „betroffen“), AC-12 („nur Zeiten und Werte“ → Beschriftung berührt diese AC).
- Weitere: `fix_1861_1865_alarm_mail_klarheit.md`, `alert_render_foundation.md`, `fix_1703_s1_alert_renderer_matrix.md`;
  Format-Verträge `docs/reference/renderer_email_spec.md`, `sms_format.md` §3.4h, `telegram_format.md`, `premium_sms_format.md`.
- ADRs: 0106 (Profil-Ampel einzige Bewertung), 0013 (Alert-Threshold = Delta-Sensitivität), 0021, 0011, 0104.

## Tests

`tests/tdd/test_alarm_folgt_ampel_stufenwechsel.py`, `test_migration_2793_alarm_ab.py`, `test_2794_teil3_alarmquelle.py`,
`test_profil_ampel_kette.py`, `test_alert_change_urgency_grading.py`, `test_issue_917_alert_renderer.py`,
`test_alert_renderer_format_bugs.py`, `test_alert_hour_rows.py`, `test_alert_stundenzeilen_*.py`, `test_alert_preview_*.py`.

## Risks

- Hysterese ändert freigegebenes Verhalten von #2793 (D2) → Spec-Ergänzung + ggf. ADR-Nachtrag.
- Hysterese mit Bezug `last_reported_value`: Puffer muss sowohl Verschärfung als auch Entwarnung gelten,
  sonst bleibt Pendeln über 5,0/5,05 möglich.
- Unterdrückungsgrund-Lauf mit `{}` darf durch den Puffer nicht falsche Gründe melden.
- SMS-Token rundet auf ganze Zahlen (auch Niederschlag): „gerundet gleich“ muss je Kanal-Rundung oder
  einheitlich nach `get_decimals` entschieden werden — SMS kann „5→5“ zeigen, auch wenn Mail „4,4→5,0“ zeigt.
- Stundenzeilen-Format: Änderung an `fmt_val` würde Briefing-Mail mitändern → nur Alarm-Pfad anpassen.
- Puffergröße ist Produktentscheidung (PO): Kandidaten 10 % der Schwelle, halbe Sprung-Schwelle, oder
  „mindestens eine Anzeigeeinheit“ (z. B. 0,1 mm/1 °C/1 km/h).

## Analysis

**Type:** Bugfix (Verhaltensänderung an freigegebener Spec #2793 D2 → Spec-Ergänzung, ADR-0106-Nachtrag prüfen)

**Reproduktion (bug-intake):** `_ereignis` mit `resolve_ampel` (Vorlage allgemein, alarm_ab=orange, Niederschlag 1/5/10):
4,0→5,0→4,95→5,0→4,95 ⇒ verschaerfung, entwarnung, verschaerfung, entwarnung. Gleiche Lücke bei allen numerischen
AMPEL_FELDER (Böen 45/44,9, Wind 50/49,9, Tmax 31/30,9, Neuschnee 20/19,9, Tmin −5,1/−4,9, Sicht 999/1000 m, UV).
Gewitter diskret (echte Stufenwechsel). Ampel-Ereignisse umgehen `_filter_against_alert_state`
(deviation_alert_engine.py:316-318); Unterdrückungsgrund-Lauf mit `{}` (321-323) ruft dieselbe `_ereignis`.
SMS-Token `_sms_token` (render.py ~1811/1814) `int(round())` ⇒ echte Verschärfung 4,6→5,4 mm zeigt „5->5“ (SMS,
Premium-SMS, Telegram-Kurzform); Compare-Pfad mit `location_positions` zeigt nur Bis-Wert.

### Affected Files (Change Type)
| Datei | Change |
|---|---|
| `src/services/ampel_alarm.py` | MODIFY: `puffer` je AmpelFeld (feste Tabelle), `_farbe_hyst` (Hysterese relativ zum Bezugsrang), Aufruf in `_ereignis`, Rundungsnetz `round(ref,d)==round(neu,d)` ⇒ kein Ereignis (d=get_decimals) |
| `src/output/renderers/alert/render.py` | MODIFY: `_sms_token` Rundung nach `get_decimals` statt `int(round())`; Überschrift in `_hour_lines`/`_hours_html` |
| `src/output/renderers/alert/hours.py` | MODIFY: `format_cell` DE-Komma nur im Alarm-Pfad (fmt_val/Briefing unberührt) |
| `src/i18n/messages/{de,en}/alarm.json` | MODIFY: neuer Schlüssel `alarm.abweichung.stunden_kopf` |
| `docs/specs/modules/feat_2793_s2_alarm_stufenwechsel.md`, `feat_1737_alarm_stundenzeilen.md` | MODIFY: Nachtrag Hysterese / Überschrift+Komma (Verweis auf neue Spec) |
| `docs/specs/modules/fix_3556_alarm_schwellen_puffer.md` | CREATE |
| `docs/reference/sms_format.md` (§3.4h), ggf. `telegram_format.md`, `premium_sms_format.md` | MODIFY: Token mit Dezimalstelle bei Niederschlag |
| Tests `tests/tdd/test_alarm_folgt_ampel_stufenwechsel.py`, `test_alert_hour_rows.py`, neuer Test fix_3556 | MODIFY/CREATE |

### Technical Approach (Empfehlung Plan-Agent, übernommen)
1. **Hysterese in `_ereignis`, nicht in `_art`/`_farbe`:** neuer Rang des Neuwerts relativ zum Bezugsrang:
   ein höherer Rang r gilt erst bei `wert >= schwelle_r + puffer` (oben; unten gespiegelt), ein bisheriger Rang
   bleibt bis `wert < schwelle_r − puffer`. Symmetrisch für Verschärfung und Entwarnung. `old/new_value` roh,
   `stufe_von/bis` + Schwere aus Hysterese-Rängen. `_art` und Sprung-Logik unverändert. `{}`-Lauf sieht Puffer automatisch.
2. **Puffergröße = Produktentscheidung (PO).** Varianten (Schwellen Katalog: Niederschlag 1/5/10, Wind 30/50/70,
   Böen 30/45/60, Neuschnee 10/20/30, Tmax 28/31/34, Tmin 0/−5/−15, Sicht 2000/1000/500, UV 3/6/8):
   (a) 1 Anzeigeeinheit (0,1 mm/1 km/h/1 °C) – stoppt Handorf, pendelt weiter bei 5,1/4,9;
   (b) 10 % der Schwelle – Tmin bei 0 °C ohne Puffer (Konstruktionsfehler);
   (c) halbe Sprung-Schwelle (5 mm, 10–12,5 km/h) – verschluckt echte Alarme (4→9,9 mm), verworfen;
   (d) feste Werte je Metrik: Niederschlag 0,5 mm, Wind/Böen 3 km/h, Temperatur 1 °C, Neuschnee 1 cm, Sicht 100 m, UV 1
   – Empfehlung. Folge: Alarm „orange“ bei Niederschlag erst ab 5,5 mm, Entwarnung erst unter 4,5 mm.
   Klammer: Puffer ≤ 50 % des Abstands zur Nachbarschwelle. Gewitter: kein Puffer (unverändert).
   Ablage im Kern (`AmpelFeld.puffer`), NICHT in `_PRESET_TABLE` (Frontend-Parität).
3. **Sicherheitsnetz im Kern** (einheitlich, nicht je Kanal – sonst laufen Kanäle auseinander, ADR-0095):
   Verschärfung/Entwarnung mit gleich gerundeten Werten (get_decimals) ⇒ kein Ereignis.
4. **SMS-Token** nach `get_decimals` (Niederschlag „4.6->5.4“, +2 Zeichen; Metriken mit 0 Dezimalen byte-gleich).
   Zeichenbudget (Alarm 140, Premium 153) mit längstem Mehr-Orte-Token testen.
5. **Stundenzeile:** Überschrift `alarm.abweichung.stunden_kopf` (de „Stunden (vorher → jetzt)“, en „Hours (before → now)“)
   als erste Zeile in Text/Telegram bzw. `<tr><td colspan=2>` in HTML; DE-Komma in `hours.format_cell` nur bei
   `lang=="de"` für reine Zahlen. Briefing-Mail unverändert (Regressionstest).

### Scope / Risk
- ~270 LoC inkl. Tests, 6–8 Dateien. Risiko Verhalten hoch (Alarme kommen bewusst später, D2-Änderung), technisch mittel.
- Schnitt bei LoC-Limit: Scheibe 1 Kern (Hysterese + Netz), Scheibe 2 Anzeige (SMS-Token, Stundenzeile).

### Dependencies
DeviationAlertEngine (Trip + Orts-Vergleich, ADR-0021), Renderer ein Backend für vier Kanäle (ADR-0011), Vorschau nutzt Stundenzeilen.

### Befunde gegen den Plan / Nebenbefunde
- `threshold=feld.sprung or 0.0` (Sicht/UV/Gewitter 0) nicht als Puffer missbrauchen.
- Fallback `hours._affected_range` 101-102 (alle Stunden mit n≠o) kann Stunden zeigen, die den Alarm nicht begründen → Folgeticket.
- D4-Metriken (Nullgrad, Beginn-Verschiebung) bleiben auf alter Δ-Logik.

### Open Questions
- **PO:** Puffergröße (Empfehlung d). → per AskUserQuestion vor Spec.

### PO-Entscheidung 2026-11-29 (AskUserQuestion)
**E1 Puffergröße = Variante (d), fester Puffer je Metrik, vom System festgelegt (wie Sprung-Größe, nicht je Trip):**
Niederschlag 0,5 mm, Wind 3 km/h, Böen 3 km/h, Temperatur (oben/unten) 1 °C, Neuschnee 1 cm, Sicht 100 m, UV 1.
Gewitter ohne Puffer. Wirkung beide Richtungen (Alarm erst ab Schwelle+Puffer, Entwarnung erst unter Schwelle−Puffer).
Vorgeschichte der Rückfrage: PO fragte nach bestehenden Regeln → Befund: keine Regel für Ampel-Pendeln; früherer
Grenzwert-Alarm (ADR-0040, abgelöst) hatte Pendelschutz, ADR-0106 D2 hat ihn nicht übernommen. Empfindlichkeitsstufen
(Entspannt/Standard/Sensibel) sind seit ADR-0106 durch „Alarm ab“ ersetzt. → ADR-0106-Nachtrag (D5 Puffer) in der Spec.

## Stand Übergabe 2026-11-29 (Phase 6, nach Developer-Lauf)

- Implementierung liegt UNCOMMITTED im Worktree (Kern ampel_alarm.py, render.py, hours.py, alarm.json de/en, Doku-Nachträge ADR-0106 D5, feat_2793, feat_1737, sms/premium/telegram_format). LoC-Delta +101.
- GREEN-Artefakt registriert: docs/artifacts/fix-3556-alarm-schwellen-puffer/test-green-output.txt — 725 passed, 2 failed, beide nur `tests/test_golden_freigabe.py`.
- `auto-green` = human, weil die 2 Golden-Freigabe-Tests rot sind. Ursache: 8 Alarm-Goldens in `tests/golden/abweichungs_radar_alarm/` (abweichung_wind.{de,en}.{txt,html}, abweichung_mehrfach.{de,en}.{txt,html}) regeneriert: neue Zeile „Stunden (vorher → jetzt)“/„Hours (before → now)“ über den Stundenzeilen, SMS-Token `R4->12` → `R4->12.5`.
- Das ist Freigabe-Art **fachlich** (gates_und_ratschen.md „Golden-Freigabe“): Vorschauseite vorher/nachher an den PO, nach seinem Ja `uv run python3 tests/golden/freigabe.py --art fachlich --beleg '#3556' <8 Pfade>`, dann Testlauf neu, GREEN-Artefakt neu registrieren, `auto-green`, weiter mit Adversary (Step 7/8 von /50-implement).
- Developer-Entscheidungen zum Gegenprüfen durch den Adversary: (a) Kopfzeile nur, wenn mindestens eine Stundenzeile einen Vorher-Wert hat (#1737 AC-10); (b) beim Fallen hält nur der Bezugsrang seinen Puffer, kein Halten an Zwischenrängen (sonst F101/F103 rot); (c) SMS-Token ganzzahlig ohne „.0“ (VS950.4 möglich, kein Test); (d) Rundungsnetz überspringt Sprung und Gewitter.
- Angepasste Bestandstests (Schwelle+Puffer, prüfen ob nicht aufgeweicht): test_2801_alarm_schwelle_vorbelegung.py, test_alert_urgency.py, test_issue_816_alert_deviation.py, _compare_alert_parallel_fixtures.py.
- `qa_gate.py --run` hat keinen test_command in der Config (Developer hat Config nicht angefasst) — beim Adversary-Schritt klären.

## Stand Übergabe 2026-11-29 abends (Phase 6b Adversary, Start steht aus)

- Golden-Freigabe **fachlich** erteilt (PO-Ja per Auswahldialog nach Vorschauseite), Wortlaut im Issue (issuecomment-7260627813); Vermerk in `tests/golden/FREIGABE.json` für die 8 Alarm-Goldens geschrieben, Wächter grün.
- Volllauf (sicherer Offline-Modus): 27205 passed, 9 failed. Davon 5 durch Puffer-Wirkung (Testwerte lagen exakt auf der Schwelle) → nur Testdaten angehoben, Zusicherungen unverändert: `test_alert_channel_threshold.py` (Böen 45→50, 3×), `test_compare_alert_event_identity_unberuehrt.py` (Wind 50→55), `tests/unit/test_alert_channel_premium_sms.py` (Böen 60→65). Rest vorbestehend/last-bedingt (inbound-Golden, 1014-Live-Optin-Timeout; im Einzellauf grün, Baseline HEAD gleich). Belege: `docs/artifacts/fix-3556-alarm-schwellen-puffer/baseline-HEAD-rote-tests.txt`, `vorher-worktree-rote-tests.txt`.
- Vorbestehend, reihenfolgeabhängig: Teardown-ERROR in `test_alert_channel_threshold.py` (Importbindung app.loader eingefroren), auch auf HEAD.
- GREEN-Artefakt `test-green-output.txt` (236 passed, benannter Lauf) registriert, `auto-green` = done. Phase = phase6b_adversary.
- Nächstes: /50-implement Step 8 (adversary_dialog parse/scaffold, Risiko hoch → 2 Runden, required-files: hours.py, render.py, ampel_alarm.py), dann Commit, dann /60-validate. Kein qa_gate.test_command in openspec.yaml → `qa_gate.py --run` nicht möglich; im Projekt wird `test-run-output.txt` bisher selbst geschrieben.
- Developer-Entscheidungen zum Gegenprüfen stehen im vorigen Abschnitt (a)–(d).
