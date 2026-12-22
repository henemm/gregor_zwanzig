# Context: fix-3794-telegram-mehrteilig

Issue #3794 (Nebenbefund aus #3713). Spur C.

## Request Summary

Der Radar-Alarm eines Ortsvergleichs bündelt alle betroffenen Orte in EINER Telegram-Nachricht
(`_render_telegram_onset_multi`). Je Ort ~135 Zeichen (Zweizeiler seit #3713 + Detailzeile im
aufklappbaren Block). Ab ~29 Orten > 4096 Zeichen → `TelegramOutput.send()` kürzt still per
`_truncate_html` (nur `logger.warning`), hintere Orte fehlen ohne Hinweis. Verstößt gegen
ADR-0095 (nichts fällt still weg). Betroffen: Tarife standard (bis 50 Orte) / premium (bis 200).

Zielbild (Issue): Bündel über der Grenze auf mehrere Telegram-Nachrichten aufteilen, je Nachricht
ganze Orte, Kopf mit „Teil n/m“ o. ä.

## Related Files

| Datei | Rolle |
|---|---|
| `src/output/renderers/alert/render.py:1046` `_render_telegram_onset_multi` | rendert das Bündel (Kopf `alarm.regen.buendel`, `_tg_bezug`, je Ort `_tg_onset_zeilen`, aufklappbarer Block mit Details je Ort + Quelle einmal) |
| `src/output/renderers/alert/render.py:1768` `_TELEGRAM_BUDGET = 4096 - 200 - len("[TEST] ")` | vorhandenes Budget des Änderungs-Alarms (Reserve für amtlichen Block + Test-Präfix) — wiederverwenden |
| `src/services/alert_channel_texts.py:149` `plan_telegram` / `TelegramPlan(fan_out, bubbles)` / `TelegramBubble(label, parse_mode, render)` | Versandplan; kann bereits mehrere Blasen (fan_out) |
| `src/services/notification_service.py:2238ff` `_dispatch_alert_message` Telegram-Zweig | sendet fan_out-Blasen einzeln, je Blase try/except, Teilzustellung → `_send_telegram_incomplete_hint`, alle gescheitert → Transportfehler |
| `src/services/notification_service.py:1365` `send_multi_location_radar_alert` | einziger Aufrufer des Radar-Bündels (Ortsvergleich, `compare_radar_alert.py:454`) |
| `src/services/notification_service.py:~559` | hängt bei eingebetteter amtlicher Warnung `extra_text` an `telegram_body` an (Grund für die 200-Zeichen-Reserve) |
| `src/output/channels/telegram.py:54/524` `_truncate_html`, `MAX_MESSAGE_LENGTH=4096` | letzte Sicherung (Kürzung), bleibt |
| `src/i18n/messages/{de,en}/alarm.json:66` `alarm.regen.buendel` | Kopf „Regen-Alarm: {n} Orte“ / „Rain alert: {n} locations“ |
| `tests/tdd/_3713_alarm_fixture.py` (`buendel_viele`) | Fixture für viele Orte; 20 Orte = 2717 Z. (DE) |
| `src/services/validator_render_service.py:248` | ruft `render_telegram(msg)` (Validator-Vorschau) |
| `docs/reference/telegram_format.md:26,85,86` | Regel „Kein Aufteilen auf mehrere Nachrichten“ + bekannte Lücke #3794 → anpassen |

## Existing Patterns

- Mehrere Blasen je Alarm existieren schon: Ortsvergleich-Änderungsalarm per `telegram_groups`
  (eine Blase je Ort, #1467 S2 AG3a) inkl. Teilzustellungs-Hinweis (#1370-Muster).
- Kappungsregel des Änderungs-Alarms (#3713): Renderer hält Text unter `_TELEGRAM_BUDGET`.
- Kurzform (`telegram_style="kurzform"`) sendet den SMS-Text, ist kurz → nicht betroffen.

## Dependencies / Dependents

- Renderer → `plan_telegram` → `_dispatch_alert_message` → `TelegramOutput.send`.
- Test-Alarm-Präfix `[TEST] ` steht vor der Blase (über `texts`).
- Alert-Log/Backoff werten `delivery_outcome`/`telegram_fully_sent` aus — Teilzustellung muss
  dort korrekt ankommen (bestehender fan_out-Zweig macht das).

## Existing Specs

- `docs/specs/modules/feat_3713_alarm_telegram_zeilen.md` (aktuelles Layout)
- `docs/specs/modules/fix_1914_radar_telegram_style.md`, `fix_1741_telegram_kappungshinweis.md`
- ADR-0095 Kanal-Parität (nichts fällt still weg)

## Risks

- Aufteilung muss `extra_text` (eingebettete amtliche Warnung) berücksichtigen → Budget mit Reserve.
- Quelle/aufklappbarer Block je Teil: Details eines Ortes müssen im selben Teil stehen wie der Ort.
- Teilzustellung (Teil 2 scheitert) darf nicht still bleiben → fan_out-Zweig mit Hinweis nutzen.
- Andere lange Telegram-Nachrichten (Ortsvergleich-Briefing, amtliche Warnung vieler Orte) können
  ebenfalls >4096 werden — außerhalb dieses Issues; ggf. Nebenbefund.

## Analysis

**Type:** Bugfix (stiller Datenverlust im Telegram-Kanal, ADR-0095).

**Befund verifiziert:** Einziger Bündel-Pfad ist Ortsvergleich-Radar
(`send_multi_location_radar_alert` → `build_onset_message` → `render_channel_texts` →
`plan_telegram` → `_dispatch_alert_message`). Dieser Pfad bettet keine amtliche Warnung ein
(`official_notices` wird nicht übergeben), `extra_text` entfällt hier. Die Alarm-Vorschau
(`compare_alert_preview_service._onset`) nutzt dieselbe Kette inkl. `plan_telegram` → zeigt
`telegram_bubbles` → Vorschau = Versand automatisch.

### Affected Files

| Datei | Change |
|---|---|
| `src/output/renderers/alert/render.py` | MODIFY: neue öffentliche `render_telegram_parts(msg, lang, budget)` → `list[str]`; Bündel-Renderer teilt Orte gierig in Teile ≤ Budget (ganze Orte, Reihenfolge erhalten); Teil-Kopf mit „Teil i/m“; Bezugszeile und Quellzeile in jedem Teil; ≤ Budget → genau 1 Teil byte-identisch zu heute |
| `src/i18n/messages/{de,en}/alarm.json` | MODIFY: `alarm.regen.buendel_teil` („Regen-Alarm: {n} Orte · Teil {i}/{m}“ / „Rain alert: {n} locations · part {i}/{m}“) |
| `src/services/alert_channel_texts.py` | MODIFY: `AlertChannelTexts.telegram_parts` (Default = `(telegram_body,)`), `render_channel_texts` füllt sie (Präfix je Teil); `plan_telegram`: >1 Teil → `TelegramPlan(fan_out=True, …)` eine HTML-Blase je Teil |
| `src/services/notification_service.py` | voraussichtlich keine Änderung (fan_out-Zweig mit Teilzustellungs-Hinweis existiert); `_embed_official_notices` hängt `extra_text` an `telegram_body` — bei Mehrteil an letzten Teil (Konsistenz, falls künftig genutzt) |
| `docs/reference/telegram_format.md` | MODIFY: Zeile 26 (Aufteilen jetzt für Radar-Bündel), Zeile 86 Lücke geschlossen, Changelog |
| Tests `tests/tdd/test_3794_*.py` | CREATE |

**Scope:** ~4 Produktivdateien, ~60–90 LoC. **Risiko:** mittel — Versandpfad aller
Ortsvergleich-Radar-Alarme; Normalfall (≤ Budget) muss byte-identisch bleiben (Golden/Regression).

### Technical Approach

1. Budget = vorhandenes `_TELEGRAM_BUDGET` (4096 − 200 − len("[TEST] ")).
2. Bündel rendern wie bisher; passt es → 1 Teil (unverändert).
3. Sonst: Kopf/Bezug/Quelle je Teil fix, Orte (Zweizeiler + Detailzeile im Block desselben Teils)
   gierig füllen bis Budget; m = Anzahl Teile; Kopf „{n} Orte · Teil i/m“, n = Gesamtzahl.
   Ein einzelner Ort überschreitet das Budget nie (~135 Z.) — dennoch Fallback: Ort allein in Teil.
4. `plan_telegram` liefert je Teil eine Blase (fan_out) → bestehende Fehlerhärtung: ein Teil
   scheitert → Hinweis „unvollständig“, alle scheitern → Transportfehler.
5. Kurzform (SMS-Text) unverändert, nicht betroffen.

**Verworfen:** generische Mehrteil-Logik in `TelegramOutput.send` (statt `_truncate_html`):
würde HTML-Struktur (aufklappbarer Block, Kopf) mitten im Ort zerschneiden, keine „ganzen Orte“,
und alle anderen Telegram-Pfade verändern (größerer Blast-Radius). Bleibt als Sicherung.

### Open Questions

Keine Produktfrage offen: Issue nennt Zielbild (ganze Orte, „Teil n/m“). Andere potenziell
lange Telegram-Nachrichten (Ortsvergleich-Briefing, amtliche Warnung vieler Orte) außerhalb des
Scopes — als Nebenbefund prüfen.
