---
entity_id: fix_3794_telegram_radar_mehrteilig
type: bugfix
created: 2026-12-04
updated: 2026-12-04
status: draft
version: "1.0"
workflow: fix-3794-telegram-mehrteilig
tags: [telegram, alarm, radar, buendel, adr-0095, adr-0104]
---

# Telegram-Radar-Bündel mehrteilig statt still gekürzt

## Approval

- [ ] Approved

## Purpose

Der Radar-Alarm eines Ortsvergleichs bündelt alle betroffenen Orte in EINER Telegram-Nachricht. Ab etwa 29 Orten (Tarife standard bis 50, premium bis 200 Orte) überschreitet sie 4096 Zeichen; der Sender kürzt dann still und die hinteren Orte fehlen ohne Hinweis. Das verstößt gegen ADR-0095 (nichts fällt still weg). Neu wird ein zu langes Bündel auf mehrere Telegram-Nachrichten mit ganzen Orten aufgeteilt, jede mit „Teil i/m“ im Kopf. Passt das Bündel in eine Nachricht, bleibt sie Zeichen für Zeichen wie heute (Nebenbefund aus #3713, Issue #3794).

## Source

- **File:** `src/output/renderers/alert/render.py`
- **Identifier:** `_render_telegram_onset_multi` (Bündel), neu `render_telegram_parts(msg, lang, budget)`; `_TELEGRAM_BUDGET`

> **Schicht-Hinweis:** Python-Core (`src/output/`, `src/services/`, `src/i18n/`). Keine Go-, keine Frontend-Änderung, kein Eingriff in `.claude/hooks` oder Gate-Konfiguration.

> **Querschnitts-Prüfpunkte:**
> - **Trip/Ortsvergleich-Teilung:** Das Radar-Bündel gibt es nur im Ortsvergleich (kein Trip-Pendant); der Zweizeiler je Ort kommt weiter aus dem vorhandenen geteilten Ereignis-Baustein (#3713). Kein zweiter Zeilenbau.
> - **Mandantentrennung:** Die Änderung bewegt keine Nutzerdaten und führt keinen neuen Endpoint ein; Empfänger und `user_id` kommen unverändert aus dem Aufrufkontext. Ein Zwei-Nutzer-Test entfällt deshalb (Tech-Lead-Entscheidung); der Dispatcher-Test läuft über den echten `NotificationService`.
> - **Kanäle (ADR-0095):** Geändert wird nur die Telegram-Langform (`rich`) des Radar-Bündels. E-Mail, SMS, Premium-SMS und Telegram-Kurzform bleiben unverändert und tragen weiterhin alle Orte.
> - **i18n (ADR-0104):** neuer Kopftext nur über den Katalog `src/i18n/messages/{de,en}/alarm.json`.

## Estimated Scope

- **LoC:** Produkt ca. 60–90, dazu Tests
- **Files:** 4 Produktdateien (`render.py`, `alert_channel_texts.py`, 2 Katalogdateien) + Doku + Tests
- **Effort:** medium

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `src/output/renderers/alert/render.py` (`_render_telegram_onset_multi`, `_tg_bezug`, `_tg_onset_zeilen`, `_TELEGRAM_BUDGET`) | module | Bündel-Renderer; Budget wiederverwendet (4096 − 200 − len("[TEST] ")) |
| `src/services/alert_channel_texts.py` (`AlertChannelTexts`, `render_channel_texts`, `plan_telegram`, `TelegramPlan`, `TelegramBubble`) | module | Teile je Nachricht, Test-Präfix je Teil, Versandplan mit mehreren Blasen (fan_out) |
| `src/services/notification_service.py` (`_dispatch_alert_message`, `send_multi_location_radar_alert`, `_send_telegram_incomplete_hint`, `_embed_official_notices`) | module | bestehender Mehrblasen-Weg samt Teilzustellungs-Hinweis; Bündel-Pfad bettet keine amtliche Warnung ein |
| `src/services/compare_alert_preview_service.py` | module | Alarm-Vorschau läuft über `plan_telegram`, zeigt damit dieselben Teile |
| `src/services/validator_render_service.py` | module | ruft `render_telegram`, Ergebnis für ein einteiliges Bündel unverändert |
| `src/output/channels/telegram.py` (`_truncate_html`, `MAX_MESSAGE_LENGTH`) | module | letzte Sicherung, bleibt unverändert, darf nie mehr greifen |
| `src/i18n/messages/{de,en}/alarm.json` | katalog | neuer Schlüssel `alarm.regen.buendel_teil` |
| `tests/tdd/_3713_alarm_fixture.py` (`buendel_viele`, `buendel_orte`) | test | Fixture, für viele Orte parametrisiert |
| `docs/adr/0095`, `0104`, `0014` | doku | Kanal-Parität, i18n, Mehrblasen-Versand |
| `docs/specs/modules/feat_3713_alarm_telegram_zeilen.md` | spec | aktuelles Layout, Vorbild |

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `src/output/renderers/alert/render.py` | MODIFY | `render_telegram_parts(msg, lang, budget)` → `list[str]`; Bündel-Renderer füllt Orte gierig in Teile ≤ Budget; Teil-Kopf; ein Teil byte-identisch zu heute |
| `src/i18n/messages/de/alarm.json`, `src/i18n/messages/en/alarm.json` | MODIFY | Schlüssel `alarm.regen.buendel_teil` |
| `src/services/alert_channel_texts.py` | MODIFY | `AlertChannelTexts.telegram_parts` (Standard: `(telegram_body,)`), Test-Präfix je Teil, `plan_telegram`: mehr als ein Teil → `fan_out=True`, eine HTML-Blase je Teil |
| `src/services/notification_service.py` | UNCHANGED (voraussichtlich) | bestehender fan_out-Zweig deckt Teilzustellung ab; nur falls nötig: `extra_text` bei Mehrteil an den letzten Teil |
| `docs/reference/telegram_format.md` | MODIFY | Längenlimit-Zeile (Z. 26), bekannte Lücke #3794 (Z. 86) schließen, Changelog |
| `tests/tdd/_3713_alarm_fixture.py` | MODIFY | `buendel_viele` für beliebige Ortszahl (z. B. 60 und 200) |
| `tests/tdd/test_3794_telegram_radar_mehrteilig.py` | CREATE | Kern-Schicht: Renderer, Plan, Dispatcher, Vorschau |

## Implementation Details

**Entscheidungen (Tech Lead, aus der Analyse vom 04.12.2026):**

1. **Budget** ist das vorhandene `_TELEGRAM_BUDGET` (4096 − 200 − len("[TEST] ")). Damit bleibt jede Teilnachricht auch mit Test-Präfix unter 4096 und `_truncate_html` greift nie.
2. **Passt es, bleibt es:** Das Bündel wird wie bisher gerendert; ist es ≤ Budget, ist das Ergebnis genau ein Teil, Zeichen für Zeichen gleich dem heutigen Text (Regressionsschutz, Golden `regen_buendel` bleibt unverändert).
3. **Sonst Aufteilung:** Je Teil werden ganze Orte gierig gefüllt, bis das Budget erreicht ist. Zu einem Ort gehören sein Zweizeiler und seine Detailzeile im aufklappbaren Block desselben Teils. Reihenfolge der Orte bleibt erhalten, kein Ort fehlt, kein Ort doppelt. Ein einzelner Ort überschreitet das Budget praktisch nie (~135 Zeichen); Fallback: ein zu langer Ort steht allein in einem Teil.
4. **Kopf je Teil:** neuer Katalogschlüssel `alarm.regen.buendel_teil`: DE „Regen-Alarm: {n} Orte · Teil {i}/{m}“, EN „Rain alert: {n} locations · part {i}/{m}“; n ist die Gesamtzahl der Orte, i der Teil, m die Teilezahl. Bezugs-/Verschärfungszeile (`_tg_bezug`) und Quellzeile stehen in jedem Teil. Der Kopf des einteiligen Bündels bleibt `alarm.regen.buendel`.
5. **Test-Präfix** `[TEST] ` steht vor jedem Teil.
6. **Versand:** Jeder Teil geht als eigene Telegram-Blase über den bestehenden Mehrblasen-Weg (`fan_out`) im Dispatcher. Scheitert ein Teil, geht der bestehende Hinweis „unvollständig“ raus; scheitern alle, gilt der Kanal als nicht zugestellt (bestehendes Verhalten, `delivery_outcome` / `telegram_fully_sent`).
7. **Vorschau = Versand:** `compare_alert_preview_service` nutzt dieselbe Kette über `plan_telegram` und zeigt dieselben Teile.
8. **Unverändert:** Kurzform-Stil (SMS-Text in Telegram), E-Mail, SMS, Premium-SMS, Einzel-Radar, Änderungs-Alarm.
9. **Verworfen:** generische Mehrteil-Logik in `TelegramOutput.send` anstelle von `_truncate_html`. Sie würde die HTML-Struktur (aufklappbarer Block, Kopf) mitten im Ort zerschneiden, keine ganzen Orte liefern und alle anderen Telegram-Pfade berühren. `_truncate_html` bleibt als letzte Sicherung.

Zeilenform je Ort, Quellzeile und aufklappbarer Block bleiben wie in `docs/specs/modules/feat_3713_alarm_telegram_zeilen.md` (Beispiel 8) beschrieben.

## Expected Behavior

- **Input:** Radar-Bündel eines Ortsvergleichs mit n Orten, Telegram-Stil `rich`, Sprache DE oder EN, Empfänger des Nutzers.
- **Output:** n klein (Text ≤ Budget): eine Nachricht wie heute. n groß: m Nachrichten, je mit Kopf „Teil i/m“, ganzen Orten, Bezugs- und Quellzeile; jede ≤ 4096 Zeichen auch mit `[TEST] `.
- **Side effects:** mehrere Telegram-Blasen statt einer; bei Teilzustellung der bestehende Hinweis „unvollständig“.

## Acceptance Criteria

- **AC-1:** Given ein Radar-Bündel mit wenigen Orten, dessen Text das Budget nicht überschreitet / When das Telegram im Stil rich erzeugt wird / Then entsteht genau eine Nachricht, die Zeichen für Zeichen dem Text vor dieser Änderung entspricht und keinen Teil-Hinweis trägt.
  - Test: Renderer-Aufruf mit Fixture `regen_buendel` und `buendel_viele` mit 20 Orten (DE, EN); Byte-Vergleich gegen den vor dem Umbau erzeugten Referenztext, genau ein Teil, kein „Teil“ im Kopf.
- **AC-2:** Given ein Radar-Bündel mit 60 Orten, das nicht in eine Nachricht passt / When das Telegram erzeugt wird / Then entstehen mehrere Nachrichten, jede mit höchstens 4096 Zeichen auch mit vorangestelltem Test-Präfix, sodass das stille Kürzen im Versand nie greift.
  - Test: Renderer-Aufruf `buendel_viele` mit 60 Orten; Länge jedes Teils plus `[TEST] ` ≤ 4096, mindestens zwei Teile.
- **AC-3:** Given ein aufgeteiltes Bündel mit 60 und mit 200 Orten / When alle Teile zusammen gelesen werden / Then kommt jeder Ort genau einmal vor, in der ursprünglichen Reihenfolge, und Zweizeiler und Detailzeile eines Ortes stehen im selben Teil.
  - Test: Fixture mit 60 und 200 Orten; Ortsnamen über alle Teile einsammeln (Reihenfolge, je genau einmal), Detailzeile im aufklappbaren Block desselben Teils wie der Zweizeiler.
- **AC-4:** Given ein aufgeteiltes Bündel mit n Orten in m Teilen / When die Teile erzeugt werden / Then trägt jeder Teil im Kopf „Regen-Alarm: n Orte · Teil i/m“ (n = Gesamtzahl aller Orte), und die Bezugs-/Verschärfungszeile sowie die Quellzeile stehen in jedem Teil.
  - Test: Renderer mit Fixture, die Bezugszeile und Quelle trägt; Kopf, Teilnummern 1..m und n in jedem Teil.
- **AC-5:** Given ein englischsprachiger Nutzer und ein aufgeteiltes Bündel / When die Teile erzeugt werden / Then lautet der Kopf „Rain alert: n locations · part i/m“, Protokoll-Token und Kürzel bleiben unübersetzt, und der Katalog-Paritätstest DE/EN bleibt grün.
  - Test: Renderer in EN mit 60 Orten; Kopf je Teil; bestehender Katalog-Paritätstest.
- **AC-6:** Given ein Test-Alarm mit aufgeteiltem Bündel / When der Versandplan erstellt wird / Then steht `[TEST] ` vor jedem Teil, und der Plan enthält je Teil genau eine HTML-Blase im Mehrblasen-Modus.
  - Test: `render_channel_texts` und `plan_telegram` mit Fixture `buendel_viele`; Präfix je Teil, Anzahl der Blasen gleich Anzahl der Teile, einteiliges Bündel weiter eine Blase wie heute.
- **AC-7:** Given ein aufgeteiltes Bündel und ein echter `NotificationService` mit aufzeichnendem Telegram-Transport / When der Radar-Alarm gesendet wird / Then liegen alle Teile als getrennte Telegram-Nachrichten in der richtigen Reihenfolge beim Empfänger, jede unter 4096 Zeichen, ohne Kürzungswarnung.
  - Test: `send_multi_location_radar_alert` über echten `NotificationService` mit aufzeichnendem Transport (kein Mock-Theater); Anzahl, Reihenfolge, Länge, alle Orte vorhanden.
- **AC-8:** Given ein aufgeteiltes Bündel, bei dem der Versand eines Teils scheitert / When der Alarm gesendet wird / Then geht der bestehende Hinweis „unvollständig“ an den Empfänger; scheitern alle Teile, gilt der Telegram-Kanal als nicht zugestellt.
  - Test: aufzeichnender Transport, der gezielt Teil 2 bzw. alle Teile ablehnt; Hinweis gesendet bzw. Kanal als nicht zugestellt gemeldet.
- **AC-9:** Given ein Ortsvergleich mit aufgeteiltem Bündel / When die Alarm-Vorschau erzeugt wird / Then zeigt sie dieselben Teile in derselben Reihenfolge wie der Versand.
  - Test: `compare_alert_preview_service` mit 60 Orten; Vorschau-Blasen gleich den Versand-Teilen.
- **AC-10:** Given dasselbe Bündel mit vielen Orten / When E-Mail, SMS, Premium-SMS und Telegram-Kurzform erzeugt werden, außerdem Einzel-Radar und Änderungs-Alarm im Telegram / Then sind diese Ausgaben unverändert gegenüber dem Stand vor der Änderung und tragen weiterhin alle Orte.
  - Test: Byte-Vergleich über die Fixture-Helfer (`kanaele`, `telegram`) gegen den Vorher-Stand; Golden-Abschnitte unverändert.

## Test Plan

### Automated Tests (TDD RED)
- [ ] Test 1: GIVEN Bündel mit 20 Orten und `regen_buendel` WHEN Renderer DE/EN THEN genau ein Teil, byte-gleich zum Vorher-Stand (AC-1)
- [ ] Test 2: GIVEN 60 Orte WHEN Renderer THEN mehrere Teile, jeder + `[TEST] ` ≤ 4096 (AC-2)
- [ ] Test 3: GIVEN 60 und 200 Orte WHEN Teile gesammelt THEN jeder Ort genau einmal, Reihenfolge erhalten, Detailzeile im selben Teil (AC-3)
- [ ] Test 4: GIVEN aufgeteiltes Bündel WHEN Renderer THEN Kopf „Teil i/m“ mit Gesamtzahl n, Bezugs- und Quellzeile je Teil (AC-4)
- [ ] Test 5: GIVEN EN-Nutzer WHEN Renderer THEN „part i/m“, Katalog-Parität (AC-5)
- [ ] Test 6: GIVEN Test-Alarm WHEN `plan_telegram` THEN Präfix je Teil, je Teil eine Blase im Mehrblasen-Modus (AC-6)
- [ ] Test 7: GIVEN echter `NotificationService` mit aufzeichnendem Transport WHEN Bündel-Alarm THEN alle Teile getrennt und in Reihenfolge zugestellt (AC-7)
- [ ] Test 8: GIVEN Transport lehnt Teil 2 bzw. alle ab WHEN Alarm THEN Hinweis „unvollständig“ bzw. nicht zugestellt (AC-8)
- [ ] Test 9: GIVEN 60 Orte WHEN Alarm-Vorschau THEN gleiche Teile wie Versand (AC-9)
- [ ] Test 10: GIVEN andere Kanäle, Einzel-Radar, Änderungs-Alarm WHEN erzeugt THEN unverändert (AC-10)

Testpolitik: keine `Mock()`/`patch()`/`MagicMock`; echte Renderer-Aufrufe über die Fixture `buendel_viele` (aus `tests/tdd/_3713_alarm_fixture.py`, für 60 und 200 Orte erweitert); der Dispatcher-Test läuft über einen echten `NotificationService` mit aufzeichnendem Telegram-Transport. Der Vorher-Stand (einteiliges Bündel, andere Kanäle) wird vor dem Umbau als Referenz festgehalten. Kein Zwei-Nutzer-Test, da kein datenbewegender Endpoint (siehe Querschnitts-Prüfpunkte). Tests werden mit benannten Dateien aufgerufen (kein `uv run pytest` ohne Dateinamen). Mutations-Gegenprobe (Pflicht): Ort in zwei Teilen doppelt, letzter Ort fehlt, Budget ohne Test-Präfix gerechnet, Detailzeile im falschen Teil, Teil-Kopf ohne Gesamtzahl, Bezugs- oder Quellzeile nur im ersten Teil, `fan_out` nicht gesetzt.

## Definition of Done

- [ ] AC-1 bis AC-10 durch benannte Tests abgedeckt und grün (Kern-Schicht ohne Netz, keine Mocks).
- [ ] Einteiliges Bündel nachweislich byte-identisch zu heute.
- [ ] `docs/reference/telegram_format.md`: Längenlimit-Zeile angepasst, Lücke #3794 geschlossen, Changelog ergänzt.
- [ ] Keine Änderung in `.claude/hooks` oder Gate-Konfiguration nötig.

## Out of Scope

- Andere lange Telegram-Nachrichten (Ortsvergleich-Briefing, amtliche Warnung vieler Orte) werden nicht geändert.
- Telegram-Kurzform, E-Mail, SMS, Premium-SMS, Einzel-Radar, Änderungs-Alarm.
- Generische Mehrteil-Logik im Telegram-Sender.

## Known Limitations

- Andere lange Telegram-Nachrichten (Ortsvergleich-Briefing, amtliche Warnung vieler Orte) können weiterhin über 4096 Zeichen kommen und werden dann vom Sender gekürzt; sie liegen außerhalb dieses Issues und sind als eigener Nebenbefund zu behandeln.
- Mehrere Teile erscheinen als mehrere Telegram-Blasen; Telegram garantiert die Anzeigereihenfolge nur nach Sendereihenfolge, der Versand erfolgt deshalb nacheinander.
- Die Reserve von 200 Zeichen im Budget ist für das Bündel nicht nötig (keine eingebettete amtliche Warnung), bleibt aber bewusst bestehen, damit eine spätere Einbettung nichts sprengt.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Die Änderung setzt ADR-0095 (nichts fällt still weg) und den Mehrblasen-Weg aus ADR-0014 um und ändert keine Entscheidungsfläche. Neue Nutzertexte nur über den Katalog (ADR-0104).

## Changelog

- 2026-12-04: Initial spec created (Issue #3794, Nebenbefund aus #3713)
