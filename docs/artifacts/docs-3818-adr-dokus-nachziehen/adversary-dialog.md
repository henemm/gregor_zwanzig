# Adversary Dialog — docs-3818-adr-dokus-nachziehen
Spec: docs/specs/modules/feat_3260_s6b_adr_dokus_nachziehen.md
Datum: 2026-12-05 19:07

## Checkliste
- [x] **Input:** die genannten ADRs, Dokus und der ADR-Index.
- [x] **Output:** Wächter grün; keine Doku beschreibt eine abgelöste Regel als gültig.
- [x] **Side effects:** keine Produktänderung; nur Text und ein Test.
- [x] **AC-1:** Given ADR-0051 "Drei Zeitbegriffe" steht auf "Vorgeschlagen" / When jemand die Statuszeile und den Umsetzungsvermerk liest / Then steht dort "Akzeptiert", und der Vermerk nennt Trip (#1724/#1725), die eigene Ortszone der Orte (#1726), Fenster und Idempotenz (#1777) und die Bewachung von Regel 3 durch `test_output_timezone_guard.py`.
- [x] **AC-2:** Given ADR-0107 "Orte 1..n" steht auf "Vorgeschlagen" / When jemand die Statuszeile liest / Then steht dort "Akzeptiert — Nr. 2 (Name) abgelöst durch 0124 Nr. 10", und die Index-Zeile ist gleich.
- [x] **AC-3:** Given ADR-0056 begründet Amendment #1987 S1 mit "auf der Hütte kommt nur Premium-SMS an" / When jemand das Amendment liest / Then steht an dieser Stelle ein Nachtrag, dass die Prämisse durch ADR-0095 (Empfangslage unvorhersehbar) korrigiert ist und die Entscheidung "Anker je Kanal" unverändert gilt.
- [x] **AC-4:** Given ADR-0014 Nr. 4 sagt "Kurzübersicht immer aktiv, `telegram_kurzform`-Schalter entfällt" / When jemand Nr. 4 liest / Then trennt ein Nachtrag die immer aktive Kurzübersicht (Stil `rich`, ADR-0136) vom Kurzstil, der als Einstellung `telegram_style` wieder existiert (ADR-0124 Nr. 7), und der Index-Status folgt.
- [x] **AC-5:** Given ADR-0125 Nr. 6 sagt "Roh/Einfach wirkt wie im Trip (`CT:SCT@13`)" / When jemand Nr. 6 liest / Then steht ein Nachtrag, dass Wolken in jeder SMS als Zahl erscheinen (E2, #3816), wie er schon in ADR-0124 steht.
- [x] **AC-6:** Given der ADR-Index `docs/adr/README.md` / When die Zeilen 0014, 0051, 0056, 0107 und 0125 mit den Statuszeilen der Dateien verglichen werden / Then stimmen alle überein.
- [x] **AC-7:** Given `CLAUDE.md` und `docs/reference/gates_und_ratschen.md` nennen "Tabs Wertebereiche/Layout/Versand" und "Orts-Vergleich (Vergleichstabelle)" / When jemand die Stellen liest / Then stehen dort die Reiter Wetter und Zustellung und "Orte-Mail (Übersicht)", und `CLAUDE.md` bleibt innerhalb von 120 Zeilen und 12 KB.
- [x] **AC-8:** Given `api_contract.md` beschreibt `show_outlook`, Orte-`display_config`-Kaskade, ComparePreset-Altfelder, `winner`, `empfaenger_count` und `top_ort_letzter_versand` als Score / When jemand den Vertrag liest / Then beschreibt er nur `display_config.placements`, die Antwort aus `briefings_send` und den ersten Ort als `top_ort_letzter_versand`, ohne Ranking, und der Alt-Abschnitt 18 verweist auf Section 10.1.
- [x] **AC-9:** Given `metric_output_matrix.md`, `renderer_email_spec.md` und `navigation.md` beschreiben Premium-SMS "vorerst", Kanal-Kaskade, "Soll, noch nicht gebaut", Winner/Vergleichstabelle und "Listen je Kanal" / When jemand sie liest / Then gilt Premium-SMS endgültig als SMS (ADR-0131), Orte-SMS als Token-Zeile (ADR-0125), Orte-Telegram als Kopf plus je Ort (ADR-0134), die Konfiguration als Tabelle in `placements`, und Gebautes ist als "Gebaut" geführt.
- [x] **AC-10:** Given `mail_validators.md` nennt "nur aus Datei und statischem Register" und Produkt-Funktionen als "bewusste Ausnahme" / When jemand die Soll-Herkunft liest / Then steht die Regel (ADR-0127 Nr. 5, kein Soll aus Produktcode) und ehrlich der Altbestand der Validator-Produktimporte mit Verweis auf #3825, und `channel_layouts.email` ist durch `placements.rows[].formats.email` ersetzt.
- [x] **AC-11:** Given `scope.md`, `gewitter-gesamtkonzept.md`, `i18n_glossar.md`, `telegram_format.md` und `.claude/agents/external-validator.md` beschreiben "besten Ort wählen", "Winner-Logik", Empfindlichkeitsstufen (ADR-0043), "Orts-Briefing … bis zum Bau", SMS-Kopf "Orte TT.MM.:", den "Soll ab #3122"-Block und `detector-thresholds` als Alarm-Pfad / When jemand sie liest / Then gelten Orte 1..n ohne Ranking, die Ampel "Alarm ab" (ADR-0106) mit nur vier Δ-Metriken, SMS ohne Kopf (O1/O2, ADR-0125), der gebaute Stand statt "bis zum Bau" und das Stil-Feld je Trip und Orte; damit beschreibt keine Doku eine abgelöste Regel als gültig.
- [x] **AC-12:** Given die Nebenbefunde `funktionen.json` (#3826) und die Validator-Produktimporte (#3825) / When diese Scheibe ausgeliefert ist / Then bleiben beide unangetastet, `decision_matrix.md` und `architecture.md` sind unverändert, und die Doku verweist auf die Issues statt auf stillschweigende Ausnahmen.
- [x] **AC-13:** Given alle betroffenen Doku-Wächter / When sie mit benannten Dateien laufen / Then sind `test_adr_index_drift`, `test_claude_md_budget`, `test_api_contract_drift`, `test_i18n_doku_vollstaendig`, `test_i18n_glossar_und_vertrag`, `test_spec_supersedes*` und der neue `test_3818_doku_abgeloeste_regeln` grün.

## Dialog

### Runde 1
**Adversary:** BROKEN. Inhalt gegen Code geprüft: keine falsche neue Aussage. Findings:
- F001 (MEDIUM, spec_violation) Code reference: docs/reference/telegram_format.md:74 — `channel_layouts.telegram/.email` als gültig.
- F002 (LOW, spec_violation) Code reference: docs/features/gewitter-gesamtkonzept.md:870 — §7.1/§7.3 widersprüchlich (Empfindlichkeit).
- F003 (MEDIUM, anti_pattern) Code reference: tests/tdd/test_3818_doku_abgeloeste_regeln.py:205 — AC-5-Test dateiweit; Mutation „Nachtrag Nr. 6 entfernt“ blieb grün.
- F004 (LOW, anti_pattern) Code reference: docs/reference/navigation.md:33 — navigation-Wächter zu schwach.
- F005 (LOW, anti_pattern) Code reference: docs/reference/metric_output_matrix.md:330 — Altfelder nur in 2 Dokus bewacht, „Legacy-Zweig bleibt bestehen“.
- F006 (LOW) Code reference: docs/adr/0107-orte-ein-bis-n-orte.md:15 — Nr. 2 „Vergleichstabelle ab zwei Orten“ unklar.
- F007 (LOW) Code reference: CLAUDE.md:71 — Byte-Budget ausgereizt.
- F008 (LOW) Code reference: docs/reference/gates_und_ratschen.md:191 — Pfadangabe.
Ohne Befund bestätigt: Code reference: docs/adr/0051-drei-zeitbegriffe-zone-an-den-daten.md:3 · Code reference: docs/adr/0056-rollierender-alarm-anker-statt-briefing-only-snapshot.md:89 · Code reference: docs/adr/0014-telegram-multi-bubble-format.md:42 · Code reference: docs/adr/0125-orte-sms-token-zeile-der-trip-sms.md:49 · Code reference: docs/adr/README.md:180 · Code reference: docs/reference/api_contract.md:2881 · Code reference: docs/reference/renderer_email_spec.md:99 · Code reference: docs/features/scope.md:22 · Code reference: docs/reference/mail_validators.md:164 · Code reference: docs/reference/i18n_glossar.md:15 · Code reference: .claude/agents/external-validator.md:76
**Implementierer:** F001–F008 behoben (placements-Formulierung, §7.1/§7.3 code-wahr nach `alert_preset.py` ORDINAL_LEVEL_BOUNDS, Wächter AC-5/navigation geschärft, Sammelwächter Altfelder, Nachtrag 0107 Nr. 2, CLAUDE.md −60 Byte, Pfad korrigiert).

### Runde 2
**Adversary:** BROKEN. F001–F008 bewiesen behoben, neue Aussagen gegen Code wahr. Findings:
- F009 (MEDIUM, edge_case) Code reference: docs/features/gewitter-gesamtkonzept.md:840 — §7.1/§7.3 mutationsungeschützt.
- F010 (MEDIUM, spec_violation) Code reference: docs/reference/api_contract.md:5184 — Gewitter-Empfindlichkeit als gültiger Alarm-Regler; „Vergleichstabelle“ als aktueller Name in mail_validators.md/renderer_email_spec.md.
- F011 (LOW, edge_case) Code reference: tests/tdd/test_3818_doku_abgeloeste_regeln.py:133 — Altfeld-Wächter blockweise.
- F012 (LOW, edge_case) Code reference: docs/adr/0107-orte-ein-bis-n-orte.md:19 — Regexe zu tolerant, 0107-Nachtrag unbewacht.
**Implementierer:** F009–F012 behoben (api_contract-Absatz abgelöst durch ADR-0106 mit Rest-Lesestellen, Umbenennung „Übersicht“, satzweiser Altfeld-Wächter, neue Wächter §7.1/§7.3/0107).

### Runde 3
**Adversary:** BROKEN (PO-Override). Inhalt wahr, 140 Tests grün. Findings:
- F013 (MEDIUM, edge_case) Code reference: docs/reference/api_contract.md:5183 — F010-Fix und Umbenennungen (docs/reference/mail_validators.md:170, docs/reference/renderer_email_spec.md:134) unbewacht.
- F014 (LOW, edge_case) Code reference: docs/features/gewitter-gesamtkonzept.md:840 — „entfallen“/„drei Stellen“ unbewacht.
**Implementierer:** Drei Wächter ergänzt (test_f013_api_contract_gewitter_empfindlichkeit_abgeloest_durch_ampel, test_f013_vergleichstabelle_nur_als_frueherer_name, test_f014_gewitter_7_1_empfindlichkeit_entfallen_drei_lesestellen); nur Testdatei geändert.

### Runde 4
**Adversary:** Abschlussrunde (PO-Override). 143 passed, rc=0 (docs/artifacts/docs-3818-adr-dokus-nachziehen/adversary-r4-test-output.txt). Mutationen per String-Ersetzung mit Sicherung, danach cmp identisch: M15, M8, M5 (api_contract) ROT; M16 (mail_validators), M17 (renderer_email_spec) ROT; M7, M2 (gewitter §7.1) ROT; Stichproben S2 (#3825 entfernt) und S3 (ADR-0051 Status zurück) ROT. Kein Diff unter src/, api/, internal/, frontend/, tests/unit/, data/.
Code reference: tests/tdd/test_3818_doku_abgeloeste_regeln.py:709
Code reference: docs/reference/api_contract.md:5183
Code reference: docs/reference/mail_validators.md:379
Code reference: docs/reference/renderer_email_spec.md:134
Code reference: docs/features/gewitter-gesamtkonzept.md:837
Code reference: docs/adr/0051-drei-zeitbegriffe-zone-an-den-daten.md:3
Code reference: docs/adr/0014-telegram-multi-bubble-format.md:1
Code reference: docs/adr/0056-rollierender-alarm-anker-statt-briefing-only-snapshot.md:1
Code reference: docs/adr/0107-orte-ein-bis-n-orte.md:1
Code reference: docs/adr/0125-orte-sms-token-zeile-der-trip-sms.md:1
Code reference: docs/adr/README.md:1
Code reference: CLAUDE.md:1
Code reference: .claude/agents/external-validator.md:1
Code reference: docs/features/scope.md:1
Code reference: docs/reference/gates_und_ratschen.md:1
Code reference: docs/reference/i18n_glossar.md:1
Code reference: docs/reference/metric_output_matrix.md:1
Code reference: docs/reference/navigation.md:1
Code reference: docs/reference/telegram_format.md:1
**Implementierer:** keine Änderung nötig.

## Herkunft der Vorbedingungen

Alle Vorbedingungen aus erster Hand geprüft: Testläufe selbst ausgeführt, Mutationen selbst eingebaut und zurückgenommen (cmp identisch), Diff-Umfang selbst per `git diff HEAD --name-only` geprüft. Keine externen Vorbedingungen.

## Verdict
VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:d6739096b8ee053ea7e01d437d10071859896cceb51bf29cfe7dc6471d3d2107  .claude/agents/external-validator.md
- sha256:05fab46904d531575bc47226b515d3da1f265cc8a70caf0873d78a3655210e12  CLAUDE.md
- sha256:79814c29abe12c10308091bf6ed7da78968b1942e955c36bb978afd0c2af8997  docs/adr/0014-telegram-multi-bubble-format.md
- sha256:0d0cb03052e749403d336b602ae6fc5f425b1a2844f3ce45a6592e57d3e3c8cf  docs/adr/0051-drei-zeitbegriffe-zone-an-den-daten.md
- sha256:8c1e726d0ef37daa57adb922ad6181988b680278cf739cd1b6c366858fceeca5  docs/adr/0056-rollierender-alarm-anker-statt-briefing-only-snapshot.md
- sha256:b244e93f6204fa6a5f1d0d1082b233c48b83f920d533f7783e1858fe619bb95e  docs/adr/0107-orte-ein-bis-n-orte.md
- sha256:9d9c484d719448bd840464abcb41c0a1df090e48be1d47d7e80da4d37fee5b42  docs/adr/0125-orte-sms-token-zeile-der-trip-sms.md
- sha256:ee56f5344147a2da3eead51b555aa665505ac6536bcd56067d557741cefff151  docs/adr/README.md
- sha256:76a015db9d93b3f4ca34a4f40f7d6f18ea6660c24ca0e867cd74eabe5a09969e  docs/features/gewitter-gesamtkonzept.md
- sha256:6b3ecb8545da6628f8c0a7b0e5282a937d1a5d12b50d870d69d70dc3a1905956  docs/features/scope.md
- sha256:266b7c14887a92c5a8d681b098e35976e7446f316bd0b270a101de2bdb6c4343  docs/reference/api_contract.md
- sha256:bafa988fb53d6e9c5928203f22b05e71454b832af50ea82e8451e65c07e0685f  docs/reference/gates_und_ratschen.md
- sha256:866d032385fc31595459f2728e400b71ffb0d83c2f059db27c963593aaccd1c9  docs/reference/i18n_glossar.md
- sha256:a02c2cc9443a2e81e82e686f392e3b0792b2e7a6d54020c3e59e758c223644d6  docs/reference/mail_validators.md
- sha256:4d79bb8110b4288e96743c782f70209138e3206dd340286778f93e1e2495719a  docs/reference/metric_output_matrix.md
- sha256:56a52f1517ae38a179dfaf2bd8edd0de262b741542280cdc42bedbe66d939022  docs/reference/navigation.md
- sha256:32403246061264286c249f579cb8e456be1be517e1b7c4d655d24c59f40c2062  docs/reference/renderer_email_spec.md
- sha256:c722df2201f8a4109014c4a6101c6e62762d9a2107fef1ca53aafbf6357ab451  docs/reference/telegram_format.md
- sha256:4de87271f1dda00d628a27826113dbf08d06507fc0eeafe8c54eb4b83c53046b  tests/tdd/test_3818_doku_abgeloeste_regeln.py

## Prüfbasis

- base: dc74b7ca9b61f827ff86f7ee6a053ace4b9f6eed
- blob:db57ebf486b15086564dad3f71785a19712495cf  .claude/agents/external-validator.md
- blob:543a8677b324b210b14dc760ce1d23a80479f2a7  CLAUDE.md
- blob:cbc7c7fffd1ca3d61b339857ecb9304cc3829df0  docs/adr/0014-telegram-multi-bubble-format.md
- blob:b71373403cae2ffbb79c0c6608b2b4cb64493f9c  docs/adr/0051-drei-zeitbegriffe-zone-an-den-daten.md
- blob:9eddf4d6e21846cdb736926be457ac6e02e7a52c  docs/adr/0056-rollierender-alarm-anker-statt-briefing-only-snapshot.md
- blob:c59ab34fba4b87c30c76ec0270bf19017902a219  docs/adr/0107-orte-ein-bis-n-orte.md
- blob:21a3af4f1e5be36f04b3a1a283c699979200ad8a  docs/adr/0125-orte-sms-token-zeile-der-trip-sms.md
- blob:4e1feef64fcf8456600f4307d5ff6afea78a89a8  docs/adr/README.md
- blob:a28418108a38223a42b233a6adf1ecd5c71f17ee  docs/features/gewitter-gesamtkonzept.md
- blob:80bddc41508bd155c8a06563a13fa42e6b1af57f  docs/features/scope.md
- blob:ace362e18c9bc1b0132d491562f519fa4c98847a  docs/reference/api_contract.md
- blob:8cb8113cdf149cd0b0435eb160bd3464d901fa51  docs/reference/gates_und_ratschen.md
- blob:b46e1a8a841e1747290fd20201825b5fb7e8864d  docs/reference/i18n_glossar.md
- blob:17544eea9310f8953feecb86de7d2bfd39a31ff9  docs/reference/mail_validators.md
- blob:d48d7e86c4ee4888b6fb2d0a4a6cef80d7e3f82a  docs/reference/metric_output_matrix.md
- blob:b58db680ded9c1554c598774cb5f660310d92f55  docs/reference/navigation.md
- blob:24e57eaf3721b42bbb1643dcc0b91a85f3957774  docs/reference/renderer_email_spec.md
- blob:36cd8f0252bb360dba27a3528d58b677f2538648  docs/reference/telegram_format.md
- blob:73ff8c6974bc489016e82c5584cd4fd926f24e3f  tests/tdd/test_3818_doku_abgeloeste_regeln.py
- fp:ff0ba402b9fdc4d643d90805bd901cbfb846da3bd269b8fd563e2a890e651469  .claude/agents/external-validator.md
- fp:822aed1bd0f0039e4a0c7c2456179fa7d8d3025916e77c19193856630ca27c38  CLAUDE.md
- fp:bd3ec18e15c7680e8781f1a4615f3c3c6f161c77875604abfca92e3b59a86cb5  docs/adr/0014-telegram-multi-bubble-format.md
- fp:3224d8c027ba66b2db39fede425b0bb7bc1cb0e0c0afae5ced2b212dab16306a  docs/adr/0051-drei-zeitbegriffe-zone-an-den-daten.md
- fp:b817e74aaf4318dbd254b3243036b34fe9d34834834a38625a0c1c767515b6ce  docs/adr/0056-rollierender-alarm-anker-statt-briefing-only-snapshot.md
- fp:a006a87f20bc0ef518fb59c63ee1308d59085fef3319dd57f4a57f7e98a4fa57  docs/adr/0107-orte-ein-bis-n-orte.md
- fp:caa711264f97614dbe7e23661877e0cb3003920c9bb478642924f7f34fbe3f6f  docs/adr/0125-orte-sms-token-zeile-der-trip-sms.md
- fp:0b99ef8dac23308e4fe9df121cb5a35127b8288e508e4f73df2f85f312d89ac2  docs/adr/README.md
- fp:322fb1e314963792bb556a763b015e22f6fb1f04eb74d4ad461b51ee9bab5c26  docs/features/gewitter-gesamtkonzept.md
- fp:b4fbddc62403eb1767b5ef8603514a66307c358744dcccb0a09d1571c2b01d37  docs/features/scope.md
- fp:e9db809b1e80c8fa6b5fcc799f6ed9457ecc6a5fcde9253a5429758986fde485  docs/reference/api_contract.md
- fp:3aa59cff0229758a9b6f1a96ea55da0236c066bf3f8f505c69e4bf497c8d1eec  docs/reference/gates_und_ratschen.md
- fp:e2a1d6bd7848c5181bb1fde27045b8f92af90344941c395057cfcb03d85c52c6  docs/reference/i18n_glossar.md
- fp:d213f2973f53721b98dfb7468cb5432192ea174cd688dd010a1d5bf18db4e77d  docs/reference/mail_validators.md
- fp:b2786db3ca2d21027d2d07f78ea0144a092749361981f9413fe877c28f439b2c  docs/reference/metric_output_matrix.md
- fp:77c403f6e908d21d499a239e8392bb5d0a38cd6c482b37b56d0ff91b17186eef  docs/reference/navigation.md
- fp:f477d0ee8db7fc20c094331e045c4cf9839ef450dc7c7d744b66522eca88ae1f  docs/reference/renderer_email_spec.md
- fp:51718876d11471ad5e0e44d983f5284c3e77640aea0e4794d675b8b1e9853ea4  docs/reference/telegram_format.md
- fp:003f3c3caedba744f33e6e5f867ebae8541d04b08a5f8a145022d3ee57b63306  tests/tdd/test_3818_doku_abgeloeste_regeln.py
