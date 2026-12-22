# Context: feat-3713-alarm-telegram-zeilen

Issue #3713 — Telegram ohne Textwüste, Scheibe D: Änderungs- und Radar-Alarm mit einem Ereignis je Zeile.

## Request Summary

PO-Entscheidung 4 aus #3710 (02.12.2026): „Alarm und amtliche Warnung: ein Ereignis je Zeile, Stunden und Quellen aufklappbar.“ Diese Scheibe betrifft nur den Änderungs-Alarm (Abweichung, Ampel-Farbsatz, Beginn-Verschiebung, Nacht-Gewitter) und den Radar-Alarm (Onset, Bündel mehrerer Orte) in der Telegram-Langform (`rich`). Amtliche Warnung + Entwarnung = Scheibe E (#3714). Telegram-Kurzform der Alarme (ein Wertepaar je Zeile) = #3759 (eigene Scheibe B von #3706) — hier NICHT anfassen.

Inhalt bleibt unverändert (ADR-0095 Kanal-Parität): nichts fällt weg, Nebeninformation wandert nur in den aufklappbaren Block.

### Ziel-Layout laut Konzept-Bibliothek (Artefakt Ege3HtKtEdzUi1wirP47zL, Szenario `alarm_aenderung_de`)

```
<b>GR20 Golden · Segment 3 · ↑ Böen</b>

🌬 <b>Böen</b> 45 km/h → <b>72 km/h</b> ↑
     Segment 3 · Do 15:00
<blockquote expandable>Stunden (vorher → jetzt)
<pre>14:00 | 40 → 66
15:00 | 45 → 72</pre></blockquote>
<i>Stand 06:00</i>
```

Mehrfach-Alarm: je Ereignis zwei Zeilen (Symbol + fetter Name + alt → **neu** + Richtungspfeil; eingerückt Ort/Segment · Zeit), danach EIN aufklappbarer Stunden-Block. Orte-Alarm: gleiche Regel je Ort (Konzept ohne Beispiel).

Der Prototyp ließ Inhalte weg (Schwellen-Text, „Änderung über“, „betroffen 13:00–18:00“, „verglichen mit …“, Beginn-Verschiebung). Das widerspricht ADR-0095/PO-Regel 4 („nichts fällt weg“) → in der Spec: diese Teile wandern in den aufklappbaren Block bzw. werden eigene Ereigniszeile (Beginn-Verschiebung).

## Ist-Zustand (Code)

- `src/output/renderers/alert/render.py:1743` `render_telegram(msg, lang)` — Langform:
  - `msg.source is not None` → Radar/Onset: `_render_telegram_onset` (:1025), Bündel mehrerer Orte `_render_telegram_onset_multi` (:1011, #1767).
  - nur Beginn-Verschiebung (#1468): fette Kopfzeile + `_onset_shift_line` je Ereignis.
  - 1 Ereignis: fette Kopfzeile `trip · Ort · ↑ Label`, `_email_line` (Schwelle/Farbsatz), `_where_when`, ggf. `_precip_rows` (Niederschlag bis jetzt/ab jetzt), `_hour_lines` (Überschrift „Stunden (vorher → jetzt)“, `HH:MM | alt → neu`, Kappungshinweis „betroffen …“).
  - mehrere: fette Kopfzeile mit Zähler, EINE `·`-Kette aller Ereignisse (= die „Textwüste“), dann je Ereignis Label + Stundenblock.
  - danach Beginn-Verschiebungen, dann `_stand_footer` („Stand: … · verglichen mit …“).
- Bausteine: `_deviation_label` (:202), `_ampel_satz` (:247), `_precip_rows` (:396), `_where_when` (:431), `_when_suffix` (:366), `_location_of` (:268), `_hail_note_suffix` (:465), `_onset_shift_line` (:518), `_email_line` (:1421), `_hour_lines` (:1539), `_hours_kopf`, `_stand_footer` (:1594), `_verdict_multi` (:1603), `arrow` (`alert/model.py:330`).
- Geteilte Telegram-Bausteine aus Scheibe A: `src/output/renderers/telegram_blocks.py` (`esc`, `stunde`, `wert_zeile`, `warn_zeile`, `pre_tabelle`, `aufklappbar`, `AMPEL_PUNKT`).
- Symbol je Metrik: Feld `symbol` im Metrik-Katalog `src/app/metric_catalog.py:116` (seit #3710).

## Existing Patterns

- Scheibe A (Orte, ADR-0134, Spec `telegram_orte_steckbrief.md`) und Scheibe C (Trip-Kopf, ADR-0136, Spec `feat_3712_trip_telegram_achtung.md`): Wertzeile mit Symbol, Fett/Ampelpunkt erst ab gelb, Rest in `<blockquote expandable>`, `<pre>` für Tabellen, Uhrzeit in Worten.
- `parse_mode="HTML"` für Alarm-Telegram bereits aktiv (ADR-0012); alle Nutzertexte über einen Escape-Weg.
- i18n: neue Nutzertexte nur über Katalog `src/i18n/messages/{de,en}/` (ADR-0104).

## Dependencies / Dependents

Siehe Abschnitt „Abhängige Stellen“ unten (aus der Suche nach Aufrufern, Tests, Goldens, Hook-Parsern).

## Existing Specs / ADRs

- ADR-0012 (Telegram HTML), ADR-0014 (Multi-Bubble), ADR-0095 (Kanal-Parität), ADR-0104 (i18n), ADR-0134 (Orte je Ort eine Nachricht), ADR-0136 (Trip erste Nachricht Achtung).
- Specs: `telegram_orte_steckbrief.md`, `feat_3712_trip_telegram_achtung.md`, `fix_1914_radar_telegram_style.md`, Format-Doku `docs/reference/telegram_format.md` Z. 41–42, 79–85.

## Risks

- Viele Bestandstests und Goldens halten das alte Alarm-Telegram-Format fest (siehe unten) → Testnachzug ist der Großteil des Umfangs.
- Staging-Prüfwerkzeuge in `.claude/hooks/` parsen Alarm-Telegram ggf. → Edit dort braucht PO-`override` (Infrastruktur-Gate). Im autarken Auftrag vermeiden, wenn möglich; sonst ehrlich als PO-Punkt markieren.
- Kanal-Parität: E-Mail, SMS, Premium-SMS und Telegram-Kurzform müssen byte-gleich bleiben.
- Ortsvergleich-Alarm: Fan-out je Ort bzw. Bündel — dieselbe Ereigniszeile muss in beiden Kontexten (Trip/Vergleich) aus EINEM Code kommen (#1170).
- 4096-Zeichen-Grenze: Mehrfach-Alarm mit vielen Stunden — aufklappbarer Block zählt mit.

## Abhängige Stellen (Suche 04.12.2026)

### Produktive Aufrufer
- `src/services/alert_channel_texts.py:129` `render_channel_texts()` → `telegram_body = prefix + render_telegram(...)`; `:144` `_group_bubble()` (je Ort eine Blase über `to_multi_point_alert_message`); `:148` `plan_telegram()` (Kurzform = SMS-Text ohne parse_mode; `groups` → je Ort eine HTML-Blase).
- `src/services/notification_service.py`: `_embed_official_notices` (:523/:559, hängt amtlichen Block an `telegram_body` — Scheibe E), `send_deviation_alert` (:1141), `send_multi_location_deviation_alert` (:1275), `send_multi_location_radar_alert` (:1365), `send_radar_alert` (:2051), `_dispatch_alert_message` (:2096 → :2166, :2238, Versandschleife :2245ff).
- Vorschau: `src/services/compare_alert_preview_service.py` (`_deviation` :99/:148, `_onset` :154/:187, `_channels` :77), `src/services/validator_render_service.py:248` `render_alert_preview()`.
- `src/services/alert_test_service.py` schickt über `notification_service` (Präfix `[TEST]`).

### Achtung geteilte Bausteine
- `_hour_lines` / `_hours_kopf` werden auch von der E-Mail-Klartextfassung genutzt (render.py :1634, :1701) und vom Mail-Validator `.claude/hooks/deviation_alert_mail_validator.py` (`_KOPF_STUNDEN`) gelesen → NICHT ändern, Telegram-eigenen Baustein darüber bauen.

### Staging-Prüfwerkzeuge
- Kein Parser für Alarm-Telegram in `.claude/hooks/` oder `.claude/tools/` (nur Mail-Validatoren für Alarme). → Kein Infrastruktur-Edit nötig, kein `override`.

### Tests
- ~60 Testdateien rufen `render_telegram` direkt. Änderungs-Alarm-lastig (tests/tdd): test_issue_917_alert_renderer, test_978_deviation_line_readability, test_alert_hour_rows, test_alert_restmenge_und_ende, test_alert_stufenwort, test_alert_multi_event_where_when, test_alert_change_amount_wording, test_alert_renderer_format_bugs, test_alert_hagel_hinweis, test_hagel_im_alarmtext, test_thunder_low_no_event_claim, test_fix_3556_alarm_schwellen_puffer, test_2784_skalenwoerter_lang, test_alert_telegram_stand_zeile, test_2408_alarm_metrik_aufloesung, test_channel_metric_matrix, test_issue_1169_compare_alert_consumer, test_alert_bundle_958ff, test_fix_2598_ortsvergleich_alarm_kopfzeile, test_alert_location_vocabulary, test_alert_zeitangaben_tagesbezug, test_alert_ausgabe_nach_korridor_rueckbau, test_alarmvorschau_versandbaustein, test_alert_preview_echte_segmente, test_alert_location_measured_km, test_952_alert_mail_design_fidelity, test_onset_shift_alert, test_issue_614_telegram_kurzform, test_outlook_day_night_thunder_split; dazu tests/test_alarm_zweisprachig.py, tests/unit/test_keine_doppelten_kennungen.py, tests/integration/test_issue_918_alert_preview_4ch.py, tests/helpers/alarm_fixture.py:227.
- Radar/Onset: ~27 Dateien in tests/tdd (test_onset_*, test_952_onset_*, test_multi_location_onset_alert, test_nowcast_*, test_regen_ausdehnung_langform_kanaele, …) + Golden `tests/golden/onset_2982/golden.json` (8 telegram-Einträge, FREIGABE art „bestand“ :1369).
- Goldens: `tests/golden/abweichungs_radar_alarm/{abweichung_mehrfach,abweichung_wind,nachtrag,regen_buendel,regen_einzel,regen_spaet}.{de,en}.txt` (Abschnitt `----- telegram -----`, gebaut von `tests/helpers/alarm_fixture.py`, Test `tests/golden/test_alarm_golden.py`), FREIGABE.json :4–:155 art „fachlich“ (Beleg #3556) — nur über `tests/golden/freigabe.py`; `fachlich` verlangt Vorher/Nachher-Vorschau mit PO-Ja.
- Fixtures mit telegram-Schlüssel: tests/fixtures/alert_corridor_removal_2230/*.json, alert_hour_rows/ohne_stundenreihe_golden.json, golden_3260_s2d/orte_alarm_ohne_tabelle.json, radar_folgepunkte/punkt0_referenz.json.

### Doku
- docs/reference/telegram_format.md §2 (:41, :59, :79, :81, :83, :85), §4 Codezeiger veraltet (:156 render.py:1483 → :1743), §5 Changelog.
- Specs mit `render_telegram`: alert_channel_texts.md, alert_render_foundation.md, feat_1737_alarm_stundenzeilen.md, fix_2598_ortsvergleich_alarm_kopfzeile.md, rework_1467_s2_aenderungsalarm.md u. a.

### Symbol
- `get_metric(metric_id).symbol` (`src/app/metric_catalog.py:1467`; KeyError bei unbekannter id → absichern wie `_is_level_metric` render.py:187); Vorbild `comparison.py:944` `_telegram_symbol()`.

## Analysis

**Type:** Feature (Umbau Telegram-Langform Alarm, Inhalt unverändert)

### Affected Files (Change Type)
| Datei | Change | Begründung |
|---|---|---|
| `src/output/renderers/alert/render.py` | MODIFY | neuer Ereignis-Baustein `_telegram_event_zeilen` (EIN Code für Trip + Orte), Telegram-Stundenblock, EIN aufklappbarer Block, Umbau Änderungszweig `render_telegram`, `_render_telegram_onset`, `_render_telegram_onset_multi` (~+200/−70 LoC) |
| `src/output/renderers/telegram_blocks.py` | MODIFY | Symbol-Helfer (aus `comparison.py:_telegram_symbol` heben statt duplizieren), ggf. Einzug-Konstante (~+10) |
| `src/output/renderers/comparison.py` | MODIFY | nutzt gehobenen Symbol-Helfer (nur Import) |
| `src/i18n/messages/{de,en}/…` | MODIFY | 2–4 Schlüssel (z. B. Block-Überschriften) |
| `docs/specs/modules/feat_3713_alarm_telegram_zeilen.md` | CREATE | Spec |
| `docs/reference/telegram_format.md` | MODIFY | §2 Alarm-Layout, veralteter Codezeiger §4, Changelog |
| Tests (~60–85 Dateien, s. „Abhängige Stellen“) | MODIFY | Erwartungen alter Telegram-Form nachziehen |
| `tests/golden/abweichungs_radar_alarm/*.txt` (telegram-Abschnitt), `tests/golden/onset_2982/golden.json`, 4 Fixtures | MODIFY | nur über `tests/golden/freigabe.py`; Art „fachlich“ ⇒ Vorher/Nachher-Vorschau mit PO-Ja |

Unangetastet (geteilt mit Mail/Validator): `_hour_lines`, `_hours_kopf`, `_email_line`, `_where_when`, `_onset_multi_rows`, `_precip_rows` — Telegram setzt ihre Teile nur lesend neu zusammen.

### Scope / Risk
- Produktivcode ~250 LoC netto; Großteil des Aufwands = Testnachzug.
- Risiko **mittel**: Byte-Parität der anderen Kanäle (Absicherung: Byte-Gleichheitstest Mail/SMS/Premium/Kurzform über `tests/helpers/alarm_fixture.py` VOR dem Umbau); 4096-Grenze (`src/output/channels/telegram.py:524` kürzt still per `_truncate_html` ⇒ Inhaltsverlust ⇒ Maximalfall-Test Pflicht); Telegram-HTML-Mischung Fließtext + mehrere `<pre>` im Blockquote ⇒ Staging-Live-Versand als Beleg.

### Technical Approach (Entscheidung Tech Lead: Variante A, zwei Teilschritte in einem Workflow)
Varianten: A Änderung+Radar zusammen (~250 LoC, ~85 Tests) · B Radar abspalten (~150 LoC, ~50 Tests, Radar bliebe Textwüste) · C alte Goldens behalten (verstößt gegen Freigabe-Regeln). ⇒ **A**, Commit 1 Änderungs-Alarm, Commit 2 Radar.

Layout je Ereignis:
- Zeile 1: `{symbol} <b>{Label}</b> alt → <b>neu</b> {Pfeil}`; Ampel-Ereignis: Farbwort → **Farbwort**; Hagel-Suffix bleibt an Zeile 1.
- Zeile 2 (eingerückt): `_where_when(...)` (Ort/Segment · Zeit).
- Beginn-Verschiebung: eigene Ereigniszeile `⏱ <b>Beginn</b> 14:00 → <b>16:00</b>`, Verschiebungsgröße (`_shift_text`) in Zeile 2.
- Nacht-Gewitter (kein „alt“): Zeile 1 nur Name + Wert, wie Radar.
- Radar/Onset (kein „alt“): Zeile 1 `🌧 <b>{Wetterwort}</b> {Wann-Kopf}`, Zeile 2 Ort/km · Wann; Intensität, Quelle, Bezugs-/Verschärfungszeile in den Block. Bündel: je Ort ein Zweizeiler, Quelle einmal im Block.
- Danach EIN `<blockquote expandable>`: Schwellen-/Farbsatz, „Änderung über“, Niederschlag bis/ab jetzt, je Ereignis „Stunden (vorher → jetzt)“ + `<pre>`, Kappung „betroffen …“.
- Abschluss: `<i>Stand … · verglichen mit …</i>` (bleibt sichtbar, nichts fällt weg).
- Kopfzeile (fett, `trip · Ort · ↑ Label` bzw. Zähler) bleibt; die `·`-Kette aller Ereignisse entfällt (ersetzt durch die Ereigniszeilen).
- 4096: Überlauf darf nicht still kürzen ⇒ Stundenblock je Ereignis wie bisher gekappt; Maximalfall-Test sichert < 4096; falls trotzdem drüber: Block wird zuletzt gekürzt mit sichtbarem Hinweis (Details in Spec).

### Dependencies
Siehe „Abhängige Stellen“ oben; Versandwege `alert_channel_texts.render_channel_texts`/`_group_bubble`, Vorschau `compare_alert_preview_service`, `validator_render_service` laufen automatisch über `render_telegram` mit. Amtlicher Block (`_embed_official_notices`) = Scheibe E (#3714), Kurzform = #3759 — nicht anfassen.

### Open Questions
- Keine Produktfrage offen, die vor der Spec beantwortet werden muss. Das Radar-Layout (kein „alt“) wird in der Spec mit Beispiel vorgelegt und mit der Spec-Freigabe vom PO entschieden; die Golden-Vorher/Nachher-Vorschau läuft mit derselben Freigabe.

## TDD-RED-Befunde (04.12.2026)
- RED: 56 rot (Layout, AC-12, AC-13), 32 grün (AC-9 Byte-Referenz `tests/fixtures/alarm_3713_paritaet/referenz.json`, Vorher-Stand — NIE neu erzeugen, um Rot grün zu machen).
- Escape-Fehler im Bestand: Wo-Zeile des Änderungs-Alarms maskiert Ortsnamen nicht (`Müller & Söhne <Hütte>`) → wird mit AC-11 behoben.
- Maximalfall: alte Form 12 Größen×6 h = 2953 Zeichen; Kappungsregel praktisch Pflicht. Grenze im Test: `len("[TEST] " + text) <= 3896`.
- AC-14 Radar live: Staging-Testauslöser kennt nur Änderungs-Alarm; `/api/debug/trigger-radar-alert` sendet nur Mail. Tech-Lead-Entscheidung: Radar-Live-Nachweis in /e2e-verify per Python-Wrapper auf dem Staging-Host (echter Renderer + echter Telegram-Kanal an Prüfkonto), kein neuer Endpoint in dieser Scheibe.
- Auslegungen im Test: Einheit am alten Wert optional; „betroffen …“ nur im Block; Radar-Zeile 2 wörtlich nach Spec-Beispiel; Einzug = vier U+00A0.
