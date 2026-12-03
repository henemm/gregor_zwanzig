# Adversary Dialog — feat-3342-orte-vortag-vergleich
Spec: docs/specs/modules/feat_3342_orte_vortag_vergleich.md
Datum: 2026-12-03 12:03

## Checkliste
- [x] **Input:** Orte-Abo mit `display_config.show_yesterday_comparison = true`, ausführliche E-Mail bzw. ausführliches Telegram, mit Vortag-Stand.
- [x] **Output:** E-Mail mit Block „Vergleich zum Vortag“ (eine Zeile je Ort mit Vortag); Telegram mit Zeile „Ggü. Vortag: …“ je Ort. Ohne Schalter, ohne Vortag, bei Kompakt, SMS und Premium-SMS: nichts Neues.
- [x] **Side effects:** je planmäßigem Briefing neue Datei `__vortag_<Datum>` je Ort (höchstens 7 Tage); sonst keine.
- [x] **AC-1:** Given ein bestehendes Orte-Abo ohne Feld `show_yesterday_comparison` / When das Briefing zugestellt wird / Then kommen E-Mail, Telegram, SMS und Premium-SMS inhaltlich unverändert an, ohne Block „Vergleich zum Vortag“.
- [x] **AC-2:** Given ein Orte-Abo mit eingeschaltetem „Vergleich mit gestern“, ausführlicher E-Mail, drei Orten und gespeicherten Vortag-Ständen für alle drei / When die Mail zugestellt wird / Then steht unter der Übersicht ein Block „Vergleich zum Vortag“ mit genau einer Zeile je Ort (Ortsname, Doppelpunkt, die Veränderungen wie „wärmer und windiger“ bzw. „ähnliches Wetter“), im HTML- und im Text-Teil gleich.
- [x] **AC-3:** Given dasselbe Abo, bei dem der Nutzer in der Tabelle nur Temperatur und Wind für die E-Mail gewählt hat und der Niederschlag sich stark ändert / When die Mail erzeugt wird / Then erwähnt die Zeile den Niederschlag nicht, und eine bewusst leere E-Mail-Auswahl erzeugt keinen Block.
- [x] **AC-4:** Given ein eingeschaltetes Abo, aber kein gespeicherter Vortag (erster Tag, Lücke von mindestens einem Tag oder Abo neu) / When die Mail zugestellt wird / Then kommt sie ohne Block, ohne Fehlerzeile und ohne Hinweistext an.
- [x] **AC-5:** Given drei Orte, von denen einer keinen Vortag-Stand hat (neu im Abo) / When die Mail erzeugt wird / Then stehen nur die zwei Orte mit Vortag im Block; hat kein Ort einen Vortag, entfällt der Block ganz.
- [x] **AC-6:** Given ein Abo mit genau einem Ort / When der Block erscheint / Then steht darin nur der Satz ohne Ortsnamen („wärmer und windiger“) und nirgends „Orte“ im Plural.
- [x] **AC-7:** Given ein planmäßiges Briefing eines Abos mit zwei Orten, bei dem der Schalter noch ausgeschaltet ist / When das Briefing zugestellt wird / Then liegt je Ort mit Wetterdaten eine Vortag-Datei für den Zieltag im Ordner des Nutzers (nur Tagesaggregate, keine Stundenwerte); der Nutzer schaltet danach ein, und beim nächsten Briefing erscheint der Block schon.
- [x] **AC-8:** Given Handversand, Testversand oder Vorschau eines Abos / When sie ausgelöst werden / Then entsteht keine Vortag-Datei, und der Block erscheint, wenn der Schalter an ist und ein Vortag-Stand vorliegt (Vorschau = planmäßige Mail).
- [x] **AC-9:** Given Vortag-Dateien eines Abos, die älter als sieben Tage sind, oder von Orten, die nicht mehr im Abo stehen / When das nächste planmäßige Briefing schreibt / Then sind diese Dateien gelöscht, die jüngsten bleiben; beim Löschen des Abos verschwinden alle Vortag-Dateien dieses Abos, die anderer Abos und Nutzer nicht.
- [x] **AC-10:** Given ein Abo mit eingeschaltetem Schalter und ausführlichem Telegram / When die Telegram-Nachricht erzeugt wird / Then steht in jedem Ortsblock mit Vortag und Abweichung eine Zeile „Ggü. Vortag: …“ mit bis zu drei Größen und Vorzeichen; ohne Schalter, ohne Vortag oder ohne Abweichung steht keine Zeile.
- [x] **AC-11:** Given dasselbe Abo mit SMS, Premium-SMS und Telegram-Kurzstil „kurzform“ / When Schalter an und aus / Then sind SMS, Premium-SMS und Telegram-Kurzform byte-gleich; kein Kanal wird als Ersatz für einen anderen benutzt (ADR-0095).
- [x] **AC-12:** Given ein Abo mit Kompakt und eingeschaltetem Schalter / When die Mail zugestellt wird / Then enthält sie den Block nicht, und im Editor ist der Schalter bei Kompakt gesperrt mit dem Grund „Wirkt nur in der ausführlichen E-Mail“, sein gespeicherter Wert bleibt erhalten und gilt wieder bei Ausführlich.
- [x] **AC-13:** Given die Karte „Was steht wo“ im Editor von Trips und Orten / When sie geöffnet wird / Then erscheint die Zeile „Vergleich mit gestern“ in beiden Kontexten aus demselben Baustein (Trip mit Vorgabe an, Orte mit Vorgabe aus), mit Hinweistexten ohne Trip-Wörter für Orte, auf Deutsch und Englisch.
- [x] **AC-14:** Given ein Orte-Abo mit gesetztem Telegram-Kurzstil und Kompakt-Format / When der Nutzer „Vergleich mit gestern“ umschaltet und speichert und das Abo neu lädt / Then steht der Schalter wie gesetzt, und Telegram-Kurzstil, E-Mail-Format und alle übrigen Felder sind unverändert.
- [x] **AC-15:** Given ein Nutzer mit Sprache Englisch / When Mail und Telegram erzeugt werden / Then sind Titel, Sätze und Telegram-Zeile Englisch (Katalog), Ortsnamen und Kürzel bleiben unübersetzt.
- [x] **AC-16:** Given zwei verschiedene Nutzer mit je einem Orte-Abo gleichen Ortes und Abo-Namens, der eine mit Schalter an, der andere aus / When beide planmäßig senden / Then liest und schreibt jeder nur Dateien unter seinem eigenen Ordner, und nur die Mail des ersten trägt den Block mit seinen Werten.
- [x] **AC-17:** Given ein beschädigter Vortag-Stand eines Ortes / When die Mail erzeugt wird / Then wird sie trotzdem zugestellt, ohne den Block für diesen Ort, und der Fehler steht als Warnung im Log; Δ-Anker und Alarme sind in jedem Fall unverändert.
- [x] **AC-18:** Given eine echt zugestellte Staging-Mail eines Orte-Abos / When `email_spec_validator.py` mit Soll „Vergleich mit gestern an“ bzw. „aus“ läuft / Then endet er mit Exit 0 bei passender Mail und schlägt bei abweichender (Block vorhanden trotz Soll aus und umgekehrt) fehl; die Fallliste „Einstellung gleich Mail“ für Orte enthält die Dimension.

## Dialog

### Runde 1
**Adversary:** Prüfung auf dem Merge-Stand (PR #3609 + origin/main, 181 Commits neuer). Tests `tests/tdd/test_orte_vortag_vergleich_3342.py`, `tests/tdd/test_orte_vortag_validator_3342.py`: 30 passed. Echte Kette `send_one_compare_preset` → `compare_wetter_laden` → `compare_email_rendern`/`compare_kanaltexte_rendern` → `_write_anchor_und_vortag`.

Confirmation:
  AC: AC-1, AC-4, AC-5, AC-6
  Code reference: src/services/compare_briefing_aufbau.py:152
  Evidence: `vortag_zeilen` liefert [] bei Schalter aus/ohne Vortag; `einzel` (Z. 161) lässt Ortsnamen weg; M01/M02/M08 gefangen.
  Status: CONFIRMED

Confirmation:
  AC: AC-2, AC-3
  Code reference: src/output/renderers/comparison.py:328
  Evidence: Text-Block; HTML-Block Code reference: src/output/renderers/email/compare_html.py:973 ; Satz Code reference: src/services/day_comparison.py:319 ; Metrikauswahl Code reference: src/services/report_config_resolver.py:311 ; M06/M07 gefangen.
  Status: CONFIRMED

Confirmation:
  AC: AC-7, AC-8, AC-9
  Code reference: src/services/scheduler_dispatch_service.py:1011
  Evidence: Speichern am selben `on_demand`-Guard wie Δ-Anker; Store Code reference: src/services/compare_weather_snapshot.py:108 ; Go-Aufräumer per Präfix `<id>__` (internal/store/compare_preset.go:343); M03/M04/M09/M10/M13b/M20 gefangen.
  Status: CONFIRMED

Confirmation:
  AC: AC-10, AC-11, AC-12, AC-15
  Code reference: src/output/renderers/comparison.py:931
  Evidence: Telegram-Zeile je Ort, Kurzform liefert `sms, sms`, SMS-Renderer kennt `vortag` nicht; Kompakt-Zweig ignoriert Block; M05/M17/M19/M26 gefangen.
  Status: CONFIRMED

Confirmation:
  AC: AC-13, AC-14
  Code reference: frontend/src/lib/components/shared/wetter-tab/wasStehtWoSpeicherung.ts:247
  Evidence: Teilfeld in `display_config`, übrige Felder unberührt; Adapter Code reference: src/services/placements_view_service.py:783 ; CI `frontend-test`/`svelte-check`.
  Status: CONFIRMED

Confirmation:
  AC: AC-16, AC-17
  Code reference: src/services/compare_briefing_aufbau.py:100
  Evidence: `user_id` je Aufruf (M12 gefangen), fail-soft je Ort (M11/M22/M24 gefangen).
  Status: CONFIRMED

Confirmation:
  AC: AC-18 (Validator-Teil)
  Code reference: .claude/hooks/email_spec_validator.py:1518
  Evidence: `_soll_vortag` prüft HTML und Klartext gegen `soll["vortag_an"]`; Soll Code reference: .claude/hooks/_soll_aus_konfiguration.py:1105 (nur ausdrückliches true); 4 Validator-Tests mit echtem Prozess `--eml`/`--konfig`.
  Status: CONFIRMED

Weitere geprüfte Stellen (Runde 1):
Code reference: src/output/renderers/email/compare_html.py:973
Code reference: src/services/day_comparison.py:319
Code reference: src/services/placements_view_service.py:783
Code reference: .claude/hooks/_soll_aus_konfiguration.py:1105
Code reference: src/services/report_config_resolver.py:311
Code reference: src/services/compare_weather_snapshot.py:108

Findings Runde 1:
- F001 MEDIUM spec_violation — Code reference: tests/fixtures/einstellung_gleich_mail/fallliste_orte.json:1 — Fallliste Orte ohne Vortag-Dimension (AC-18, 2. Halbsatz).
- F002 LOW edge_case — Code reference: src/services/compare_weather_snapshot.py:140 — Mutation `<`→`<=` ungefangen.
- F003 LOW edge_case — Code reference: src/output/renderers/comparison.py:934 — Telegram-Vortagzeile fest "evening", morgens Temp-min-Delta möglich (Trip unterdrückt es).
- F004 LOW anti_pattern — Code reference: src/services/placements_view_service.py:783 — `is True`→`bool` und `.enabled`-Filter ungefangen.

Mutationen Runde 1: 20 gefangen, 4 ungefangen (F002–F004), 2 äquivalent.

**Implementierer:** F001–F004 gebündelt behoben: Fallliste-Fälle `O-3342-VORTAG-{AUS,AN}-{H,K}` + Wächter `ZUSATZBLOCK_SOLL`/`pruefe_zusatzblock`; Test Aufräumgrenze 7/8 Tage; `report_type` bis `_tg_vortag_line` durchgereicht (Test morgens/abends über echte Versandkette); Adapter-Test True/"true"/1/None/fehlend/False; Test abgeschaltete Tabellenzeile. 417 Tests in 10 Dateien grün, 1336 Regressionstests in 37 Dateien grün.

### Runde 2
**Adversary:** Geprüft auf dem gestagten Fix-Stand; unstaged diff nach allen Rückkopien leer.

Confirmation:
  AC: AC-18 (F001)
  Code reference: tests/fixtures/einstellung_gleich_mail/fallliste_orte.json:5169
  Evidence: Wächter tests/tdd/test_einstellung_gleich_mail_fallliste.py:458; Mutationen F1–F6 (Fall entfernt, Status nicht grün, Format falsch, Testverweis falsch) alle rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-9 (F002)
  Code reference: src/services/compare_weather_snapshot.py:140
  Evidence: M1 `<`→`<=` rot in `test_ac9_aufraeumgrenze_sieben_tage_bleibt_acht_weg`.
  Status: CONFIRMED

Confirmation:
  AC: F003 Telegram-Slot
  Code reference: src/output/renderers/comparison.py:938
  Evidence: Code reference: src/services/compare_briefing_aufbau.py:269 ; M2/M3/M4/M8 rot in `test_f003_telegram_vortag_zeile_folgt_slot[morning-False]`; Trip `narrow.py` unverändert; Vorschau/Kurzform unverändert (Default evening).
  Status: CONFIRMED

Confirmation:
  AC: AC-13 / AC-3 (F004)
  Code reference: src/services/report_config_resolver.py:312
  Evidence: M5/M6 rot; M7 (`.enabled`-Filter weg) äquivalent, da `channel_list_resolver._area_from`/`_orte_zeilen` `enabled=True` fest setzen und `metrics_at` vorher filtert; Wirkung am Ende (Mail ohne „windiger“) per Test belegt.
  Status: CONFIRMED

Regressionen: 15 Dateien (Preview, Kurzform, Premium-Versandweg, Zweisprachigkeit u. a.) grün. Mutationen Runde 2: 14, davon 13 gefangen, 1 äquivalent. Keine offenen Findings.

**Implementierer:** keine weiteren Änderungen.

## Herkunft der Vorbedingungen

Vortag-Stand entsteht ausschließlich im planmäßigen Versand (`_write_anchor_und_vortag`, Code reference: src/services/scheduler_dispatch_service.py:1011); Tests erzeugen ihn über denselben Versandweg bzw. echte Dateien in tmp_path, nicht per Mock. Validator-Soll aus Abo-Konfiguration (Code reference: .claude/hooks/_soll_aus_konfiguration.py:1105).

## Verdict

VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:dcb548b9941728b8f733b10febed6dd47a7a41e0108b96fe676ad3d19964ac01  .claude/hooks/email_spec_validator.py
- sha256:df96bfc06106ad9fe0e0ad05a5fdfa58f6ed515a14b414e52741599630bf3111  frontend/src/lib/components/shared/wetter-tab/wasStehtWoSpeicherung.ts
- sha256:96b48261785b6ec5a206c8d3d097acc1cc3fcb7e2d36f0cbdc58895d0e263789  src/output/renderers/comparison.py
- sha256:eeb1d878769d176499d042e28d66741c0e506bb3ec88db8eb7fcb15f01f4fa46  src/services/compare_briefing_aufbau.py
- sha256:3d90b3868af5107a8c425d53b420f815e3c19834a749cf903ab3f3f8946f7ad4  src/services/compare_weather_snapshot.py
- sha256:33ec3319e0c09cf553b303595bb445a0c26cf4354a2aa53cb2eb73aa14beea31  src/services/report_config_resolver.py
- sha256:9be6675b29882dbcf0237d0fa7ea342befbefe53c20f2d090284485d8e11fe5c  src/services/scheduler_dispatch_service.py
- sha256:d3759e539c02abee0fc89bbae75ac590d5a6ad1959575b4c34203ef221b9a46e  tests/fixtures/einstellung_gleich_mail/fallliste_orte.json

## Prüfbasis

- base: 37d1e3251714987ba218ab1a38f5319de93d17c0
- blob:e9db067f7aff72c497de4b472b669c301527a38e  .claude/hooks/email_spec_validator.py
- blob:c1cdc620a12a55ad7f1c30d0e2c98e96c23ffa4e  frontend/src/lib/components/shared/wetter-tab/wasStehtWoSpeicherung.ts
- blob:463b7c3b87d9baa7bf57401c2a3814116c9b754d  src/output/renderers/comparison.py
- blob:c8c56da4b787b4e0549332c7fd1fe402cb130c83  src/services/compare_briefing_aufbau.py
- blob:645cde23c517b47076b60129cf8789935152dfe8  src/services/compare_weather_snapshot.py
- blob:3e8b05e82e76fae96282faef8d3074d7531d21f4  src/services/report_config_resolver.py
- blob:8bfe99e7d4a5d384825ca944bd64f198de0549c9  src/services/scheduler_dispatch_service.py
- blob:f1da8a8a7ee5d5f1976e92772e4f7428cddaf561  tests/fixtures/einstellung_gleich_mail/fallliste_orte.json
- fp:239397e7e3bc0e5e4bbda07ba0e260975fa539e3a6cb196e3d7278b41ac8e643  .claude/hooks/email_spec_validator.py
- fp:4d1dc9626ba583313b54e64bf32903433e1afb6382b3663e05eb0d8768c01504  frontend/src/lib/components/shared/wetter-tab/wasStehtWoSpeicherung.ts
- fp:5b2f52dc48c1cdd8e4693d4e5b37ae7c149ff136f90a1fc98d34990dfcb38424  src/output/renderers/comparison.py
- fp:ee8bac7814718333bbc964d29d8cecd3ff7aefdbae28ca869a7ad560cfbdd214  src/services/compare_briefing_aufbau.py
- fp:26afa0ab2bbe13c48b54a65931882b597519177b38a75dc7eed8a4a1893cb2f2  src/services/compare_weather_snapshot.py
- fp:1f9981ec789e72c63a57f60faefb64edf0976c09463f9e687c95aa62a37de03b  src/services/report_config_resolver.py
- fp:42f19ef21e3b4e670767089a34f96fc6d5c4d4611080c484f4f09f55de9c403a  src/services/scheduler_dispatch_service.py
- fp:78e5f25a6fecf0976b9b86942dc2a7e4c14fbb3598b98c7f03c3b896ce3b378c  tests/fixtures/einstellung_gleich_mail/fallliste_orte.json

## Geprüfte Dateien

- sha256:cd63997574d2848bc6c1fcd953a0c3af982f0f20b8c06b54a1ce227532aeea68  .claude/hooks/_soll_aus_konfiguration.py
- sha256:dcb548b9941728b8f733b10febed6dd47a7a41e0108b96fe676ad3d19964ac01  .claude/hooks/email_spec_validator.py
- sha256:df96bfc06106ad9fe0e0ad05a5fdfa58f6ed515a14b414e52741599630bf3111  frontend/src/lib/components/shared/wetter-tab/wasStehtWoSpeicherung.ts
- sha256:96b48261785b6ec5a206c8d3d097acc1cc3fcb7e2d36f0cbdc58895d0e263789  src/output/renderers/comparison.py
- sha256:47dadfbac7b74e4acac8d25c33b6ed97cbd97e80b2ca0e178e0a9d95bca7d269  src/output/renderers/email/compare_html.py
- sha256:eeb1d878769d176499d042e28d66741c0e506bb3ec88db8eb7fcb15f01f4fa46  src/services/compare_briefing_aufbau.py
- sha256:3d90b3868af5107a8c425d53b420f815e3c19834a749cf903ab3f3f8946f7ad4  src/services/compare_weather_snapshot.py
- sha256:9d725627b01b2b0f9520846050b38d38c6ff1f45d78332dfc296457b990c3997  src/services/day_comparison.py
- sha256:2bcb43167e3fc57da80a6b6f521b0487544758af49f42afee1cf6b9d1b405a46  src/services/placements_view_service.py
- sha256:33ec3319e0c09cf553b303595bb445a0c26cf4354a2aa53cb2eb73aa14beea31  src/services/report_config_resolver.py
- sha256:9be6675b29882dbcf0237d0fa7ea342befbefe53c20f2d090284485d8e11fe5c  src/services/scheduler_dispatch_service.py
- sha256:d3759e539c02abee0fc89bbae75ac590d5a6ad1959575b4c34203ef221b9a46e  tests/fixtures/einstellung_gleich_mail/fallliste_orte.json

## Prüfbasis

- base: 37d1e3251714987ba218ab1a38f5319de93d17c0
- blob:71697503702eeeb7bb68ffded875ad8c75d000c7  .claude/hooks/_soll_aus_konfiguration.py
- blob:e9db067f7aff72c497de4b472b669c301527a38e  .claude/hooks/email_spec_validator.py
- blob:c1cdc620a12a55ad7f1c30d0e2c98e96c23ffa4e  frontend/src/lib/components/shared/wetter-tab/wasStehtWoSpeicherung.ts
- blob:463b7c3b87d9baa7bf57401c2a3814116c9b754d  src/output/renderers/comparison.py
- blob:24b2bc30f4d75a63788651a3a2b73238b802d63f  src/output/renderers/email/compare_html.py
- blob:c8c56da4b787b4e0549332c7fd1fe402cb130c83  src/services/compare_briefing_aufbau.py
- blob:645cde23c517b47076b60129cf8789935152dfe8  src/services/compare_weather_snapshot.py
- blob:90fd1b21302a2034962075d4804a8ca96bc923f1  src/services/day_comparison.py
- blob:31545f5bd31d9119bb64a6b2c04c7408f51d57a3  src/services/placements_view_service.py
- blob:3e8b05e82e76fae96282faef8d3074d7531d21f4  src/services/report_config_resolver.py
- blob:8bfe99e7d4a5d384825ca944bd64f198de0549c9  src/services/scheduler_dispatch_service.py
- blob:f1da8a8a7ee5d5f1976e92772e4f7428cddaf561  tests/fixtures/einstellung_gleich_mail/fallliste_orte.json
- fp:52aaf2c28325aed5e988ae3b5c2cf97de8101aadac4869dba14f3c1438b41cdc  .claude/hooks/_soll_aus_konfiguration.py
- fp:239397e7e3bc0e5e4bbda07ba0e260975fa539e3a6cb196e3d7278b41ac8e643  .claude/hooks/email_spec_validator.py
- fp:4d1dc9626ba583313b54e64bf32903433e1afb6382b3663e05eb0d8768c01504  frontend/src/lib/components/shared/wetter-tab/wasStehtWoSpeicherung.ts
- fp:5b2f52dc48c1cdd8e4693d4e5b37ae7c149ff136f90a1fc98d34990dfcb38424  src/output/renderers/comparison.py
- fp:671614a184b556ee8fcb084e9731442e34793b401ed113cdb28a6d23fbd2a2d5  src/output/renderers/email/compare_html.py
- fp:ee8bac7814718333bbc964d29d8cecd3ff7aefdbae28ca869a7ad560cfbdd214  src/services/compare_briefing_aufbau.py
- fp:26afa0ab2bbe13c48b54a65931882b597519177b38a75dc7eed8a4a1893cb2f2  src/services/compare_weather_snapshot.py
- fp:ec30ff18ec0d5038852f2bc8792c5e3719081e37896c503b38ef455379a025f7  src/services/day_comparison.py
- fp:b5d213deb62ff550a0b9b40411d7432f9f027d0307e8f2bec7e5fcddfecff33e  src/services/placements_view_service.py
- fp:1f9981ec789e72c63a57f60faefb64edf0976c09463f9e687c95aa62a37de03b  src/services/report_config_resolver.py
- fp:42f19ef21e3b4e670767089a34f96fc6d5c4d4611080c484f4f09f55de9c403a  src/services/scheduler_dispatch_service.py
- fp:78e5f25a6fecf0976b9b86942dc2a7e4c14fbb3598b98c7f03c3b896ce3b378c  tests/fixtures/einstellung_gleich_mail/fallliste_orte.json
