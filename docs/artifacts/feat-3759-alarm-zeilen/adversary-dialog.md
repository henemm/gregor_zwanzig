# Adversary Dialog — feat-3759-alarm-zeilen
Spec: docs/specs/modules/feat_3759_alarm_kurzform_zeilen.md
Datum: 2026-12-05 07:49

## Checkliste
- [x] **Input:** Änderungs- oder Radar-Alarm (Trip oder Orte, Versand oder Vorschau) an einen Nutzer mit
- [x] **Output:** eine Telegram-Nachricht ohne parse_mode, mehrzeilig nach den Zeilenregeln; normalisiert == Alarm-SMS.
- [x] **Side effects:** keine; SMS, Premium-SMS, E-Mail, Telegram-Langform unverändert.
- [x] **AC-1:** Given ein Änderungsalarm eines Trips über mehrere Segmente (`S3-4 Seg 3-4, Ziel:`) mit mehreren Wertänderungen / When die Telegram-Kurzform erzeugt wird / Then steht der Kopf allein in der ersten Zeile, jedes Wertepaar in einer eigenen Zeile, und der Text ergibt normalisiert Zeichen für Zeichen die Alarm-SMS.
- [x] **AC-2:** Given ein Radar-Alarm eines Trips oder eines Orts-Vergleichs mit Beginn-Zeit / When die Telegram-Kurzform erzeugt wird / Then steht der Ort bzw. die Ortsnummer mit dem Radar-Token in einer Zeile je Ort, Token mit innerem Leerzeichen bleiben ungeteilt, und normalisiert ist der Text die Alarm-SMS.
- [x] **AC-3:** Given ein Änderungs- oder Radar-Alarm eines Orts-Vergleichs mit mehreren Orten / When die Telegram-Kurzform erzeugt wird / Then beginnt jeder Ort nach dem ersten einen neuen Block mit genau einer Leerzeile davor; ein Bündelkopf wie `Alpe Nord, Joch Mitte:` bleibt eine Zeile.
- [x] **AC-4:** Given ein Test-Alarm mit Präfix `[TEST]` bzw. ein Alarm mit Hinweis `+ amtl. Warnung s. E-Mail/Telegram` / When die Telegram-Kurzform erzeugt wird / Then steht `[TEST]` allein in der ersten Zeile bzw. der Hinweis als eine einzige letzte Zeile.
- [x] **AC-5:** Given ein Alarm, dessen Token die SMS-Grenze überschreiten / When SMS und Telegram-Kurzform erzeugt werden / Then entfallen in beiden dieselben Token, und der Überlauf `+k` steht im Telegram in einer eigenen Zeile.
- [x] **AC-6:** Given derselbe Alarm für einen Nutzer mit Sprache Deutsch und einen mit Englisch / When die Telegram-Kurzform erzeugt wird / Then sind Text und Zeilenstruktur identisch (ADR-0104).
- [x] **AC-7:** Given bestehende Alarm-SMS, Premium-SMS, E-Mail und Telegram-Langform / When ein Alarm gerendert wird / Then sind diese Texte byte-gleich zum Stand vor der Änderung.
- [x] **AC-8:** PROVEN fuer den Teil ohne Staging: normalisiere(tg)==sms in 577 Kombinationen (Fuzz, Runde 1), Versand notification_service.py:2240 und Vorschau compare_alert_preview_service.py:148/187 ueber denselben plan_telegram-Baustein. Echte Staging-Zustellung mit staging_kanal_pruefen --kanal telegram --stil kurzform: offen, Phase 7 (/e2e-verify).

## Dialog

### Runde 1
**Adversary:**
Tests (14 benannte Dateien, 231 Tests, 0 rot): docs/artifacts/feat-3759-alarm-zeilen/pytest_round1.txt.
Confirmation AC-1/AC-2/AC-3/AC-5: CONFIRMED
Code reference: src/output/renderers/alert/render.py:2089 (render_sms telegram=True), :2116 (Blockmarker erst am Ende zu Leerzeile), :2190 (_sms_body_tokens, Ortswechsel = Block), :2217 (_fit_tokens_with_overflow, 1-Zeichen-Trenner => gleiche Auswahl wie SMS)
Evidence: Fuzz ueber 6 Fixture-Faelle x DE/EN x Limits 20-140 x [TEST]/Hinweis x Ortsnummern (577 Kombinationen): normalisiere(tg)==sms, kein 0x1e-Leck, keine Dreifach-Umbrueche. SMS/Plain/Telegram-Langform gegen Basisstand ffc0b20c0 (Dateien aus git show in Kopie): 0 Abweichungen (AC-7).
Confirmation AC-4/AC-6: CONFIRMED
Code reference: src/services/alert_channel_texts.py:141-150 (prefix.rstrip()+"\n", Hinweis lstrip mit "\n"), :180 (plan_telegram nutzt telegram_kurzform; Versand notification_service.py:2240 und Vorschau compare_alert_preview_service.py:148/187 teilen denselben Plan). _embed_official_notices nutzt dataclasses.replace, Feld bleibt erhalten.
Confirmation AC-7: CONFIRMED (Fuzz-Diff 0, Goldens test_3237 gruen, keine Golden-Freigabe geaendert). AC-8: offen, Staging (/e2e-verify).
Hinweise des Developers: (a) sachgerecht, sogar staerker (Token mit innerem Leerzeichen je Zeile, +k separat geprueft). (b) reproduziert: nur bei Limit kleiner Kopf+Token (z.B. limit=21), SMS hat vorbestehend doppeltes Leerzeichen, Telegram dann 'Ziel:\n\n+7'. Praxisirrelevant, LOW. (c) akzeptiert, folgt Ereignisreihenfolge der SMS. (d) Umstellungen auf pruefe_paritaet_mehrzeilig verlieren keine Zusicherung (Parity + Mehrzeiligkeit haerter); amtliche Warnung bleibt bewusst tg==sms (Scheibe C).
Mutationen (String-Ersetzung, Sicherung im Scratchpad, danach per diff identisch): GEFANGEN: Block->\n, Block->Leerzeichen, [TEST] ohne Umbruch, Hinweis ohne Umbruch, plan_telegram->sms_body, Radar-Einzelkopf einzeilig, Radar-Multi ohne Blockgrenze, onset_shift-Kopf, Erg ohne Umbruch, Aenderung ohne Ortsbloecke, +k immer Leerzeichen (Trip), +k nicht im Budget, telegram-Flag wirkungslos.
NICHT GEFANGEN: (M6) UP-Verschaerfungstoken `UP a>b` nicht in eigener Zeile (render.py:895-902); (M9b) onset_shift-Tokens mit " ".join statt Zeilen (render.py:594-602, nur ein Token im Test); (M14/M15) +k im Orte-Fall als Schlussblock (Leerzeile) statt nur Zeile (render.py:2217ff, Spec Implementation Details), nur Trip-Ueberlauf getestet.
Finding F001: MEDIUM, edge_case, Code reference: src/output/renderers/alert/render.py:895 - UP-Token-Zeile nirgends fuer Telegram geprueft; Spec nennt 'UP a>b in eigener Zeile'. Remediation: Test mit AlertMessage.verschaerfung + Telegram-Zeilenliste.
Finding F002: LOW, edge_case, Code reference: src/output/renderers/alert/render.py:594 - mehrere onset_shift-Tokens je Zeile ungetestet. Remediation: Fixture mit 2 Verschiebungen.
Finding F003: LOW, edge_case, Code reference: src/output/renderers/alert/render.py:2217 - Orte-Ueberlauf (+k Schlussblock, Radar und Aenderung) ungetestet. Remediation: Test mit 20 Orten, letzter Block `+k`.
Finding F004: LOW, edge_case, Code reference: src/services/alert_channel_texts.py:143 - bei Limit < Kopf+Token entstehen Leerzeile/Endumbruch in tg (Degenerationsfall, SMS identisch fehlerhaft). Kein Handlungsbedarf noetig.
**Implementierer:**

### Runde 2
**Adversary:**
Runde 2 (Nachbohren): Hinweis/[TEST]-Pfad an der wirkenden Stelle: Mutationen in alert_channel_texts.py:143 (Praefix) und :143-144 (Hinweis) werden von test_3706_b gefangen, Versand und Vorschau teilen plan_telegram (alert_channel_texts.py:180), Test test_alarmvorschau_versandbaustein und test_compare_alarm_einstellung_auslieferung_kette gruen. Kein weiterer Verbraucher konstruiert AlertChannelTexts direkt (nur alert_channel_texts.py:145), Default telegram_kurzform=sms_body ist kein Ausweichpfad. Keine HIGH/CRITICAL-Funde; F001-F003 sind Testluecken, keine Fehlverhalten.
**Implementierer:**

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict

VERDICT: VERIFIED mit Nachbesserungsempfehlung (F001 MEDIUM Testluecke UP-Zeile; F002/F003 LOW). AC-8 offen bis /e2e-verify.

## Geprüfte Dateien

- sha256:4f96046ebb3de136042c534026590fb1fd90a76bc9825896e7e0866fff7e32c1  src/output/renderers/alert/render.py
- sha256:0980a347b4dd747a49fc208d2644f40b159bd91fdc66c8e841bc7a843763237f  src/services/alert_channel_texts.py

## Prüfbasis

- base: ffc0b20c089ecfaaa566b8b2a712b99cb3bf709e
- blob:a8f14ef19a863968d0a7c2a042bc6d43b84d7eaf  src/output/renderers/alert/render.py
- blob:e8b033f03dec0e88187884b8e156a9e51eddd72c  src/services/alert_channel_texts.py
- fp:11d6b1d8950edc86b1b8cd9d393eb37cf475afd3bdb83de06d8912ea09a5ae92  src/output/renderers/alert/render.py
- fp:c3cc584971592628c2b7d5b489eac5d96c56f93a691b083f1b0fd1be4f7100fb  src/services/alert_channel_texts.py

## Nachtrag Orchestrator: Mutationsluecken F001-F003 geschlossen

Tests ergaenzt in tests/tdd/test_3706_b_alarm_zeilen.py (13 passed): F001 UP-Token eigene Zeile (Trip- und Orte-Radar), F002 zwei Beginn-Verschiebungen je eigene Zeile, F003 Orte-Ueberlauf +k als eigener Schlussblock (Aenderung und Radar). Je Mutation rot nachgewiesen (Trenner nach UP-Token, " ".join der Shift-Tokens, over_sep=sep in Aenderungs- und Radar-Pfad), Rueckkopie per diff identisch, Produktivdateien md5-gleich.

## Geprüfte Dateien

- sha256:4f96046ebb3de136042c534026590fb1fd90a76bc9825896e7e0866fff7e32c1  src/output/renderers/alert/render.py
- sha256:0980a347b4dd747a49fc208d2644f40b159bd91fdc66c8e841bc7a843763237f  src/services/alert_channel_texts.py

## Prüfbasis

- base: ffc0b20c089ecfaaa566b8b2a712b99cb3bf709e
- blob:a8f14ef19a863968d0a7c2a042bc6d43b84d7eaf  src/output/renderers/alert/render.py
- blob:e8b033f03dec0e88187884b8e156a9e51eddd72c  src/services/alert_channel_texts.py
- fp:11d6b1d8950edc86b1b8cd9d393eb37cf475afd3bdb83de06d8912ea09a5ae92  src/output/renderers/alert/render.py
- fp:c3cc584971592628c2b7d5b489eac5d96c56f93a691b083f1b0fd1be4f7100fb  src/services/alert_channel_texts.py
