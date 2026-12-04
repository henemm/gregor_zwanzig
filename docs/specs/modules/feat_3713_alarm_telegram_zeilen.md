---
entity_id: feat_3713_alarm_telegram_zeilen
type: feature
created: 2026-12-04
updated: 2026-12-04
status: approved
version: "1.0"
workflow: feat-3713-alarm-telegram-zeilen
tags: [telegram, alarm, renderer, radar, scheibe-d, adr-0095, adr-0104]
---

# Telegram ohne Textwüste, Scheibe D: Änderungs- und Radar-Alarm mit einem Ereignis je Zeile

## Approval

- [x] Approved (PO, Freigabe im Workflow)

## Purpose

Der Änderungs-Alarm (Abweichung, Ampel-Farbsatz, Beginn-Verschiebung, Nacht-Gewitter) und der Radar-Alarm (Einzel und Bündel mehrerer Orte) kommen im Telegram heute als eine einzige lange `·`-Kette bzw. als ein Fließtext-Absatz an; wer unterwegs liest, muss das Ereignis selbst herausschälen. Neu steht je Ereignis eine fette Zeile (Symbol, Name, alt → **neu**, Richtungspfeil) mit einer eingerückten Zeile für Ort und Zeit darunter; Schwellen, Stundenreihen, Quellen und Messhinweise stehen in einem aufklappbaren Block, der Stand bleibt sichtbar (PO-Entscheidung 4 vom 02.12.2026 aus Issue #3710, umgesetzt in Issue #3713). Der Inhalt bleibt gleich (ADR-0095): nichts fällt weg, Nebeninformation wandert nur in den aufklappbaren Block.

## Source

- **File:** `src/output/renderers/alert/render.py`
- **Identifier:** `render_telegram` (Änderungszweig, Beginn-Verschiebung), `_render_telegram_onset`, `_render_telegram_onset_multi`; neu: ein Ereignis-Baustein `_telegram_event_zeilen` (Trip- und Orte-Kontext, ein Code); Bausteine `src/output/renderers/telegram_blocks.py`; Symbol-Helfer (aus `src/output/renderers/comparison.py::_telegram_symbol` nach `telegram_blocks.py` gehoben)

> **Schicht-Hinweis:** Python-Core (`src/output/`, `src/i18n/`). Keine Go-, keine Frontend-Änderung, kein Eingriff in `.claude/hooks` oder Gate-Konfiguration (für Alarm-Telegram gibt es keinen Parser in `.claude/hooks`, geprüft am 04.12.2026).

> **Querschnitts-Prüfpunkte:**
> - **Trip/Ortsvergleich-Teilung (#1170):** Die Ereigniszeile kommt aus EINEM Baustein für Trip (`context="route"`) und Orte (`context="vergleich"`, Einzel-Ort, Fan-out je Ort, Bündel). Kein Compare-Pendant, kein zweiter Zeilenbau.
> - **Mandantentrennung:** Versand nur an die Empfänger des jeweiligen Nutzers, `user_id` aus dem Aufrufkontext, nie `"default"`; Zwei-Nutzer-Test (AC-13).
> - **Kanal-Parität (ADR-0095):** E-Mail, SMS, Premium-SMS und Telegram-Kurzform bleiben byte-gleich (AC-9). Nur die Telegram-Langform (`rich`) ändert sich.
> - **i18n (ADR-0104):** neue Nutzertexte nur über den Katalog `src/i18n/messages/{de,en}/alarm.json`; Protokoll-Token (`sms_code`, Kürzel) werden nie übersetzt.

## Estimated Scope

- **LoC:** Produkt ca. 250 netto; dazu Testnachzug (ca. 60–85 Testdateien) und Golden-Neufreigabe
- **Files:** 5 Produktdateien (`render.py`, `telegram_blocks.py`, `comparison.py`, 2 Katalogdateien) + Doku; Rest sind Test- und Golden-Dateien
- **Effort:** high

**Scope-Hinweis (bewusste Überschreitung der Grenzen ±250 LoC / 4–5 Dateien):** Der Produktcode liegt im Rahmen; die Überschreitung entsteht allein durch den Testnachzug, weil rund 60 Bestandstests und 8 Goldens die alte Textwüste als Erwartung festhalten. Ein Zwischenstand ohne Nachzug wäre rot. Deshalb **zwei Teilschritte in einem Workflow, ein PR**: Commit 1 Änderungs-Alarm (inklusive Ampel-Farbsatz, Beginn-Verschiebung, Nacht-Gewitter), Commit 2 Radar (Einzel, Bündel, Nachtrag).

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/output/renderers/alert/render.py` | module | Alarm-Renderer, wird umgebaut (nur Telegram-Zweige) |
| `src/output/renderers/telegram_blocks.py` | module | `esc`, `aufklappbar`, `pre_tabelle`, `AMPEL_PUNKT`; bekommt den Symbol-Helfer und die Einzug-Konstante |
| `src/output/renderers/comparison.py` | module | importiert den gehobenen Symbol-Helfer (nur Import, Orte-Ausgabe byte-gleich) |
| `src/app/metric_catalog.py` (Feld `symbol`, `get_metric`) | module | Symbol je Ereigniszeile; KeyError bei unbekannter Kennung wird abgefangen wie bei `_is_level_metric` |
| `src/output/renderers/alert/model.py` (`arrow`) | module | Richtungspfeil |
| `src/services/alert_channel_texts.py` | module | `render_channel_texts`, `_group_bubble`, `plan_telegram`: rufen `render_telegram`, unverändert |
| `src/services/notification_service.py` | module | Versandwege `send_deviation_alert`, `send_multi_location_deviation_alert`, `send_multi_location_radar_alert`, `send_radar_alert`; `_embed_official_notices` (amtlicher Block) bleibt unberührt |
| `src/services/compare_alert_preview_service.py`, `src/services/validator_render_service.py` | module | Vorschau/Validator-Renderer laufen über `render_telegram` mit |
| `src/output/channels/telegram.py` (`_truncate_html`, Z. ~524) | module | stilles Kürzen bei > 4096 Zeichen; wird nicht geändert, der Renderer darf es nie auslösen |
| `src/i18n/messages/{de,en}/alarm.json` | katalog | neue Schlüssel (siehe Implementation Details) |
| `tests/helpers/alarm_fixture.py`, `tests/golden/freigabe.py` | test | Fixtures und Freigabeweg für Goldens |
| `docs/adr/0012`, `0014`, `0095`, `0104`, `0134`, `0136` | doku | Bezug und Abgrenzung |
| `docs/specs/modules/telegram_orte_steckbrief.md`, `feat_3712_trip_telegram_achtung.md` | spec | Scheiben A und C derselben Reihe (Vorbild) |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/output/renderers/alert/render.py` | MODIFY | Ereignis-Baustein `_telegram_event_zeilen` (Zeile 1 und 2), Telegram-Stundenblock, EIN aufklappbarer Block, Umbau Änderungszweig und Beginn-Verschiebung in `render_telegram`, `_render_telegram_onset`, `_render_telegram_onset_multi`, Längenregel (AC-12) |
| `src/output/renderers/telegram_blocks.py` | MODIFY | Symbol-Helfer aus `comparison.py` heben, Konstante `EINZUG` für die eingerückte Zeile |
| `src/output/renderers/comparison.py` | MODIFY | Import des gehobenen Symbol-Helfers statt eigener Kopie |
| `src/i18n/messages/de/alarm.json`, `src/i18n/messages/en/alarm.json` | MODIFY | 2 neue Schlüssel (Kappungshinweis der Stundenreihe, Überschrift der Alarm-Details) |
| `docs/reference/telegram_format.md` | MODIFY | §2 Zeilen „Änderungs-/Radar-Alarm“ (Z. 41), „Nacht-Gewitter“ (Z. 42) und Absätze Z. 79–85 auf das neue Layout, §4 veralteter Codezeiger (`render.py:1483` → aktuell), §5 Changelog |
| `tests/tdd/test_3713_alarm_telegram_zeilen.py` | CREATE | Kern-Schicht: Layout Änderung, Mehrfach, Ampel, Beginn-Verschiebung, Niederschlag, Nacht, EN, Escape, Orte-Kontext |
| `tests/tdd/test_3713_alarm_telegram_radar.py` | CREATE | Kern-Schicht: Radar einzeln, spät, laufend, Nachtrag, Bündel, EN |
| `tests/tdd/test_3713_alarm_paritaet_und_laenge.py` | CREATE | Byte-Gleichheit E-Mail/SMS/Premium-SMS/Kurzform (vor dem Umbau erzeugt), 4096-Maximalfall, Kappungsregel, Zwei-Nutzer-Test mit lokalem Fake-Telegram-Server |
| `tests/e2e/test_3713_alarm_telegram_staging.py` | CREATE | Live-Schicht (nur in `/e2e-verify`): echter Alarm-Versand an das Staging-Prüfkonto, Mitschrift auslesen |
| `tests/golden/abweichungs_radar_alarm/*.{de,en}.txt` (nur Abschnitt `----- telegram -----`) | MODIFY | nur über `tests/golden/freigabe.py`, Art „fachlich“, mit der Vorher/Nachher-Vorschau unten |
| `tests/golden/onset_2982/golden.json` (8 telegram-Einträge), `tests/golden/abweichungs_radar_alarm/FREIGABE.json` | MODIFY | dito (Freigabeart „fachlich“ statt „bestand“) |
| `tests/fixtures/alert_corridor_removal_2230/*.json`, `alert_hour_rows/ohne_stundenreihe_golden.json`, `golden_3260_s2d/orte_alarm_ohne_tabelle.json`, `radar_folgepunkte/punkt0_referenz.json` | MODIFY | telegram-Schlüssel auf das neue Layout |
| ca. 60–85 Bestandstestdateien (Änderungs-Alarm: u. a. `test_issue_917_alert_renderer`, `test_978_deviation_line_readability`, `test_alert_hour_rows`, `test_alert_restmenge_und_ende`, `test_alert_multi_event_where_when`, `test_alert_telegram_stand_zeile`, `test_channel_metric_matrix`, `test_alert_bundle_958ff`, `test_fix_2598_ortsvergleich_alarm_kopfzeile`, `test_onset_shift_alert`, `tests/test_alarm_zweisprachig.py`, `tests/integration/test_issue_918_alert_preview_4ch.py`; Radar: ca. 27 Dateien `test_onset_*`, `test_952_onset_*`, `test_multi_location_onset_alert`, `test_nowcast_*`, `test_regen_ausdehnung_langform_kanaele` u. a.) | MODIFY | Erwartung der alten Textform auf das neue Layout; Inhalts- und Paritätsaussagen bleiben in voller Stärke, es wird nur die Form nachgezogen |

**Unangetastet (geteilt mit Mail und Mail-Validator):** `_hour_lines`, `_hours_kopf` (der Mail-Validator `.claude/hooks/deviation_alert_mail_validator.py` liest `_KOPF_STUNDEN`), `_email_line`, `_where_when`, `_onset_multi_rows`, `_precip_rows`, `_stand_footer`. Der Telegram-Baustein liest ihre Teile nur und setzt sie neu zusammen.

## Implementation Details

**Entscheidungen (Tech Lead, aus der Analyse vom 04.12.2026):**

1. **Variante A:** Änderungs-Alarm und Radar zusammen, in zwei Teilschritten (Commit 1 Änderung, Commit 2 Radar), ein Workflow. Verworfen: B (Radar abspalten, bliebe Textwüste) und C (alte Goldens behalten, verstößt gegen die Freigabe-Regeln).
2. **EIN Ereignis-Baustein** für Trip und Orte; Kontext unterscheidet sich nur durch die Ortsangabe in Zeile 2 (Segment/km bzw. Ortsname), die aus `_where_when` bzw. `_location_of` kommt.
3. **Geteilte Mail-Bausteine bleiben unangetastet** (siehe oben). Der Telegram-Stundenblock baut aus `e.hours` und `row_parts(...)` (lesend) eine `<pre>`-Tabelle, die Überschrift kommt aus dem vorhandenen Schlüssel `alarm.abweichung.stunden_kopf`, die Kappungszeile aus `alarm.abweichung.betroffen`.
4. **Stand-Zeile kursiv und sichtbar** mit „verglichen mit …“ (`_stand_footer`, Text unverändert), nur in `<i>…</i>` gehüllt. Nacht-Gewitter ohne Vergleichshinweis wie bisher; Radar trägt wie bisher keine Stand-Zeile.
5. **Radar ohne „alt →“:** Zeile 1 nennt Wetterwort und Zeitangabe (`_onset_kind`, `_onset_wann_kopf`), kein Vorher-Wert.
6. **Symbol-Helfer** aus `comparison.py` nach `telegram_blocks.py` heben (eine Quelle, Orte-Ausgabe byte-gleich); Symbol aus `get_metric(...).symbol`, bei unbekannter Kennung kein Symbol statt Fehler.
7. **Kopfzeile bleibt** (`<b>{Trip/Ort} · {Segment} · ↑ Label</b>` bzw. Zähler): sie ist die Vorschau in der Push-Benachrichtigung. Die `·`-Kette aller Ereignisse entfällt, ersetzt durch die Ereigniszeilen.
8. **Bezugs-/Verschärfungszeile des Radar-Nachtrags** (`addendum_reference`, `verschaerfung`) bleibt als eigene Zeile direkt unter dem Kopf **sichtbar** (nicht im Block): sie ordnet die Nachricht ein. Abweichung von der Analyse, die sie in den Block legte; nichts fällt weg, nur die Lage ist sichtbarer.
9. **Ampel-Ereignis zeigt zusätzlich die Zahlen in Zeile 1** (`40 km/h → 55 km/h` neben `gelb → orange`), weil der Wanderer die Zahl sucht; der volle Farbsatz mit denselben Zahlen steht im Block (Parität zur Mail-Zeile).
10. **Niederschlag „Bis jetzt/Ab jetzt“** erscheint im Block genau dort, wo es heute steht (Ereignis mit Restmenge im Einzel-Alarm). Der Mehrfach-Alarm trägt diese Zeilen heute nicht (Telegram-Golden `abweichung_mehrfach`); sie werden hier nicht neu eingeführt (Inhalt unverändert). Die Lücke zur Mail ist ein Nebenbefund für ein eigenes Issue, nicht Teil dieser Scheibe.

**Zeilenform je Ereignis (HTML, `parse_mode="HTML"`):**

- Zeile 1: `{Symbol} <b>{Name}</b> {alt} → <b>{neu}</b> {Pfeil}` (Pfeil aus `arrow(e)`). Ampel-Ereignis: ` · {Farbwort} → <b>{Farbwort}</b>` angehängt; Hagel-Hinweis (`_hail_note_suffix`) bleibt an Zeile 1.
- Zeile 2: `EINZUG` + `_where_when(...)` (Ort/Segment · Zeitbezug), Ortsname und Trip-Name laufen durch `telegram_blocks.esc`.
- Beginn-Verschiebung: eigene Ereigniszeile `⏱ <b>{Label}-Beginn</b> {von} → <b>{nach}</b>`, Zeile 2 `EINZUG` + `{Verschiebungstext} · {Ort}` (aus `_shift_text`, `_onset_shift_where`).
- Nacht-Gewitter (kein „alt“): Zeile 1 `⚡ <b>Gewitter</b> <b>{Stufe}</b>`, Zeile 2 `EINZUG` + `{Ort} · nachts ab {Zeit}`; der bisherige Schwellen-Satz samt Vorher-Stufe steht im aufklappbaren Block (F005).
- Radar/Onset (kein „alt“): Zeile 1 `{Symbol} <b>{Wetterwort}</b> {Wann-Kopf}`, Zeile 2 `EINZUG` + `{Ort/km} · {Beginn} · {Ende}`; im Laufend-Fall entfällt die Wiederholung „läuft bereits“ in Zeile 2.
- Bündel: je Ort ein solcher Zweizeiler (Ortsname in Zeile 2), Quelle einmal im Block.
- `EINZUG` ist eine Konstante aus vier geschützten Leerzeichen (U+00A0), damit Telegram den Einzug nicht abschneidet; die Beispiele unten zeigen sie als normale Leerzeichen.

**Aufklappbarer Block (EIN `<blockquote expandable>` je Nachricht, `telegram_blocks.aufklappbar`):** Schwellen-Satz und „Änderung über“ (Teile aus `alarm.abweichung.schwelle` / `aenderung`; beim Nacht-Gewitter mit der Vorher-Stufe wie bisher, z. B. „Schwelle 1 Stufe · leicht ↑ hoch · Änderung über“), bei Ampel der volle Farbsatz, „Bis jetzt/Ab jetzt“ (Einzel-Alarm), je Ereignis Name, „Stunden (vorher → jetzt)“, `<pre>`-Tabelle und Kappungszeile „betroffen …“. Radar: Reichweite, Unschärfe, Nass-Zonen, Ausdehnung, ungeprüftes Gewitter (die Suffix-Kette von `_onset_suffixes` ohne den Ende-Teil), Intensität, Quelle(n). Ein leerer Block entfällt.

**Neue Katalogschlüssel (DE und EN gleichzeitig, Paritätstest):** `alarm.telegram.stunden_gekuerzt` („… +{n} weitere Stunden in der E-Mail“ / „… +{n} more hours in the email“). Alles Übrige verwendet vorhandene Schlüssel. (Ein zunächst vorgesehener Schlüssel `alarm.telegram.details` als Überschrift des Radar-Blocks entfällt: die freigegebenen Beispiele zeigen den Block ohne Überschrift, Adversary-Befund F006.)

**Länge (4096) und Kappungsregel:** `_truncate_html` in `telegram.py` kürzt bei Überschreitung still und würde Inhalt verlieren. Der Renderer stellt deshalb selbst sicher, dass eine Nachricht (inklusive Präfix `[TEST] ` und amtlichem Block aus `_embed_official_notices`, Reserve 200 Zeichen) unter 4096 Zeichen bleibt. Reicht es nicht, gilt genau diese Regel: Zuerst werden die Stundenzeilen des **letzten** Ereignisses gekappt, dann des vorletzten usw. (je Ereignis bleiben die stärksten Stunden, der Rest weicht dem sichtbaren Hinweis `alarm.telegram.stunden_gekuerzt` im Block). **Nie gekürzt werden** Kopfzeile, Ereigniszeilen (Zeile 1 und 2), Schwellen-/Farbsatz-Zeilen und die Stand-Zeile. Bleibt es trotz vollständig gekappter Stundenblöcke über der Grenze (praktisch ausgeschlossen), gilt der Maximalfall-Test als rot, es wird nicht still gekürzt.

**Zielbild: Vorher/Nachher (fachliche Vorschau für die Golden-Neufreigabe)**

> **Kennzeichnung:** Dieser Abschnitt ist zugleich die Vorher/Nachher-Vorschau der Golden-Neufreigabe (Freigabeart „fachlich“, `tests/golden/freigabe.py`). „Vorher“ stammt wörtlich aus den Goldens `tests/golden/abweichungs_radar_alarm/*.de.txt` (Abschnitt `----- telegram -----`) bzw. `tests/golden/onset_2982/golden.json`; wo kein Golden existiert, steht „Vorher (aus Bausteinen)“ und wird bei der Neufreigabe durch die echte Ausgabe ersetzt. „Nachher“ ist die Soll-Ausgabe (echtes Telegram-HTML, DE). Das Symbol je Wert kommt aus dem Metrik-Katalog (🌬️ Böen, ⚡ Gewitter, 🌧️ Niederschlag, 🏔️ Nullgradgrenze, 🌡️ Temperatur).

*1. Änderungs-Alarm, ein Ereignis (Golden `abweichung_wind`)*

Vorher:
```
<b>GR20 Golden · Segment 3 · ↑ Böen</b>
Böen · Schwelle 20 km/h · 45 km/h ↑ 72 km/h · Änderung über
Segment 3 · stärkste Stunde morgen 15:00
Stunden (vorher → jetzt)
14:00 | 40 → 66
15:00 | 45 → 72
betroffen 13:00–18:00
Stand: heute 06:00 · verglichen mit gestern 17:03 Uhr
```

Nachher:
```
<b>GR20 Golden · Segment 3 · ↑ Böen</b>

🌬️ <b>Böen</b> 45 km/h → <b>72 km/h</b> ↑
    Segment 3 · stärkste Stunde morgen 15:00
<blockquote expandable>Schwelle 20 km/h · Änderung über
Stunden (vorher → jetzt)
<pre>14:00 | 40 → 66
15:00 | 45 → 72
betroffen 13:00–18:00</pre></blockquote>
<i>Stand: heute 06:00 · verglichen mit gestern 17:03 Uhr</i>
```

*2. Mehrfach-Alarm, mehrere Ereignisse (Golden `abweichung_mehrfach`, Beginn-Verschiebung inklusive)*

Vorher:
```
<b>GR20 Golden · Segment 3–4, 🏁 Ziel · 4 über Schwelle</b>
Böen Segment 3 · stärkste Stunde morgen 15:00 45→72 km/h · Gewitter Segment 3 · stärkste Stunde 17:00 leicht→hoch · Hagel: ja · Niedersch Segment 3 · mehr Regen als angekündigt 4→12,5 mm · Nullgradgrenze Segment 4 · stärkste Stunde in 2 Tagen 09:00 2.400→1.850 m · Temp 🏁 Ziel · stärkste Stunde war vor 3 Tagen 12:00 12→10 °C
Böen
Stunden (vorher → jetzt)
14:00 | 40 → 66
15:00 | 45 → 72
betroffen 13:00–18:00
Niedersch-Beginn: 14:00 → 11:30 (2,5 h früher · Segment 3)
Stand: heute 06:00 · verglichen mit dem letzten Briefing
```

Nachher:
```
<b>GR20 Golden · Segment 3–4, 🏁 Ziel · 4 über Schwelle</b>

🌬️ <b>Böen</b> 45 → <b>72 km/h</b> ↑
    Segment 3 · stärkste Stunde morgen 15:00
⚡ <b>Gewitter</b> leicht → <b>hoch</b> ↑ · Hagel: ja
    Segment 3 · stärkste Stunde 17:00
🌧️ <b>Niedersch</b> 4 → <b>12,5 mm</b> ↑
    Segment 3 · mehr Regen als angekündigt
🏔️ <b>Nullgradgrenze</b> 2.400 → <b>1.850 m</b> ↓
    Segment 4 · stärkste Stunde in 2 Tagen 09:00
🌡️ <b>Temp</b> 12 → <b>10 °C</b> ↓
    🏁 Ziel · stärkste Stunde war vor 3 Tagen 12:00
⏱ <b>Niedersch-Beginn</b> 14:00 → <b>11:30</b>
    2,5 h früher · Segment 3
<blockquote expandable>Böen
Stunden (vorher → jetzt)
<pre>14:00 | 40 → 66
15:00 | 45 → 72
betroffen 13:00–18:00</pre></blockquote>
<i>Stand: heute 06:00 · verglichen mit dem letzten Briefing</i>
```

*3. Ampel-Farbsatz (kein Golden; Vorher aus Bausteinen)*

Vorher (aus Bausteinen):
```
<b>GR20 Golden · Segment 3 · ↑ Böen</b>
Böen von gelb auf orange verschärft: 40 km/h → 55 km/h
Segment 3 · stärkste Stunde morgen 15:00
Stand: heute 06:00 · verglichen mit dem letzten Briefing
```

Nachher:
```
<b>GR20 Golden · Segment 3 · ↑ Böen</b>

🌬️ <b>Böen</b> 40 km/h → <b>55 km/h</b> ↑ · gelb → <b>orange</b>
    Segment 3 · stärkste Stunde morgen 15:00
<blockquote expandable>Böen von gelb auf orange verschärft: 40 km/h → 55 km/h</blockquote>
<i>Stand: heute 06:00 · verglichen mit dem letzten Briefing</i>
```

*4. Beginn-Verschiebung allein (kein Golden; Vorher aus Bausteinen, Muster `Gewitter-Beginn: 12:00 → 10:00 (2 h früher · Ort Eins)` aus `telegram_format.md`)*

Vorher (aus Bausteinen):
```
<b>GR20 Golden · Beginn verschoben</b>
Gewitter-Beginn: 12:00 → 10:00 (2 h früher · Segment 3)
```

Nachher:
```
<b>GR20 Golden · Beginn verschoben</b>

⏱ <b>Gewitter-Beginn</b> 12:00 → <b>10:00</b>
    2 h früher · Segment 3
```
(Die Kopfzeile bleibt wörtlich, wie sie `_onset_shift_h1` heute liefert; im Beispiel gekürzt dargestellt.)

*5. Niederschlag mit Restmenge, Einzel-Alarm (kein Golden; Vorher aus Bausteinen)*

Vorher (aus Bausteinen):
```
<b>GR20 Golden · Segment 3 · ↑ Niedersch</b>
Niedersch · Schwelle 5 · 4 mm ↑ 12,5 mm · Änderung über
Segment 3 · mehr Regen als angekündigt
Bis jetzt: ~6 mm gefallen (angekündigt waren 4)
Ab jetzt: noch ~6 mm, letzter Regen gegen Fr 20:00
Stand: heute 06:00 · verglichen mit dem letzten Briefing
```

Nachher:
```
<b>GR20 Golden · Segment 3 · ↑ Niedersch</b>

🌧️ <b>Niedersch</b> 4 mm → <b>12,5 mm</b> ↑
    Segment 3 · mehr Regen als angekündigt
<blockquote expandable>Schwelle 5 · Änderung über
Bis jetzt: ~6 mm gefallen (angekündigt waren 4)
Ab jetzt: noch ~6 mm, letzter Regen gegen Fr 20:00</blockquote>
<i>Stand: heute 06:00 · verglichen mit dem letzten Briefing</i>
```

*6. Nacht-Gewitter (kein Golden; Vorher aus Bausteinen, Katalog `alarm.abweichung.nachts_ab`)*

Vorher (aus Bausteinen):
```
<b>GR20 Golden · Segment 2 · ↑ Gewitter</b>
Gewitter · Schwelle 1 Stufe · leicht ↑ hoch · Änderung über
Segment 2 · nachts ab 23:00
Stand: heute 18:00
```

Nachher:
```
<b>GR20 Golden · Segment 2 · ↑ Gewitter</b>

⚡ <b>Gewitter</b> <b>hoch</b>
    Segment 2 · nachts ab 23:00
<blockquote expandable>Schwelle 1 Stufe · leicht ↑ hoch · Änderung über</blockquote>
<i>Stand: heute 18:00</i>
```
(Sichtbar kein Vorher-Wert und kein Vergleichshinweis: die Nacht-Warnung ist eine Vorhersage für die Nacht. Der bisherige Schwellen-Satz samt Vorher-Stufe stand vorher im Telegram und steht weiter in der E-Mail; er wandert deshalb unverändert in den aufklappbaren Block, nichts fällt weg (ADR-0095, Tech-Lead-Entscheidung zu Adversary-Befund F005, 04.12.2026). Eine frühere Fassung dieses Beispiels ließ ihn mit der unzutreffenden Begründung „wie bisher“ weg.)

*7. Radar einzeln (Golden `regen_einzel`, plus `regen_spaet`)*

Vorher:
```
<b>GR20 Golden · km 0-12 · Regen in 25 Min</b>
06:25 · Regen mindestens bis morgen 00:40 · Radar reicht bis 08:55 · Ortsangabe ab 07:30 unscharf · Nass km 2-4, km 9-11 · Ausdehnung unvollständig gemessen · Gewitter ungeprüft · Starker Regen · Radar (DWD)
```

Nachher:
```
<b>GR20 Golden · km 0-12 · Regen in 25 Min</b>

🌧️ <b>Regen</b> in 25 Min
    km 0-12 · 06:25 · Regen mindestens bis morgen 00:40
<blockquote expandable>Radar reicht bis 08:55 · Ortsangabe ab 07:30 unscharf · Nass km 2-4, km 9-11 · Ausdehnung unvollständig gemessen · Gewitter ungeprüft
Intensität: Starker Regen
Quelle: Radar (DWD)</blockquote>
```

Variante `regen_spaet` (Vorher: `<b>GR20 Golden · Segment 2 · Gewitter ab Fr15:40</b>` / `morgen 15:40 · letzter Regen gegen morgen 17:10 · Radar reicht bis 09:00 · Starker Hagel/Gewitter · Radar (DWD)`), Nachher:
```
<b>GR20 Golden · Segment 2 · Gewitter ab Fr15:40</b>

⚡ <b>Gewitter</b> ab Fr15:40
    Segment 2 · morgen 15:40 · letzter Regen gegen morgen 17:10
<blockquote expandable>Radar reicht bis 09:00
Intensität: Starker Hagel/Gewitter
Quelle: Radar (DWD)</blockquote>
```

Variante Nachtrag zur amtlichen Warnung (Golden `nachtrag`, Vorher: `<b>GR20 Golden · 🏁 Ziel · Regen in 25 Min</b>` / `Ergänzung zur amtlichen Warnung` / `06:25 · Starker Regen · Radar (DWD)`), Nachher:
```
<b>GR20 Golden · 🏁 Ziel · Regen in 25 Min</b>
Ergänzung zur amtlichen Warnung

🌧️ <b>Regen</b> in 25 Min
    🏁 Ziel · 06:25
<blockquote expandable>Intensität: Starker Regen
Quelle: Radar (DWD)</blockquote>
```

*8. Radar-Bündel mehrerer Orte (Golden `regen_buendel`; Orte-Kontext)*

Vorher:
```
<b>Regen-Alarm: 2 Orte</b>
Innsbruck · Regen in 25 Min: ab 06:25 · letzter Regen gegen 07:40 · Mäßiger Regen
Lienz · Gewitter/Hagel läuft bereits: läuft bereits · Regen mindestens bis 08:10 · Gewitter
Quelle: INCA, Radar (DWD)
```

Nachher:
```
<b>Regen-Alarm: 2 Orte</b>

🌧️ <b>Regen</b> in 25 Min
    Innsbruck · ab 06:25 · letzter Regen gegen 07:40
⚡ <b>Gewitter/Hagel</b> läuft bereits
    Lienz · Regen mindestens bis 08:10
<blockquote expandable>Innsbruck: Mäßiger Regen
Lienz: Gewitter
Quelle: INCA, Radar (DWD)</blockquote>
```

(Die übrigen Onset-Golden-Fälle in `tests/golden/onset_2982/golden.json` folgen derselben Regel: Trip, Orte-Einzel „Hütte Berlin“/„Lissabon“, Orte-Zwei-Orte-Bündel, Vorschau-Payload.)

**Englisch:** Dieselbe Form mit Katalogtexten in EN (z. B. `Hours (before → now)`, `Threshold 20 km/h`, `As of today 06:00 · compared with the last briefing`); Protokoll-Token und Kürzel bleiben unübersetzt.

**Abgrenzung (nicht Teil dieser Scheibe):** amtliche Warnung und Entwarnung als eigene Nachricht samt `_embed_official_notices` (#3714); Telegram-Kurzform der Alarme, also ein Wertepaar je Zeile (#3759); E-Mail, SMS, Premium-SMS.

## Expected Behavior

- **Input:** Änderungs- oder Radar-Alarm (Trip oder Orte), Telegram im Stil `rich`, Sprache DE oder EN, Empfänger des Nutzers.
- **Output:** Eine Nachricht (bzw. je Ort eine bei Fan-out): fette Kopfzeile, je Ereignis zwei Zeilen, ein aufklappbarer Block, kursive Stand-Zeile (Änderung); Radar ohne Stand-Zeile wie bisher.
- **Side effects:** keine zusätzlichen Sendungen; Staging-Mitschrift je Nachricht wie bisher.

## Acceptance Criteria

- **AC-1:** Given ein Änderungs-Alarm mit genau einem Ereignis im Trip (Böen 45 → 72 km/h) / When das Telegram im Stil rich erzeugt wird / Then folgt auf die fette Kopfzeile eine Zeile mit Symbol, fettem Namen, Vorher-Wert, Pfeil und fettem Nachher-Wert, darunter eine eingerückte Zeile mit Segment und Zeitbezug, und die frühere Punkt-Kette mit „Schwelle … Änderung über“ steht nicht mehr sichtbar im Text.
  - Test: Echter Renderer-Aufruf mit Fixture `abweichung_wind` (DE); Zeilenstruktur, Fettdruck, Einzug, kein „Schwelle“ außerhalb des aufklappbaren Blocks.
- **AC-2:** Given ein Änderungs-Alarm mit mehreren Ereignissen (Böen, Gewitter mit Hagel, Niederschlag, Nullgradgrenze, Temperatur) / When das Telegram erzeugt wird / Then steht jedes Ereignis in genau zwei Zeilen untereinander in derselben Reihenfolge wie bisher, die lange Punkt-Kette entfällt, und die Hagel-Aussage bleibt an der Gewitter-Zeile.
  - Test: Renderer-Aufruf mit Fixture `abweichung_mehrfach`; je Ereignis zwei Zeilen, Reihenfolge, kein Zeilenumbruch-Ersatz durch „ · “.
- **AC-3:** Given ein Alarm mit Stundenreihen, Schwellen, „Änderung über“ und Kappung auf die stärksten Stunden / When das Telegram erzeugt wird / Then stehen diese Angaben vollständig in genau einem aufklappbaren Block (Stundenzeilen als Tabelle mit „betroffen 13:00–18:00“), und keine dieser Angaben fehlt gegenüber der bisherigen Nachricht.
  - Test: Renderer-Aufruf; Inhaltsvergleich Block gegen die Zeilen der bisherigen Nachricht (Inhaltsgleichheit, nicht Formgleichheit).
- **AC-4:** Given ein Ampel-Ereignis (Böen von gelb auf orange verschärft, 40 → 55 km/h) / When das Telegram erzeugt wird / Then zeigt die sichtbare Zeile Vorher- und Nachher-Zahl sowie „gelb → orange“ mit fettem Farbwort, und der volle Farbsatz steht Zeichen für Zeichen wie in der E-Mail im aufklappbaren Block.
  - Test: Renderer mit Ampel-Fixture; Zeile 1, Farbsatz im Block gleich dem Farbsatz im E-Mail-Klartext.
- **AC-5:** Given eine Beginn-Verschiebung, allein oder zusammen mit anderen Änderungen / When das Telegram erzeugt wird / Then steht sie als eigene Ereigniszeile „Name-Beginn alt → neu“ mit der Verschiebungsgröße und dem Ort in der eingerückten Zeile darunter, und die Angaben sind wörtlich dieselben wie in der bisherigen Zeile.
  - Test: Renderer-Aufruf mit Verschiebungs-Fixture, allein und im Mehrfach-Alarm.
- **AC-6:** Given ein Niederschlags-Ereignis mit Restmenge (Einzel-Alarm) und ein Nacht-Gewitter / When das Telegram erzeugt wird / Then stehen „Bis jetzt“ und „Ab jetzt“ im aufklappbaren Block, das Nacht-Gewitter zeigt Name und Stufe ohne „alt →“ mit „nachts ab …“ in der Zeile darunter und ohne Vergleichshinweis in der Stand-Zeile.
  - Test: Renderer mit Restmengen- und Nacht-Fixture; Block-Inhalt, Zeilenform, Stand-Zeile ohne „verglichen mit“.
- **AC-7:** Given ein Radar-Alarm für einen Ort bzw. eine Etappe / When das Telegram erzeugt wird / Then nennt eine sichtbare Zeile Symbol, fettes Wetterwort und Wann („Regen in 25 Min“), die eingerückte Zeile darunter Ort, Beginn und Ende, und Reichweite, Unschärfe, Nass-Zonen, Ausdehnung, Intensität und Quelle stehen im aufklappbaren Block, ohne dass eine dieser Angaben fehlt.
  - Test: Renderer mit Fixtures `regen_einzel`, `regen_spaet` und laufendem Regen („läuft bereits“ steht nur einmal); Zeilen und Block-Inhalt.
- **AC-8:** Given ein Radar-Bündel für mehrere Orte (Orte-Kontext) und ein Radar-Nachtrag zu einer amtlichen Warnung / When das Telegram erzeugt wird / Then steht je Ort ein Zweizeiler mit dem Ortsnamen in der zweiten Zeile, die Quelle genau einmal im aufklappbaren Block, und die Ergänzungszeile des Nachtrags bleibt als eigene sichtbare Zeile unter dem Kopf.
  - Test: Renderer mit Fixtures `regen_buendel` und `nachtrag`; je Ort zwei Zeilen, Quelle einmal, Bezugszeile sichtbar.
- **AC-9:** Given dasselbe Alarm-Ereignis / When es über E-Mail, SMS, Premium-SMS und Telegram-Kurzform erzeugt wird / Then sind diese vier Ausgaben Zeichen für Zeichen unverändert gegenüber dem Stand vor dem Umbau, und nur die Telegram-Langform hat ein neues Layout.
  - Test: Byte-Gleichheitstest über `tests/helpers/alarm_fixture.py` für alle Fälle in DE und EN (Vorher-Stand vor dem Umbau erzeugt); Golden-Abschnitte `betreff`, `klartext`, `sms` bleiben unverändert.
- **AC-10:** Given ein englischsprachiger Nutzer / When Änderungs- und Radar-Alarm erzeugt werden / Then stehen alle Texte der neuen Form auf Englisch (z. B. „Hours (before → now)“, „Threshold“, Quelle), Protokoll-Token und Kürzel bleiben unübersetzt, und der Katalog-Paritätstest DE/EN bleibt grün.
  - Test: Renderer-Aufruf in EN für alle Fälle; bestehender Katalog-Paritätstest.
- **AC-11:** Given Ortsnamen und Trip-Namen mit Sonderzeichen (`&`, `<`, `>`) / When das Telegram erzeugt wird / Then erscheinen sie ausgeschrieben und korrekt maskiert in Kopf, Ereigniszeilen und Block, und Telegram nimmt die Nachricht ohne den Notweg „Versand ohne Formatierung“ an.
  - Test: Renderer mit Namen `Müller & Söhne <Hütte>`; Escape in jeder Zeile; Live-Schicht prüft, dass kein HTTP-400-Fallback auftritt (AC-14).
- **AC-12:** Given der Maximalfall (alle wählbaren Größen als Ereignisse, je sechs Stunden, Beginn-Verschiebung, Bündel mit vielen Orten) / When das Telegram erzeugt wird / Then bleibt jede Nachricht unter 4096 Zeichen ohne stilles Kürzen, bei Überlauf werden zuerst die Stundenzeilen des letzten Ereignisses mit sichtbarem Hinweis gekappt, und Kopf, Ereigniszeilen, Schwellen-/Farbsatz und Stand-Zeile fehlen nie.
  - Test: Renderer mit Maximal-Fixture; Länge < 4096, Hinweis im Block bei erzwungenem Überlauf, alle Ereigniszeilen und die Stand-Zeile vorhanden, Versand ohne `_truncate_html`-Warnung.
- **AC-13:** Given zwei Nutzer mit je eigenem Trip bzw. Ortsvergleich und eigenem Telegram-Chat / When beide einen Alarm auslösen (Trip-Änderung, Orte-Fan-out je Ort, Orte-Bündel) / Then bekommt jeder Nutzer nur die Nachrichten seiner Daten an seinen Chat, und kein Ortsname oder Wert des anderen Nutzers taucht auf.
  - Test: Zwei-Nutzer-Test mit getrennten Chat-IDs gegen lokalen Fake-Telegram-Server; Zuordnung der Sendungen und Textinhalte.
- **AC-14:** Given Staging mit dem Prüfkonto / When ein echter Änderungs-Alarm und ein echter Radar-Alarm über den Alarm-Testversand zugestellt werden / Then liegt die zugestellte Mitschrift im neuen Layout vor (Ereigniszeilen, aufklappbarer Block, kursive Stand-Zeile), Telegram hat das HTML ohne Rückfall auf Klartext angenommen, und der Selftest endet mit Exit 0.
  - Test: Live-E2E in `/e2e-verify` gegen `https://staging.gregor20.henemm.com` (Kern-Schicht bleibt netzfrei); Mitschrift auf Struktur und Fehlen des Fallback-Hinweises prüfen.
- **AC-15:** Given die bisherigen Goldens und Fixtures mit der alten Textform / When die Golden-Neufreigabe läuft / Then wird ausschließlich der Telegram-Abschnitt über `tests/golden/freigabe.py` mit Art „fachlich“ und der Vorher/Nachher-Vorschau dieser Spec neu freigegeben, und alle anderen Abschnitte der Goldens bleiben unverändert.
  - Test: `tests/golden/test_alarm_golden.py` und Golden-Freigabe-Prüfung; Diff der Goldens enthält nur Telegram-Abschnitte.

## Test Plan

### Automated Tests (TDD RED)
- [ ] Test 1: GIVEN Fixture `abweichung_wind` WHEN Renderer DE THEN Kopf, Wertzeile, Einzug-Zeile, Block, kursiver Stand (AC-1)
- [ ] Test 2: GIVEN Fixture `abweichung_mehrfach` WHEN Renderer DE THEN je Ereignis zwei Zeilen, Hagel an Gewitter, keine Punkt-Kette (AC-2)
- [ ] Test 3: GIVEN Stundenreihe, Schwelle, Kappung WHEN Renderer THEN alles im EINEN Block, Inhalt gleich dem bisherigen (AC-3)
- [ ] Test 4: GIVEN Ampel-Ereignis WHEN Renderer THEN „gelb → **orange**“ sichtbar, Farbsatz im Block gleich E-Mail (AC-4)
- [ ] Test 5: GIVEN Beginn-Verschiebung allein und im Mehrfach-Alarm WHEN Renderer THEN eigene Ereigniszeile (AC-5)
- [ ] Test 6: GIVEN Restmenge und Nacht-Gewitter WHEN Renderer THEN Bis/Ab jetzt im Block, Nacht ohne „alt“ (AC-6)
- [ ] Test 7: GIVEN Radar einzeln, spät, laufend WHEN Renderer THEN Zweizeiler, Details im Block, „läuft bereits“ einmal (AC-7)
- [ ] Test 8: GIVEN Bündel und Nachtrag WHEN Renderer THEN je Ort Zweizeiler, Quelle einmal, Bezugszeile sichtbar (AC-8)
- [ ] Test 9: GIVEN alle Fälle DE und EN WHEN E-Mail, SMS, Premium-SMS, Kurzform erzeugt THEN byte-gleich zum Vorher-Stand (AC-9)
- [ ] Test 10: GIVEN EN-Nutzer WHEN Renderer THEN englische Texte, Katalog-Parität (AC-10)
- [ ] Test 11: GIVEN Sonderzeichen in Namen WHEN Renderer THEN korrekt maskiert (AC-11)
- [ ] Test 12: GIVEN Maximalfall und erzwungener Überlauf WHEN Renderer THEN < 4096, Kappungsregel, Hinweis, nichts Wesentliches fehlt (AC-12)
- [ ] Test 13: GIVEN zwei Nutzer WHEN Alarm-Versand THEN strikte Trennung gegen Fake-Telegram-Server (AC-13)
- [ ] Test 14: GIVEN Staging-Prüfkonto WHEN echter Alarm zugestellt THEN neues Layout ohne HTML-Fallback (AC-14, nur `/e2e-verify`)
- [ ] Test 15: GIVEN Goldens WHEN Neufreigabe THEN nur Telegram-Abschnitte geändert (AC-15)

Testpolitik: keine `Mock()`/`patch()`/`MagicMock`; echte Renderer-Aufrufe über `tests/helpers/alarm_fixture.py`, Versand gegen lokalen Fake-Telegram-Server. Der Vorher-Stand der anderen Kanäle wird VOR dem Umbau als Referenz festgehalten (Byte-Gleichheitstest wird zuerst grün angelegt). Goldens nur über `tests/golden/freigabe.py`. Live-E2E nur in `/e2e-verify` gegen Staging. Tests werden mit benannten Dateien aufgerufen (kein `uv run pytest` ohne Dateinamen). Mutations-Gegenprobe (Pflicht): Ereigniszeile ohne Escape, Stundenblock außerhalb des Blocks, Kappung vor Ereigniszeile statt Stundenblock, verändertes Mail-/SMS-Byte, fehlende Stand-Zeile, Radar-Quelle doppelt.

## Definition of Done

- [ ] AC-1 bis AC-15 durch benannte Tests abgedeckt und grün (Kern-Schicht ohne Netz, keine Mocks; AC-14 in `/e2e-verify`).
- [ ] Byte-Gleichheit E-Mail, SMS, Premium-SMS, Telegram-Kurzform nachgewiesen (AC-9).
- [ ] Goldens und Fixtures nur im Telegram-Abschnitt über `tests/golden/freigabe.py` (Art „fachlich“) neu freigegeben.
- [ ] `docs/reference/telegram_format.md` §2 und §4 nachgezogen, §5 Changelog ergänzt.
- [ ] Staging: echter Änderungs- und Radar-Alarm zugestellt, Selftest Exit 0.
- [ ] Keine Änderung in `.claude/hooks` oder Gate-Konfiguration nötig (kein `override`).

## Out of Scope

- Amtliche Warnung und Entwarnung als eigene Telegram-Nachricht, `_embed_official_notices` (#3714).
- Telegram-Kurzform der Alarme, ein Wertepaar je Zeile (#3759).
- E-Mail, SMS, Premium-SMS; geteilte Mail-Bausteine (`_hour_lines`, `_hours_kopf`, `_email_line`, `_where_when`, `_onset_multi_rows`, `_precip_rows`).
- „Bis jetzt/Ab jetzt“ im Mehrfach-Alarm (heute nicht im Telegram; eigenes Issue als Nebenbefund).

## Known Limitations

- `<blockquote expandable>` mit `<pre>` degradiert beim HTTP-400-Fallback des Senders zu Klartext (Inhalt bleibt erhalten; AC-14 prüft, dass der Fallback nicht eintritt).
- Symbole (Emoji) in `<pre>`-Tabellen verschieben Spalten leicht; die Stundentabelle enthält keine Symbole.
- Die Einzug-Zeile hängt an geschützten Leerzeichen; sollte Telegram sie in einem Client kürzen, bleibt die Zeile lesbar, nur ohne Einzug (Staging-Beleg in AC-14).
- Die Reserve von 200 Zeichen für Präfix und amtlichen Block ist eine Annahme; der Maximalfall-Test legt sie fest.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** kein neues ADR. Die Scheibe setzt die PO-Entscheidung 4 aus #3710 im Rahmen von ADR-0134 (Orte je Ort eine Nachricht, Wertzeile mit Symbol, aufklappbarer Rest) und ADR-0136 (Trip erste Nachricht) fort und ändert nichts an ADR-0012 (Telegram HTML), ADR-0014 (Multi-Bubble) oder ADR-0095 (Kanal-Parität, Inhalt bleibt gleich).
- **Rationale:** Ein Ereignis-Baustein für Trip und Orte (#1170), neue Texte nur über den Katalog (ADR-0104), kein stilles Kürzen (ADR-0095: nichts fällt weg).

## Changelog

- 2026-12-04: Initial spec created (Scheibe D von Issue #3710, Issue #3713)
- 2026-12-04: Fix-Runde nach Adversary (Tech-Lead-Entscheidungen): F005 Nacht-Gewitter behält den Schwellen-Satz im aufklappbaren Block (Beispiel 6 korrigiert); F006 Schlüssel `alarm.telegram.details` entfällt (nur noch 1 neuer Katalogschlüssel), `_email_line` entfällt (kein Aufrufer mehr) — die Nennungen in „Affected Files“, „Unangetastet“ und „Out of Scope“ sind damit überholt (Spec-Freeze, dort nicht geändert); F008 Freigabe nachgetragen. F004: Radar-Teil von AC-14 hat keinen deterministischen Staging-Auslöser mit Telegram-Versand; Live-Nachweis nur für den Änderungs-Alarm, Radar in der Kern-Schicht belegt, Prüfweg als Folge-Issue #3792.
