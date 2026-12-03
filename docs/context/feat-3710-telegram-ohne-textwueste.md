# Context: feat-3710-telegram-ohne-textwueste

Issue #3710 (Konzept + PO-Entscheidungen 02.12.2026), Kurzform #3706. Auftrag: „Telegram ohne Textwüste umsetzen; Spec zur Freigabe vorlegen“ (autark).
Bibliothek / Prototyp-Ausgaben: https://claude.ai/artifact/Ege3HtKtEdzUi1wirP47zL (Version 2, 12 Szenarien, Ist vs. Konzept vs. Kurzform alt/neu).

## Request Summary

Telegram-Nachrichten (Trip, Orte, Kurzform, Alarm/amtliche Warnung) sollen keine Textwüste mehr sein. PO-Entscheidungen (#3710 Kommentar 02.12.2026):

1. **Orte:** eine Nachricht je Ort (Variante A, „Steckbrief“), plus eine Kopf-Nachricht (Abo-Name · Briefing-Art · Datum, „N Orte: …“, ggf. Hinweis „Warnungen nicht abrufbar“). Kein „Ortsvergleich“ mehr; auch ein einzelner Ort. Vergleichstabelle (B) verworfen. Behebt nebenbei: 4096-Grenze ließ ganze Orte weg.
2. **Trip:** Kopf + Kurzübersicht in **einer** Nachricht, „Achtung“-Block oben (oder „✅ nichts Auffälliges“), Stundentabellen je Segment bleiben.
3. **Kurzform:** inhaltlich **identisch zur SMS**; nur jedes Wertepaar (Token) in eigener Zeile, je Ort/Etappe (O1/E1…) ein neuer Block (Leerzeile), Kopf wie „S3 Seg 3:“ bleibt eine Zeile. AC: Umbrüche→Leerzeichen normalisiert == SMS-Text, Zeichen für Zeichen.
4. **Alarm + amtliche Warnung:** ein Ereignis je Zeile (Symbol, fetter Name, alt → **neu** Pfeil; zweite Zeile Ort/Zeit), Stunden und Quellen aufklappbar (`<blockquote expandable>`).

Konzept-Regeln (#3710 Body): Antwort zuerst (Achtung-Block mit Ampelpunkt, schlimmster Wert, Uhrzeit, Ort); ein Wert pro Zeile mit Symbol; Fett/Ampelpunkt nur ab Ampel gelb; Rest aufklappbar (nichts fällt weg); Ausblick als `<pre>`-Tabelle (englische Kürzel nur in Tabellen, PO 02.12.); „· 14 Uhr“ statt `@14`.

## Related Files (Ist, aus Explore-Lauf)

| Bereich | Datei:Zeile |
|---|---|
| Sender, 4096-Kürzung, parse_mode, 400-Fallback, Mitschrift | `src/output/channels/telegram.py` :26, :54 `_truncate_html`, :487 `send`, :583, :574 |
| Trip-Bubbles | `src/output/renderers/narrow.py` :809 `render_telegram_bubbles_mit_ampel`, Kopf :900, Warn-Bubble :918, Kurzübersicht :944-1036 (`_overview_line` :546), Segment-Tabellen `_narrow_table` :157, Ausblick :1058, Aktionen :1073 |
| Trip-Aufruf / Modell | `src/output/renderers/trip_report.py:347-381`; `TripReport.telegram_bubbles` `src/app/models.py:971` |
| Trip-Versand | `src/services/notification_service.py:956-1005` (kurzform :956-966 sendet `report.sms_text`, parse_mode=None) |
| Orte-Renderer (eine Nachricht) | `src/output/renderers/comparison.py:754` `render_compare_telegram`, Block `_telegram_location_block` :860, Warnung als Klartext :914, Kürzung `_fit_telegram` :987 |
| Orte-Kanaltexte / Kurzform | `src/services/compare_briefing_aufbau.py:166-194` (`compare_kanaltexte_rendern`; kurzform → `(sms, sms)`) |
| Orte-Versand | `scheduler_dispatch_service.py:1036` → `_apply_catchup_hint` :353 → `notification_service.send_compare_report` :1674, parse_mode=None :1743-1748 |
| Stil-Wahl | Trip `TripReportConfig.telegram_style` (`models.py:1048`); Orte `display_config.telegram_style` (`compare_alert_channels.effective_compare_telegram_style` :69) |
| SMS-Text (Kurzform-Quelle) | `sms_trip.py:572/579` → `sms/__init__.py render_sms` → `tokens/render.py:96 render_line`; Orte `render_compare_sms` (comparison.py, ≤160) |
| Änderungs-/Radar-Alarm | `src/output/renderers/alert/render.py:1734 render_telegram`, `_hour_lines` :1532, `_ampel_satz` :247, `_stand_footer` :1587, Onset :1021/:1007; Planung `src/services/alert_channel_texts.py:149-160 plan_telegram`; Versand `_dispatch_alert_message` notification_service :2066 |
| Amtliche Warnung/Entwarnung | `src/output/renderers/alert/official_alerts.py:2171 render_official_alert_telegram`, :2869 allclear; `_official_telegram_rich` notification_service :617; Trip :1435, Orte :1811/:1933 |
| i18n | `src/i18n/messages/{de,en}/telegram.json`, `vergleich.*`, `alarm.*`, `warnung.*` |
| Staging-Mitschrift | `src/output/channels/staging_mitschrift.py` (je Bubble eine JSONL-Zeile, Text wie gesendet) |

## Existing Patterns

- Multi-Bubble-Versand existiert schon für Trip (Schleife in `send_trip_report`, Tastatur an letzter Bubble, Hinweis „unvollständig“ bei Teilfehlern) und für Orte-Änderungsalarm je Ort (`_group_bubble`). Das Orte-Briefing kann denselben Weg nehmen.
- HTML-Escaping über `_esc` (alert/render.py), ADR-0012; Fallback ohne parse_mode bei HTTP 400 vorhanden (strippt Tags → `<blockquote expandable>` degradiert zu Klartext, nichts geht verloren).
- Ampel: `faerbt_an`, `gelb_oder_schlechter`, `hat_ampel` (`src/app/ampel.py`); Orte `resolve_ampel(preset)` comparison.py:832. „Achtung“ existiert in Telegram noch nicht.
- Kurzform ist heute bereits exakt `sms_text` (Trip, Orte, Alarm) → die neue Kurzform ist eine reine Umbruch-Transformation des SMS-Strings an Token-Grenzen.

## Dependencies / Dependents

- Golden-Tests (byte-genau), die sich ändern: `tests/golden/telegram_briefing/briefing_normalstil.{de,en}.txt`, `tests/golden/abweichungs_radar_alarm/*.txt` (Abschnitt telegram), `tests/golden/compare_briefing_aufbau/versand_{kurzform,langform}.telegram.txt`.
- Validatoren über Staging-Mitschrift: `kanal_validator.py --kontext vergleich` (#3574, `_telegram_pruefung_orte.py`) prüft die Orte-Nachricht → muss auf mehrere Nachrichten je Ort umgestellt werden.
- Frontend-Kanalvorschau (Compare-Preview `compare_preview_service.py`) zeigt die Telegram-Nachricht → bei mehreren Nachrichten anpassen.
- Doku: `docs/reference/telegram_format.md` (§2 Varianten), ADR-0014 (Trip-Blasenstruktur) und Orte-Regel `parse_mode=None` → neues ADR nötig.
- Offene Nachbar-Issues: #3705 (Ausblick-Wörter DE außerhalb von Tabellen — wird durch `<pre>`-Tabelle teils obsolet), #3703 (EN-Hinweis deutsch).

## Risks

- **Umfang:** weit über Scoping-Limit (±250 LoC / 5 Dateien) → Umsetzung in Scheiben nötig (Kurzform, Orte, Trip, Alarm, Warnung), je Scheibe eigener PR.
- `<blockquote expandable>` und `<details>`-Ersatz: Telegram-HTML kennt nur `blockquote expandable`; `<pre>` darin wurde im Prototyp angenommen.
- 4096 je Bubble: Orte-Steckbrief mit allen Werten ~1300 Zeichen → unkritisch; Trip-Kopf+Kurzübersicht+Achtung kann wachsen → Bubble-Längenprüfung.
- Rate-Limit: je Ort eine Nachricht → 8 Orte = 9 Nachrichten; Drossel 18/60 s je Chat reicht, aber mehrere Abos gleichzeitig beachten.
- Kanal-Parität (ADR-0095): Inhalt bleibt gleich, nur Darstellung — „nichts fällt weg“ muss per Test gesichert sein.
- Kurzform-Umbruch: Tokens enthalten Leerzeichen innerhalb (z. B. „R11:30 2,5 h früher“, „Alpe Nord, Joch Mitte:“) → Umbruchregel darf nicht naiv an jedem Leerzeichen trennen; Token-Grenzen müssen aus dem Token-Renderer kommen, nicht aus String-Split.

## Analysis

**Type:** Feature (Umbau Ausgabeformat eines Kanals, Inhalt bleibt gleich).

### Zuschnitt (Entscheidung Tech Lead)

Gesamtumfang ca. 1.200 LoC über ~15 Dateien → nicht in einem Workflow. Aufteilung in Scheiben, je eigener Workflow/PR mit eigener Spec (Plan-Agent: Sammel-Spec veraltet nach dem ersten Merge):

| Scheibe | Issue | Inhalt | LoC ca. |
|---|---|---|---|
| **A (dieser Workflow)** | #3710 | Orte: Kopf-Nachricht + eine HTML-Nachricht je Ort (Steckbrief), ADR-0134, gemeinsamer Helfer `telegram_blocks`, Versand als Nachrichtenliste, Orte-Validator nachgezogen | 350–400 |
| B | #3706 (Auftrag) | Kurzform: SMS-Text mit einem Wertepaar je Zeile, Block je O{n}/E{n}, für Trip/Orte/Alarm/Warnung | ~200 |
| C | #3712 | Trip: Kopf + Warnung + Kurzübersicht in einer Nachricht, „Achtung“-Block bzw. „✅ nichts Auffälliges“, Hinweise aufklappbar, Ausblick als `<pre>` | ~250 |
| D | #3713 | Änderungs-/Radar-Alarm: ein Ereignis je Zeile, Stunden aufklappbar | ~200 |
| E | #3714 | Amtliche Warnung/Entwarnung: eine Warnung je Block, Quellen aufklappbar | ~200 |

Scheibe A zuerst: größter Nutzen (heute fallen ganze Orte weg), erste Strukturänderung → trägt das ADR und die Helfer, auf denen C–E aufbauen. Scheibe A überschreitet ±250 LoC, weil Renderer, Versand und Staging-Validator zusammen ausgeliefert werden müssen (sonst ist die Staging-Prüfung rot); bewusst, im Spec-Scope ausgewiesen.

Kurzform (Scheibe B): Variante C des Plan-Agenten — SMS-Renderer liefern die bereits gekürzte Token-Liste je Block (Kopf + Tokens); `sms = " ".join`, Kurzform = Kopf-Zeile, ein Token je Zeile, Leerzeile vor jedem Block. Nie den fertigen String an Leerzeichen splitten. Invariante-Test: Umbrüche → Leerzeichen == SMS-Text, über alle vier Pfade, DE/EN.

### Affected Files (Scheibe A)

| Datei | Change |
|---|---|
| `src/output/renderers/telegram_blocks.py` | CREATE: `wert_zeile` (Symbol, Label, Wert; Ampelpunkt + `<b>` nur ab gelb), `aufklappbar` (`<blockquote expandable>`), `pre_tabelle`; Escaping `_esc` |
| `src/output/renderers/comparison.py` | MODIFY: neue Funktion liefert `list[str]` (Kopf + je Ort); `_fit_telegram` entfällt im Normalstil |
| `src/services/compare_briefing_aufbau.py` | MODIFY: Telegram-Kanaltext als Liste (Kurzform: `[sms]`) |
| `src/services/scheduler_dispatch_service.py` | MODIFY: `_apply_catchup_hint` setzt Hinweis in die Kopf-Nachricht |
| `src/services/notification_service.py` | MODIFY: `send_compare_report` Schleife über Nachrichten, Normalstil `parse_mode="HTML"`, Kurzform `None`; Teilfehler → Hinweis „unvollständig“ wie beim Trip |
| `src/services/compare_preview_service.py` | MODIFY: Vorschau-Text = Nachrichten mit Leerzeile verbunden (kein Frontend-Konsument) |
| Staging-Validator Orte (`_telegram_pruefung_orte.py`, `_kanal_parser.py`, `kanal_validator.py` in `.claude/hooks`) | MODIFY: Orte-Telegram als Kopf + je Ort prüfen |
| `src/i18n/messages/{de,en}/vergleich.json` | MODIFY: „N Orte: …“, „Weitere Werte“, „ohne Wert: …“ |
| ADR-0134, `docs/reference/telegram_format.md` | CREATE/MODIFY |
| Golden `tests/golden/compare_briefing_aufbau/versand_langform.telegram.txt` u. a. | MODIFY |

### Technical Approach (Scheibe A)

- Kopf-Nachricht: `<b>{Abo}</b> · {Briefing-Art} · {Datum}`, ggf. Hinweis „Warnungen nicht abrufbar“, Zeile „N Orte: a, b, c“ (Katalog, DE/EN).
- Je Ort eine Nachricht: `<b>📍 Name</b>`; amtliche Warnungen (Ampelpunkt, fetter Name, Zeitraum); die ersten 7 Werte der Telegram-Liste je eine Zeile `Symbol Label Wert` (Ampelpunkt + Fett nur ab gelb; Stunde als „· 14 Uhr“ DE / „· 14:00“ EN statt `@14`); Rest („Weitere Werte“, „ohne Wert: …“, 3-Tages-Ausblick als `<pre>`-Tabellen, Ersatzquellen-Hinweis) in `<blockquote expandable>`.
- Kein Wegfall: je Ort ≤ ~1.300 Zeichen; Sicherung bleibt `_truncate_html` im Sender. Test: Menge der Werte alt == neu.
- HTTP-400-Fallback strippt Tags → Klartext, nichts geht verloren (bestehend).
- Kurzform-Stil der Orte unverändert (eine Nachricht SMS-Text) bis Scheibe B.

### Risiken / Vorbedingungen

- `<blockquote expandable>` mit `<pre>` darin: im Prototyp 91 Nachrichten von Telegram angenommen (#3710).
- Rate-Limit: 9 Nachrichten bei 8 Orten; Drossel 18/60 s je Chat genügt, Sende-Slot wartet sonst (max 30 s).
- Staging-Validator muss im selben PR umgestellt werden.

### Open Questions

Keine Produktfragen offen; PO-Entscheidungen 1–4 vom 02.12.2026 decken Scheibe A.
