# Adversary Dialog — fix-3794-telegram-mehrteilig
Spec: docs/specs/modules/fix_3794_telegram_radar_mehrteilig.md
Datum: 2026-12-04 19:58

## Checkliste
- [x] **Input:** Radar-Bündel eines Ortsvergleichs mit n Orten, Telegram-Stil `rich`, Sprache DE oder EN, Empfänger des Nutzers.
- [x] **Output:** n klein (Text ≤ Budget): eine Nachricht wie heute. n groß: m Nachrichten, je mit Kopf „Teil i/m“, ganzen Orten, Bezugs- und Quellzeile; jede ≤ 4096 Zeichen auch mit `[TEST] `.
- [x] **Side effects:** mehrere Telegram-Blasen statt einer; bei Teilzustellung der bestehende Hinweis „unvollständig“.
- [x] **AC-1:** Given ein Radar-Bündel mit wenigen Orten, dessen Text das Budget nicht überschreitet / When das Telegram im Stil rich erzeugt wird / Then entsteht genau eine Nachricht, die Zeichen für Zeichen dem Text vor dieser Änderung entspricht und keinen Teil-Hinweis trägt.
- [x] **AC-2:** Given ein Radar-Bündel mit 60 Orten, das nicht in eine Nachricht passt / When das Telegram erzeugt wird / Then entstehen mehrere Nachrichten, jede mit höchstens 4096 Zeichen auch mit vorangestelltem Test-Präfix, sodass das stille Kürzen im Versand nie greift.
- [x] **AC-3:** Given ein aufgeteiltes Bündel mit 60 und mit 200 Orten / When alle Teile zusammen gelesen werden / Then kommt jeder Ort genau einmal vor, in der ursprünglichen Reihenfolge, und Zweizeiler und Detailzeile eines Ortes stehen im selben Teil.
- [x] **AC-4:** Given ein aufgeteiltes Bündel mit n Orten in m Teilen / When die Teile erzeugt werden / Then trägt jeder Teil im Kopf „Regen-Alarm: n Orte · Teil i/m“ (n = Gesamtzahl aller Orte), und die Bezugs-/Verschärfungszeile sowie die Quellzeile stehen in jedem Teil.
- [x] **AC-5:** Given ein englischsprachiger Nutzer und ein aufgeteiltes Bündel / When die Teile erzeugt werden / Then lautet der Kopf „Rain alert: n locations · part i/m“, Protokoll-Token und Kürzel bleiben unübersetzt, und der Katalog-Paritätstest DE/EN bleibt grün.
- [x] **AC-6:** Given ein Test-Alarm mit aufgeteiltem Bündel / When der Versandplan erstellt wird / Then steht `[TEST] ` vor jedem Teil, und der Plan enthält je Teil genau eine HTML-Blase im Mehrblasen-Modus.
- [x] **AC-7:** Given ein aufgeteiltes Bündel und ein echter `NotificationService` mit aufzeichnendem Telegram-Transport / When der Radar-Alarm gesendet wird / Then liegen alle Teile als getrennte Telegram-Nachrichten in der richtigen Reihenfolge beim Empfänger, jede unter 4096 Zeichen, ohne Kürzungswarnung.
- [x] **AC-8:** Given ein aufgeteiltes Bündel, bei dem der Versand eines Teils scheitert / When der Alarm gesendet wird / Then geht der bestehende Hinweis „unvollständig“ an den Empfänger; scheitern alle Teile, gilt der Telegram-Kanal als nicht zugestellt.
- [x] **AC-9:** Given ein Ortsvergleich mit aufgeteiltem Bündel / When die Alarm-Vorschau erzeugt wird / Then zeigt sie dieselben Teile in derselben Reihenfolge wie der Versand.
- [x] **AC-10:** Given dasselbe Bündel mit vielen Orten / When E-Mail, SMS, Premium-SMS und Telegram-Kurzform erzeugt werden, außerdem Einzel-Radar und Änderungs-Alarm im Telegram / Then sind diese Ausgaben unverändert gegenüber dem Stand vor der Änderung und tragen weiterhin alle Orte.

## Dialog

### Runde 1
**Adversary:**
Tests: tests/tdd/test_3794_telegram_radar_mehrteilig.py 50 passed; zusammen mit test_3713_* (3 Dateien), test_i18n_ratsche_narrow_telegram, test_i18n_keine_hartkodierten_nutzertexte_python, unit/test_i18n_katalog_paritaet: 165 passed, 0 failed (Ausgabe: adversary-test-run.txt, adversary-test-run-2.txt).

Mutationen (String-Ersetzung, Sicherung im Scratchpad bak/, danach diff identisch, `git diff --stat` unveraendert 6 Dateien/84+/11-):
- Ort doppelt in zwei Teilen (render.py:1091-1094): rot (ac2[60-de])
- letzter Teil/Ort fehlt (render.py:1096-1099): rot (ac3[60-de])
- Budget 4096 statt 4096-200-7 (render.py:1803): rot (ac2[200-en])
- Budget OHNE Test-Praefix, aber mit 200 Reserve: GRUEN (siehe F002, aequivalent durch Reserve)
- Teil-Kopf ohne Gesamtzahl (n=len(g)): rot (ac4)
- Bezugszeile nur in Teil 1: rot (ac4); Quellzeile nur in Teil 1: rot (ac3)
- Test-Praefix nur vor Teil 1 (alert_channel_texts.py:141): rot (ac6)
- `fan_out` False (alert_channel_texts.py:178): rot (ac6)
- Aufruf `render_telegram_parts` entfernt (alert_channel_texts.py:130): rot (ac6)
- Teilen auch ohne Budgetueberschreitung (render.py:1954): rot (ac1)
- `buendel = True` (jeder Alarm teilbar, render.py:1953): GRUEN (F001)
Randfaelle selbst gemessen: Budget = len(Text) ergibt 1 Teil, Budget = len-1 ergibt 2 Teile; DE/EN 28..200 Orte, jeder Teil <= Budget (max 3859 <= 3889); Budget 100 (kleiner als ein Ort) ergibt je Ort ein Teil, kein Verlust, keine Endlosschleife. Kurzform: plan_telegram (alert_channel_texts.py:168) prueft `kurzform` vor Teilen, SMS-Text unveraendert. `_embed_official_notices` (notification_service.py:559) aendert nur telegram_body; `send_multi_location_radar_alert` (notification_service.py:1425-1435) uebergibt keine official_notices, also im Buendel-Pfad nicht erreichbar (F003, latent). AC-8-Umstellung 60 auf 100 Orte: schwaecht die Zusicherung nicht, sie ergaenzt eine Pruefung (letzter Teil m/m wird nach gescheitertem Teil 2 trotzdem gesendet, keine Serie bricht ab); die Mutation-Gegenprobe fuer Teil 2 bleibt moeglich.

Findings:
Finding F001: Severity MEDIUM, Category edge_case. `buendel = msg.source == COMPARE_RADAR_SOURCE and len(msg.events) > 1`; auf True verdrahtet bleibt die ganze Suite gruen. Spec AC-10 (Einzel-Radar/Aenderungs-Alarm unveraendert) ist nur fuer Texte unter dem Budget geprueft; ein Aenderungs-Alarm ueber Budget wuerde sonst im Radar-Buendel-Layout zerlegt. Remediation: Test mit uebergrossem Nicht-Buendel (Aenderungs-Alarm / Einzel-Radar mit vielen Ereignissen) erwartet genau einen Teil.
Code reference: src/output/renderers/alert/render.py:1953
Finding F002: Severity LOW, Category anti_pattern. Die 200-Zeichen-Reserve verdeckt das Test-Praefix im Budget; Entfernen von len("[TEST] ") ist durch keinen Test sichtbar (aequivalent, solange Reserve >= 7). Kein Produktfehler.
Code reference: src/output/renderers/alert/render.py:1803
Finding F003: Severity LOW, Category edge_case. (Default telegram_parts, zusammen mit notification_service.py:559). `replace(texts, telegram_body=...)` laesst telegram_parts veraltet (ohne amtlichen Block). Heute nicht erreichbar (Buendel traegt keine official_notices), aber bei spaeterer Einbettung wuerde der Block in Mehrteil-Versand fehlen. Remediation: in _embed_official_notices telegram_parts mitfuehren oder Kommentar/Test.
Code reference: src/services/alert_channel_texts.py:51
Code reference: src/services/notification_service.py:559

**Implementierer:** (Tech-Lead-Antwort nicht eingegangen; Adversary-Pruefung selbststaendig)

### Runde 2
**Adversary:**
Zweite Runde: Wirkung an der Stelle des Nutzers geprueft. Versand-Test (ac7/ac8) laeuft ueber echten NotificationService und lokalen HTTP-Stub (kein Mock); Mutation `fan_out=False` und `Aufruf entfernt` wurden dort/ im Plan rot, d.h. die Zusicherung wird am Wirkort geprueft, nicht nur im Renderer. Vorschau (ac9) nutzt plan_telegram, dieselbe Quelle. Kopf-Kuerzung: gepackt wird mit kopf_max (i=m=n), endgueltiger Kopf nie laenger, Gesamtgrenze gemessen eingehalten. Keine weiteren Funde. Offen: F001 (Testluecke) sollte vor Merge mit einem Test geschlossen werden.
**Implementierer:**

## Herkunft der Vorbedingungen

Vorbedingungen (Fixture buendel_viele, Vorher-Stand tests/fixtures/alarm_3794_mehrteilig/vorher.json) stammen aus dem Repo-Stand vor dem Umbau; keine nutzerseitigen Vorbedingungen.


## Runde 3 / Fix-Verifikation (F001)
**Adversary:**
Produktcode unveraendert (render.py und alert_channel_texts.py byte-gleich zur Runde-1-Sicherung). Neue Tests geprueft: `test_ac10_nicht_buendel_ueber_budget_bleibt_ein_teil` erzwingt das Ueber-Budget per Budget = halbe Textlaenge (5 Faelle x DE/EN) und vergleicht byte-gleich mit render_telegram plus Kopfzeilen-Pruefung; `test_ac10_aenderungs_alarm_ueber_budget_plan_eine_blase` nutzt das echte `_TELEGRAM_BUDGET` (24 Ereignisse, mit Praefix), prueft telegram_parts, fan_out False, eine HTML-Blase. Beide pruefen an der Wirkstelle (render_telegram_parts, plan_telegram).
Code reference: src/output/renderers/alert/render.py:1953
Code reference: src/services/alert_channel_texts.py:177
Mutation erneut per String-Ersetzung (Sicherung im Scratchpad, danach diff identisch, git diff --stat unveraendert):
- `buendel = True` (render.py:1953): jetzt ROT (nicht_buendel[regen_einzel-de]) - F001 geschlossen.
- `buendel = len(msg.events) > 1` (Quelle weg): ROT (abweichung_mehrfach-de).
- `buendel = source == COMPARE_RADAR_SOURCE` (len>1 weg): gruen. Aequivalent in der Praxis: ein Einzel-Ort-Radar ist ~135 Zeichen und kann das Budget nie ueberschreiten; kein Nutzerpfad (LOW, wie F002 dokumentiert).
Tests: 177 passed, 0 failed (adversary-test-run-3.txt).
F002 bleibt LOW (aequivalent, Reserve). F003 ist ausgegliedert in Issue #3798 (latent, nicht erreichbar).
**Implementierer:** Tests F001 ergaenzt, Produktcode unveraendert.

Confirmation: AC-1 CONFIRMED (Text <= Budget ergibt [text]); Evidence: Budgetgrenze gemessen, ac1-Tests, Mutation rot.
Code reference: src/output/renderers/alert/render.py:1954
Confirmation: AC-2 CONFIRMED; Evidence: max Teil 3859 <= 3889, Mutation Budget 4096 rot.
Code reference: src/output/renderers/alert/render.py:1091
Confirmation: AC-3 CONFIRMED; Evidence: Ort als Einheit (Zeilen+Detail), Mutationen doppelt/fehlt rot.
Code reference: src/output/renderers/alert/render.py:1062
Confirmation: AC-4 CONFIRMED; Evidence: Kopf n/i/m, Bezug, Quelle je Teil, Mutationen rot.
Code reference: src/output/renderers/alert/render.py:1075
Confirmation: AC-5 CONFIRMED; Evidence: EN-Kopf, Paritaetstest gruen.
Code reference: src/i18n/messages/en/alarm.json:67
Confirmation: AC-6 CONFIRMED; Evidence: Praefix je Teil, fan_out, Blase je Teil, Mutationen rot.
Code reference: src/services/alert_channel_texts.py:177
Confirmation: AC-7 CONFIRMED; Evidence: echter Dispatcher, alle Teile in Reihenfolge.
Code reference: src/services/alert_channel_texts.py:130
Confirmation: AC-8 CONFIRMED; Evidence: bestehender fan_out-Zweig, Hinweis bei Teilzustellung, Umstellung auf 100 Orte staerkt den Test.
Code reference: src/services/alert_channel_texts.py:176
Confirmation: AC-9 CONFIRMED; Evidence: Vorschau ueber plan_telegram.
Code reference: src/services/alert_channel_texts.py:168
Confirmation: AC-10 CONFIRMED (mit F001 Testluecke)
Code reference: src/output/renderers/alert/render.py:1953

## Verdict

VERDICT: VERIFIED
Produktcode haelt allen ACs stand; F001 durch Tests geschlossen (Mutation rot), F002 LOW aequivalent, F003 ausgegliedert (#3798). Tests 177 passed, 0 failed.

## Geprüfte Dateien

- sha256:90871d567eeec0ff0ffe2874791aaebafdc90e055de122d04aaf60b3477a1713  src/i18n/messages/en/alarm.json
- sha256:63b53cae0db7836eedffa7893be70cccb0b1c613360b0367e83a5d456e9e2d14  src/output/renderers/alert/render.py
- sha256:1ea121721b0b310a0c3fbf44cc74e6267e390b0ded80806fbe0b74d62df9259f  src/services/alert_channel_texts.py
- sha256:fc793401d4978961301bb972b72ff299f2513c71e8826d1519e8bd79553d6102  src/services/notification_service.py

## Prüfbasis

- base: c666a27a75f18b23e0ceb04ac25775cda8a5aec7
- blob:45f6911dbc60fe0878b5a76d04036a96154a2f21  src/i18n/messages/en/alarm.json
- blob:b23228c1a6438a71b881316081431e66b242503b  src/output/renderers/alert/render.py
- blob:083bc14b6c2f76480ab43f6b24715f74f125cbc6  src/services/alert_channel_texts.py
- blob:a5500abc4925a9c1d401db5ca2d0fd70d5289172  src/services/notification_service.py
- fp:44182436095b5137956a8fb0835b1568fd5219826a9cc5b640b8b820c30f1c0f  src/i18n/messages/en/alarm.json
- fp:eef53773e0abb571e44eea88fb413cf4ba13a2b9755da7e13036fd0c5a9c2327  src/output/renderers/alert/render.py
- fp:fb892a2820ea27900fffe7eae99b51b1226a8e210bc10b36ca13a200e793adc6  src/services/alert_channel_texts.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/services/notification_service.py

## Geprüfte Dateien

- sha256:90871d567eeec0ff0ffe2874791aaebafdc90e055de122d04aaf60b3477a1713  src/i18n/messages/en/alarm.json
- sha256:63b53cae0db7836eedffa7893be70cccb0b1c613360b0367e83a5d456e9e2d14  src/output/renderers/alert/render.py
- sha256:1ea121721b0b310a0c3fbf44cc74e6267e390b0ded80806fbe0b74d62df9259f  src/services/alert_channel_texts.py
- sha256:fc793401d4978961301bb972b72ff299f2513c71e8826d1519e8bd79553d6102  src/services/notification_service.py

## Prüfbasis

- base: c666a27a75f18b23e0ceb04ac25775cda8a5aec7
- blob:45f6911dbc60fe0878b5a76d04036a96154a2f21  src/i18n/messages/en/alarm.json
- blob:b23228c1a6438a71b881316081431e66b242503b  src/output/renderers/alert/render.py
- blob:083bc14b6c2f76480ab43f6b24715f74f125cbc6  src/services/alert_channel_texts.py
- blob:a5500abc4925a9c1d401db5ca2d0fd70d5289172  src/services/notification_service.py
- fp:44182436095b5137956a8fb0835b1568fd5219826a9cc5b640b8b820c30f1c0f  src/i18n/messages/en/alarm.json
- fp:eef53773e0abb571e44eea88fb413cf4ba13a2b9755da7e13036fd0c5a9c2327  src/output/renderers/alert/render.py
- fp:fb892a2820ea27900fffe7eae99b51b1226a8e210bc10b36ca13a200e793adc6  src/services/alert_channel_texts.py
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  src/services/notification_service.py
