# Context: feat-3760-amtlich-zeilen (#3760, Scheibe C aus #3706)

## Request Summary
Telegram-Kurzform der amtlichen Warnung und Entwarnung (Trip + Orte, Versand + Vorschau) mehrzeilig:
ein Token (Warnung = Kürzel+Stufe+Zeit+Ort) je Zeile, Kopf eigene Zeile, `+`-Entwarnblock mit `+`
am ersten Entwarn-Token, `+k` eigene Zeile. Normalisiert Zeichen für Zeichen == amtliche SMS; SMS,
Premium-SMS, Mail, Telegram-Langform byte-gleich. Spec: `docs/specs/modules/feat_3706_telegram_kurzform_zeilen.md`
(freigegeben 2026-12-03), ACs der Scheibe C: AC-5, Warnungs-Anteile AC-9/AC-12/AC-13.

## Related Files
- `src/output/renderers/alert/official_alerts.py` — `_sms_pack` (2307), `_word_boundary_truncate`,
  `_sms_pack_with_fallback` (2378), `render_official_alert_sms` (2441), `render_official_allclear_sms_block` (2904),
  `render_official_alert_sms_with_allclears` (2914). Kopf `"{scope}: "`, Präfix `_stage_prefix` (`"S5 "`),
  Token-Join `" "`, Marker `" +k"`, Entwarnblock `" +TOK TOK"`.
- `src/services/alert_channel_texts.py:237` `official_telegram_text` — Kurzform = SMS-Text (Orte-Versand
  `notification_service.py:1976`, Orte-Vorschau `compare_alert_preview_service.py:234`).
- `src/services/notification_service.py:1523-1576` Trip-Versand: Kurzform sendet `sms_body` direkt.
- `_compare_allclear_channels` (634) / Trip-Kanalwahl (1526): Entwarnung zählt für Kurzform nur, wenn
  sie in der SMS steht — bleibt so (gleiche Kürzung per Konstruktion).
- RED: `tests/tdd/test_3706_c_amtlich_zeilen.py` (xfail strict, 3 Tests); Helfer `tests/helpers/kurzform_zeilen.py`.

## Existing Patterns
Scheibe B (#3759, `render.py`): Parameter `telegram`/`tg`, `_trenner(tg)` → `("\n", block)`; alle
Trenner ein Zeichen → identische Längen-Buchhaltung und Kürzung. `AlertChannelTexts.telegram_kurzform`.
Amtlich braucht keinen Blockmarker (keine Orts-Blöcke, erwartete Zeilen ohne Leerzeile).

## Dependencies / Dependents
SMS-Pfad (`sms`, `premium_sms`, Vorschau `head.sms`, `validator_render_service.py:381`) bleibt auf Default `" "`.
Goldens `tests/golden/amtliche_warnungen/` enthalten keine Telegram-Kurzform → keine Golden-Neufreigabe.
Bestandstests mit amtlicher Kurzform-Gleichheit: `test_telegram_kurzstil_compare_official_alert.py`,
`test_slf_bulletin_kanaele.py`, `test_telegram_kurzstil_trip_alert.py` (umstellen auf `normalisiere(tg) == sms`).

## Risks
- Kopf/Präfix: Leerzeichen innerhalb des Kopfs (`S5 Seg 3:`) muss bleiben, nur das Trenn-Leerzeichen nach dem
  Doppelpunkt wird Umbruch (Regel 2).
- `_word_boundary_truncate` sucht `" "` — im Telegram-Modus dieselbe Schnittstelle finden (praktisch unerreichbar).
- `body[:limit]` Notschnitt: gleiche Längen → gleiche Position.

## Analysis

**Type:** Feature (Folge-Scheibe C der freigegebenen Spec #3706; Summe 2 → Kontext + Analyse in einem Durchgang).

### Affected Files (Change Type)
| Datei | Change | Inhalt |
|---|---|---|
| `src/output/renderers/alert/official_alerts.py` | MODIFY | Keyword `sep: str = " "` durch `_sms_pack`, `_word_boundary_truncate`, `_sms_pack_with_fallback`, `render_official_alert_sms`, `render_official_allclear_sms_block`, `render_official_alert_sms_with_allclears`; Default = SMS byte-gleich |
| `src/services/alert_channel_texts.py` | MODIFY | `official_telegram_text(style="kurzform")` ruft mit `sep="\n"` (Orte-Versand + Orte-Vorschau) |
| `src/services/notification_service.py` | MODIFY | Trip-Versand Kurzform: eigener Telegram-Text mit `sep="\n"` statt `sms_body` |
| `tests/tdd/test_3706_c_amtlich_zeilen.py` | MODIFY | xfail-Marker entfernen |
| Bestandstests mit amtlicher Kurzform-Gleichheit | MODIFY | auf `normalisiere(tg) == sms` umstellen (grep im RED-Schritt) |
| `docs/reference/telegram_format.md`, `sms_format.md` | MODIFY | Variantenzeile/Historie amtlich |

### Scope / Risk
~60–100 LoC Produktivcode, 3 Dateien. Risiko mittel: amtlicher Warnpfad aller Nutzer, aber Default-Trenner
`" "` hält SMS/Premium/Vorschau byte-gleich (Goldens `tests/golden/amtliche_warnungen` sichern das ab).

### Technical Approach (V1 „Trenner-Parameter", wie Scheibe B)
- Trenner `sep` (je ein Zeichen) ersetzt jedes Trenn-Leerzeichen zwischen Kopf und Token, zwischen Token,
  vor dem Auslassungsmarker `+k` und vor dem Entwarnblock sowie zwischen Entwarn-Token. Innere Leerzeichen
  (Token + Zeit + Ort, Kopf `S5 Seg 3:`, Präfix `S5 ` vor dem Ortskopf) bleiben.
- Kopf: `"{scope}:" + sep`; ohne einheitlichen Umfang ist der Kopf nur das Präfix `"S5" + sep`.
- Gleiche Längen → identische Kürzungs-/Fallback-Entscheidung (AC-13 per Konstruktion).
- `_word_boundary_truncate(text, limit, sep)`: Schnittstelle = letztes `" "` oder `sep`.
- Kein Blockmarker nötig (amtlich hat keine Orts-Blöcke).
- Entwarn-Kanalwahl (`in_sms`) unverändert: Telegram-Kurzform trägt Entwarnung genau dann, wenn die SMS sie trägt.

### Vorher / Nachher (Beispiel Orte, aus RED-Test)
Vorher (eine Zeile): `nur Hyeres: !WG:M Do23-Fr04 RA:M Fr07-13 +TS:M>- Seg 1 HT:M>0 Route`
Nachher:
```
nur Hyeres:
!WG:M Do23-Fr04
RA:M Fr07-13
+TS:M>- Seg 1
HT:M>0 Route
```

### Open Questions
Keine — Format-Detailfragen sind laut Spec an Claude delegiert (Regeln 1–7), Spec ist freigegeben.
