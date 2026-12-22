# Context: feat-3759-alarm-zeilen (#3759, Scheibe B aus #3706)

## Request Summary
Telegram-Kurzform von Änderungs- und Radar-Alarmen (Trip + Orte) mehrzeilig: ein Wertepaar je Zeile,
je Ort ein Block, `[TEST]` und amtlicher Hinweis je eine eigene Zeile. Normalisiert (Umbrüche → ein
Leerzeichen) ist die Telegram-Kurzform Zeichen für Zeichen die Alarm-SMS; SMS/Premium-SMS byte-gleich.
Spec: `docs/specs/modules/feat_3706_telegram_kurzform_zeilen.md` (freigegeben 2026-12-03, Zeilenregeln 1-7,
Ansatz V1 „Trenner-Parameter“). ACs der Scheibe: AC-3, AC-4, AC-8/9/10/11 (Alarm-Anteile), AC-12/13.
Vorbedingung aus dem Auftrag erledigt: #3756 (Orte-Telegram-Fehler) und #3706 sind live und geschlossen.

## Related Files
| Datei | Rolle |
|---|---|
| `src/output/renderers/alert/render.py` | `render_sms` → `_render_sms_body` (Kopf + Token, `_fit_tokens_with_overflow` Z. ~2169), `_render_sms_onset` (Einzel-Radar, Kopf `: ` + `UP …`-Token + Onset-Token + Zonen), `_render_sms_onset_multi` (Orte-Radar `1:R@… 3:R@…`), `_render_sms_onset_shift_only`, Präfix `Erg ` (Nachtrag) |
| `src/services/alert_channel_texts.py` | `AlertChannelTexts` (frozen dataclass), `render_channel_texts` (prefix `[TEST] `, sms_suffix), `plan_telegram` (Kurzform = heute `texts.sms_body`) |
| `src/services/notification_service.py` | Versand `_send_alert…` Z. ~2168: `render_channel_texts` → `_embed_official_notices` (`dataclasses.replace`, erhält neue Felder) → `plan_telegram`; `_AMTL_HINWEIS_SMS_SUFFIX = " + amtl. Warnung s. E-Mail/Telegram"` |
| `src/services/compare_alert_preview_service.py` | Vorschau nutzt denselben Baustein (`render_channel_texts` + `plan_telegram`), braucht keine eigene Änderung, wenn `plan_telegram` das neue Feld liest |
| `tests/tdd/test_3706_b_alarm_zeilen.py` | RED-Tests (xfail strict) für diese Scheibe |
| `tests/helpers/kurzform_zeilen.py` | `normalisiere`, `zeilen`, `bloecke`, `pruefe_paritaet_mehrzeilig` |

## Existing Patterns
- A1 (Trip-Briefing) und A2 (Orte-Briefing, Commit 97f60dcb2): Trenner-Parameter (`" "` SMS, `"\n"` Telegram),
  Auswahl/Kürzung immer an der SMS-Form gemessen, Blöcke `"\n\n"`; `+k Orte` als eigener Schlussblock.
- Hier: Token-Trenner `"\n"` (gleiche Länge wie `" "`), Blockgrenze mit Ein-Zeichen-Marker, erst am Ende zu
  `"\n\n"` aufgelöst → Kürzung/harter Endschnitt positionsgleich. `[TEST] ` → `[TEST]\n`,
  Suffix ` + amtl. …` → `\n+ amtl. …`.

## Dependencies / Dependents
- Leser von `sms_body` (SMS, Premium-SMS, Vorschau-`sms`) bleiben unverändert.
- Bestehende Kurzform-Tests, die `telegram == sms` zusichern, müssen auf `normalisiere(tg) == sms` +
  Zeilenstruktur umgestellt werden: u. a. `test_telegram_kurzstil_trip_alert.py`,
  `test_alarm_kurzform_unabhaengig_von_kanal_auswahl.py`, `test_alert_etappen_praefix_kurzform.py`,
  `test_fix_1767_nowcast_mehrort_kurzform.py`, `test_onset_menge_kanalparitaet.py`, `test_radar_alert_telegram_style.py`,
  weitere Onset-Paritätstests; Goldens `tests/golden/scheduler_texte/texte.{de,en}.txt` falls Alarm-Kurzform enthalten.
- Amtliche Warnung/Entwarnung (eigener Pfad `official_telegram_text`) gehört zu Scheibe C (#3760), nicht hier.

## Risks
- Kürzungs-Parität: Blockmarker muss Länge 1 haben, sonst kippt Budget-Entscheidung zwischen SMS und Telegram.
- Harter Endschnitt `body[:limit]` im Degenerationsfall: positionsgleich nur mit Ein-Zeichen-Trennern.
- Onset-Einzelradar: `UP 1.0>3.0 ` endet mit Leerzeichen → im Telegram eigene Zeile; Zonen-Suffix ` km…` bleibt am Token (Regel 3).
- Viele Paritätstests mit `==` werden rot → Teil der Scheibe, LoC-Budget ≤250 im Auge behalten.

## Analysis

**Type:** Feature (Folge-Scheibe B einer freigegebenen Spec; Score 2, Context+Analyse kombiniert).

### Affected Files
| Datei | Change | Grund |
|---|---|---|
| `src/output/renderers/alert/render.py` | MODIFY | `render_sms(..., telegram=False)`; Trenner durch `_render_sms_body`, `_fit_tokens_with_overflow`, `_render_sms_onset`, `_render_sms_onset_multi`, `_render_sms_onset_shift_only`, Nachtrags-Präfix `Erg ` |
| `src/services/alert_channel_texts.py` | MODIFY | `AlertChannelTexts.telegram_kurzform` (Default = `sms_body`), `render_channel_texts` rendert sie mit gleichem Limit, `[TEST]`/Hinweis als eigene Zeile; `plan_telegram` Kurzform liest das neue Feld |
| `tests/tdd/test_3706_b_alarm_zeilen.py` | MODIFY | xfail-Marker entfernen (GREEN) |
| bestehende Alarm-Kurzform-Paritätstests | MODIFY | `tg == sms` → `normalisiere(tg) == sms` (+ Mehrzeiligkeit); Liste ergibt der erste Testlauf |
| `docs/reference/telegram_format.md`, `sms_format.md` | MODIFY | Variantenzeile Alarm |

`compare_alert_preview_service.py` und `notification_service.py` brauchen voraussichtlich keine Änderung:
beide gehen über `render_channel_texts` + `plan_telegram`; `_embed_official_notices` nutzt `dataclasses.replace`.

### Technical Approach (V1 der Spec)
- Token-Trenner `"\n"` statt `" "` (gleiche Länge); Blockgrenze als Ein-Zeichen-Marker `"\x1e"`, erst nach
  Kürzung und hartem Endschnitt zu `"\n\n"` aufgelöst → Auswahl, `+k`-Zählung und Endschnitt positionsgleich zur SMS.
- Köpfe `X: ` → `X:` + Trenner (Regel 2); `UP a>b ` (Verschärfung) und `Erg ` eigene Zeile.
- Blöcke nur, wo Ereignisse ein `location_label` tragen (Orte-Änderung mit/ohne Positionen, Orte-Radar-Bündel);
  Trip-Alarm bleibt ein Block (ein Kopf). Überlauf `+k` als eigene Zeile, im Blockfall als eigener Block.
- Zonen-Suffix ` km…` und Onset-Token mit inneren Leerzeichen bleiben am Token (Regel 3).
- `render_channel_texts`: Telegram-Kurzform = `prefix.rstrip()+"\n"` (falls Präfix) + Kurzform-Render + `"\n"+suffix.lstrip()`.

### Scope / Risk
2 Produktivdateien, ca. 60-90 LoC Produktiv + Testumstellungen; Risiko mittel (Alarmpfad, aber SMS per
Default-Trenner byte-gleich; Telegram-Kurzform ändert sich nur im Zeilenbild, normalisiert identisch).

### Open Questions
Keine Produktfragen: Format-Detailfragen sind laut Spec an den Tech Lead delegiert (Zeilenregeln 1-7).
