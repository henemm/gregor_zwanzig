# Adversary Dialog — feat-3760-amtlich-zeilen
Spec: docs/specs/modules/feat_3760_amtlich_kurzform_zeilen.md
Datum: 2026-12-05 09:00

## Checkliste
- [x] **Input:** amtliche Warnung und/oder Entwarnung (Trip oder Orte, Versand oder Vorschau) an einen Nutzer mit
- [x] **Output:** eine Telegram-Nachricht ohne parse_mode, mehrzeilig nach den Zeilenregeln; normalisiert ==
- [x] **Side effects:** keine; SMS, Premium-SMS, E-Mail, Telegram-Langform unverändert.
- [x] **AC-1:** Given eine amtliche Warnung eines Orts-Vergleichs mit mehreren Warnungen an verschiedenen Orten / When die Telegram-Kurzform erzeugt wird / Then steht jede Warnung samt Zeit und Ort in genau einer eigenen Zeile, und der Text ergibt normalisiert Zeichen für Zeichen die amtliche SMS.
- [x] **AC-2:** Given eine amtliche Warnung mit gemeinsamem Ort und eine Entwarnung (Orte) / When die Telegram-Kurzform erzeugt wird / Then steht der Kopf allein in der ersten Zeile, jede Warnung und jede Entwarnung in einer eigenen Zeile, das `+` am ersten Entwarn-Token, und normalisiert ist der Text die SMS. `+TS:M>- Seg 1`, `HT:M>0 Route`.
- [x] **AC-3:** Given eine amtliche Warnung mit Entwarnung im Trip-Versand an einen Nutzer mit Telegram-Kurzform und SMS / When der Alarm über den echten Versandpfad zugestellt wird / Then ist die Telegram-Nachricht mehrzeilig, normalisiert gleich der zugestellten SMS, und genau eine Zeile beginnt mit `+` gefolgt vom ersten Entwarn-Token.
- [x] **AC-4:** Given eine amtliche Warnung, deren Token die SMS-Grenze überschreiten / When SMS und Telegram-Kurzform erzeugt werden / Then entfallen in beiden dieselben Token (gleiche Fallback-Entscheidung), und der Auslassungsmarker `+k` steht im Telegram in einer eigenen letzten Zeile.
- [x] **AC-5:** Given dieselbe amtliche Warnung mit Entwarnung für einen Nutzer mit Sprache Deutsch und einen mit Englisch / When die Telegram-Kurzform erzeugt wird / Then sind Text und Zeilenstruktur identisch (ADR-0104).
- [x] **AC-6:** Given bestehende amtliche SMS, Premium-SMS, E-Mail und Telegram-Langform / When eine amtliche Warnung oder Entwarnung gerendert wird / Then sind diese Texte byte-gleich zum Stand vor der Änderung. Freigabe-Vermerk grün.
- [x] **AC-7:** PROVEN fuer den Teil ohne Staging: Versandpfad Trip notification_service.py:1564 und Orte/Vorschau alert_channel_texts.py:251 mit sep="\n", normalisiert == SMS (test_ac5_trip_warnung_und_entwarnung_im_versand, test_alert_preview_compare_paritaet). Echte Staging-Zustellung mit staging_kanal_pruefen --kanal telegram --stil kurzform: offen, Phase 7 (/e2e-verify).

## Dialog

### Runde 1
**Adversary:**
Tests (11 benannte Dateien, Nachweis adv-run.xml / adv-test-output.txt): 206 Tests, 0 Fehler. Mutationen (Original je per cmp identisch zurueck, Diffstat unveraendert):
- Gefangen: M1 Trip-sep Leerzeichen (3 rot), M2 Orte-sep (17 rot), M3 Kopf-Trenner (15 rot), M5 Entwarnblock-Trenner (2), M7 Marker `+k` Endfall (1), M8 Entwarn-Join (2), M10/M11 Nur-Entwarnung Kopf/Block (je 1), M12 untruncated-Vergleich (2).
- NICHT gefangen: M4 (Etappen-Praefix ohne Ortskopf, `S5\n!AB...` -> `S5 !AB...`), M9 (Notschnitt-Trennersuche), M13/M14 (sep in `_word_boundary_truncate` bei Nur-Entwarnung bzw. Stufe 4), M15 (Laengenlimit im Nur-Entwarnung-Pfad). M6 (Marker in Schleife) ist aequivalent (gleiche Laenge), kein Finding.
Verhalten per Sonde richtig (`S5\n!AB nur Toulon\nFR:M...`, Notschnitt `...` am Zeilenende).
Code reference: src/output/renderers/alert/official_alerts.py:2501 (Praefix-Fall), :2359 (Notschnitt), :2954 (Nur-Entwarnung gekuerzt)
Code reference: src/services/alert_channel_texts.py:251 (Orte/Vorschau == Versand, gleiche Funktion official_telegram_text, vom Preview-Service genutzt)
Code reference: src/services/notification_service.py:1564 (Trip-Versand, Kanalwahl `sms_has_allclear` unveraendert aus SMS-Aufruf Zeile 1523)
**Implementierer:** Findings F001-F003 sind Testluecken, kein Fehlverhalten; Tests ergaenzt (Nachtrag).

### Runde 2
**Adversary:**
Nachbohren: Vorschau == Versand (test_alert_preview_compare_paritaet gruen, gleiche Funktion), Entwarn-Kanalwahl bleibt SMS-Entscheidung (Aufruf 1523 ohne sep, Telegram nutzt nur den Text), DE==EN gruen, AC-6 Goldens gruen ohne Neufreigabe (SMS-Default sep=" " byte-gleich, test_3760_ac6). Keine Verhaltensabweichung gefunden, nur Testluecken:
F001 MEDIUM edge_case, official_alerts.py:2501 - Praefix-ohne-Ortskopf-Zeile (`S5`+Umbruch, Spec Zeile 80) ohne Test. Fix: Test `S5\n!..` bei uneinheitlichen Orten.
F002 LOW edge_case, official_alerts.py:2359/2424/2954 - Notschnitt mit sep ungetestet (M9, M13, M14).
F003 LOW edge_case, official_alerts.py:2953 - Nur-Entwarnung ueber Limit: Limit-Mutation unbemerkt.
AC-7: deferred to e2e-verify (kein Defekt).
Confirmations: Input/Output/Side effects, AC-1 (test_ac5_ac9), AC-2 (test_ac5_ac8, test_3760_nur_entwarnung), AC-3 (test_ac5_trip_..._versand, official_alerts.py:2501ff + notification_service.py:1564), AC-4 (test_3760_ac4, official_alerts.py:2326), AC-5 (test_3760_ac5), AC-6 (Goldens): CONFIRMED.
**Implementierer:** F001-F003 durch neue Tests geschlossen (siehe Nachtrag), src/ unveraendert.

## Herkunft der Vorbedingungen
Eigene Messung: Tests in diesem Worktree (adv-run.xml), Sonde per Skript; keine fremden Vorbedingungen.

## Verdict
VERDICT: VERIFIED (3 Testluecken F001-F003 ohne Fehlverhalten, durch Tests im Nachtrag geschlossen). AC-7 Staging offen bis /e2e-verify.

## Nachtrag: Testlücken F001–F003 geschlossen (nur Tests, src/ unverändert)

Neue Tests in `tests/tdd/test_3706_c_amtlich_zeilen.py`: `test_3760_etappen_praefix_ohne_ortskopf_eigene_zeile` (F001),
`test_3760_nur_entwarnung_ueberlang_gleicher_schnitt`, `test_3760_nur_entwarnung_ueberlang_im_echten_telegram_pfad` (F002),
`test_3760_nur_entwarnung_genau_am_limit_bleibt_vollstaendig` (F003), `test_3760_stufe4_notschnitt_mit_trenner`.
Mutations-Gegenprobe: M4, M9, M13, M15a/b/c jetzt gefangen. M14 äquivalent (Stufe-4-Notschnitt kürzt nur das blanke
Kürzel, das nie einen Trenner enthält). Lauf: Exit 0, 39 Tests, 0 Fehler (`test-green-nachtrag.xml`).

## Geprüfte Dateien

- sha256:899a8af1339e14983bef7f023aa9ee26f602d4074e97b0970c571cf1f90eafe3  src/output/renderers/alert/official_alerts.py
- sha256:4dafdfedb57e5fadc4fe13da557c3c7d5e3c2d71eb3265eb5e26996a4e115f54  src/services/alert_channel_texts.py
- sha256:ec7a6d555dd4f00a4932d53d1536e93e73daab2ca07b342fbbac66613fb37dee  src/services/notification_service.py

## Prüfbasis

- base: 7c02ee8cd0bf27bec46b75b29c5415f014675eea
- blob:5576a0c456f16375d0916dc7be3bbfa14655da28  src/output/renderers/alert/official_alerts.py
- blob:e741d15305016e5fdb766730e2cb83fe9f79b1ca  src/services/alert_channel_texts.py
- blob:34fa7b62f5cd45be3c7d8db84e9036896f716734  src/services/notification_service.py
- fp:83805d134d50a2f77f71d687687c546271f834fec9c00b25dd7a474c953f80ae  src/output/renderers/alert/official_alerts.py
- fp:5d8f18bd3e411822a5c4880608eb6fd89a6e4e03a68863e942fbc4bef2267e97  src/services/alert_channel_texts.py
- fp:82879ba472da8ab921e47486e4651b53ac28f72de5a2be5f9d7a50cb540c3e45  src/services/notification_service.py

## Geprüfte Dateien

- sha256:899a8af1339e14983bef7f023aa9ee26f602d4074e97b0970c571cf1f90eafe3  src/output/renderers/alert/official_alerts.py
- sha256:4dafdfedb57e5fadc4fe13da557c3c7d5e3c2d71eb3265eb5e26996a4e115f54  src/services/alert_channel_texts.py
- sha256:ec7a6d555dd4f00a4932d53d1536e93e73daab2ca07b342fbbac66613fb37dee  src/services/notification_service.py

## Prüfbasis

- base: 7c02ee8cd0bf27bec46b75b29c5415f014675eea
- blob:5576a0c456f16375d0916dc7be3bbfa14655da28  src/output/renderers/alert/official_alerts.py
- blob:e741d15305016e5fdb766730e2cb83fe9f79b1ca  src/services/alert_channel_texts.py
- blob:34fa7b62f5cd45be3c7d8db84e9036896f716734  src/services/notification_service.py
- fp:83805d134d50a2f77f71d687687c546271f834fec9c00b25dd7a474c953f80ae  src/output/renderers/alert/official_alerts.py
- fp:5d8f18bd3e411822a5c4880608eb6fd89a6e4e03a68863e942fbc4bef2267e97  src/services/alert_channel_texts.py
- fp:82879ba472da8ab921e47486e4651b53ac28f72de5a2be5f9d7a50cb540c3e45  src/services/notification_service.py

## Geprüfte Dateien

- sha256:899a8af1339e14983bef7f023aa9ee26f602d4074e97b0970c571cf1f90eafe3  src/output/renderers/alert/official_alerts.py
- sha256:4dafdfedb57e5fadc4fe13da557c3c7d5e3c2d71eb3265eb5e26996a4e115f54  src/services/alert_channel_texts.py
- sha256:ec7a6d555dd4f00a4932d53d1536e93e73daab2ca07b342fbbac66613fb37dee  src/services/notification_service.py

## Prüfbasis

- base: 7c02ee8cd0bf27bec46b75b29c5415f014675eea
- blob:5576a0c456f16375d0916dc7be3bbfa14655da28  src/output/renderers/alert/official_alerts.py
- blob:e741d15305016e5fdb766730e2cb83fe9f79b1ca  src/services/alert_channel_texts.py
- blob:34fa7b62f5cd45be3c7d8db84e9036896f716734  src/services/notification_service.py
- fp:83805d134d50a2f77f71d687687c546271f834fec9c00b25dd7a474c953f80ae  src/output/renderers/alert/official_alerts.py
- fp:5d8f18bd3e411822a5c4880608eb6fd89a6e4e03a68863e942fbc4bef2267e97  src/services/alert_channel_texts.py
- fp:82879ba472da8ab921e47486e4651b53ac28f72de5a2be5f9d7a50cb540c3e45  src/services/notification_service.py
