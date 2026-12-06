# Adversary Dialog — fix-3816-wolken-als-zahl
Spec: docs/specs/modules/feat_3260_s5_wolken_als_zahl.md
Datum: 2026-12-05 14:36

## Checkliste
- [x] **Input:** Trip oder Orts-Vergleich mit 70 % Gesamtbewölkung um 13 Uhr, beliebiges gespeichertes SMS-Format („Einfach“, „symbol“, „simplified“ oder leer).
- [x] **Output:** SMS, Premium-SMS und Telegram-Kurzstil enthalten `CT70@13`; CL/CM/CH analog als Zahl; nirgends `CT:BKN` oder ein Emoji.
- [x] **Side effects:** Keine Änderung an gespeicherten Daten oder Schema; Stufen-Texte entfallen aus Kürzel-Hilfe und Dokus.
- [x] **AC-1:** Given ein Trip und ein Orts-Vergleich mit 70 % Bewölkung um 13 Uhr / When die SMS und die Premium-SMS erzeugt werden / Then steht dort `CT70@13` und nirgends `CT:BKN`.
- [x] **AC-2:** Given ein Abo mit gespeichertem SMS-Format „Einfach“ für Bewölkung / When die SMS erzeugt wird / Then steht die Zahl, und die gespeicherten Daten bleiben unverändert.
- [x] **AC-3:** Given eine SMS an der Längengrenze / When sie mit Bewölkung als Zahl erzeugt wird / Then bleibt sie höchstens 160 Zeichen lang bzw. im Premium-Budget.
- [x] **AC-4:** Given Werte für untere, mittlere und hohe Bewölkung (CL, CM, CH) und ein gespeichertes Format „symbol“ oder „simplified“ / When die SMS erzeugt wird / Then stehen CL, CM und CH ebenfalls als Zahl, nie als Stufe und nie als Emoji.
- [x] **AC-5:** Given ein Trip mit Telegram im Kurzstil / When die Telegram-Nachricht erzeugt wird / Then zeigt sie dieselbe Wolken-Zahl wie die SMS.
- [x] **AC-6:** Given der Kanal-Validator prüft eine zugestellte SMS / When in einer SMS (Trip oder Orte) eine Stufe CLR, FEW, SCT, BKN oder OVC als Wolken-Token steht / Then meldet er einen Verstoß, und eine SMS mit Zahl besteht.
- [x] **AC-7:** Given Bewölkung CT oder CL im Gelb-Bereich mit späterem Spitzenwert / When die SMS erzeugt wird / Then steht der Wert erst ab Gelb und der schlimmste Wert in Klammern, z. B. `CT70@13(95@16)`, und im Grünbereich erscheint kein Wolken-Token.
- [x] **AC-8:** Given der Code, die Kürzel-Hilfe und die Dokus / When die Änderung ausgeliefert ist / Then gibt es `SMS_FORMAT_MODE_METRIC_IDS`, `cloud_stufe`, `STUFEN_FN`, `sms_format_capable` und die Stufen CLR…OVC dort nicht mehr, und `sms_format.md`, `premium_sms_format.md` und `telegram_format.md` kommen ohne CLR…OVC aus.
- [x] **AC-9:** Given die Entscheidungsdokumente zu Wolken in der SMS / When die Änderung ausgeliefert ist / Then tragen ADR-0124 (Nr. 5 bzw. Nachtrag Nr. 7) und ADR-0125 (Nr. 6) einen Nachtrag vom 2026-12-05, und `feat_3172` AC-8 sowie die Wolken-Teile von `fix_2422_s6` und `fix_2422_s6b` sind als überholt markiert.

## Dialog

### Runde 1
**Adversary:** Beweis für AC-1 bis AC-9 gefordert: echte Renderer-/Builder-Tests, Code-Pfade, Grep auf entfernte Namen. Benannte Testdateien gelaufen (adv-run1.txt): test_3260_s5_wolken_als_zahl, test_kanal_parser_register_drift, test_sms_einfach_roh_je_metrik, test_3571/3572/3573, test_golden_freigabe, test_adr_index_drift, test_wirksame_bewoelkung_kanaele, test_trip_sms_gsm7_charset.
**Implementierer:** Alle Dateien ohne Fehlschlag; Code-Pfade siehe Confirmations unten.

### Runde 2
**Adversary:** Mutations-Gegenproben (String-Ersetzung, Original aus Scratchpad zurück, diff identisch): (a) Wolken-Guard im Builder entfernt -> 6 Tests rot; (b) CH aus _WOLKEN_KUERZEL gestrichen -> CH-Test rot; (c) Klammerform erzwungen in metrics.py -> 5 Tests rot (AC-3, AC-5, AC-7). Hook-Dateien: Mutation durch Edit-Gate verweigert, Zusicherung über test_ac6_* (Trip + Orte, je 5 Stufen).
**Implementierer:** Ergebnis adv-run2.txt/adv-run3.txt; alle Mutationen gefangen, Originale wiederhergestellt.

## Herkunft der Vorbedingungen

entfällt (default_lang in openspec.yaml nicht gesetzt)

## Verdict

VERDICT: VERIFIED

## Adversary-Runde 1+2 (2026-12-05)

Tests (benannte Dateien, Ausgabe: adv-run2.txt/adv-run3.txt): 10 Dateien, keine Fehlschlaege (nur Punkte, 100 %).

### Confirmations
- AC-1/AC-2/AC-4: Confirmation. Wolken-Kuerzel nie im friendly_label-Zweig; format wird nicht gelesen. Mutation Guard entfernt -> 6 Tests rot; CH aus Menge -> rot.
Code reference: src/output/tokens/builder.py:253
Code reference: src/output/renderers/sms_trip.py:101
- AC-3/AC-7: Mutation Klammer immer -> 5 Tests rot (AC-3, AC-5, AC-7).
Code reference: src/output/tokens/metrics.py:32
- AC-5: gleicher Builder fuer SMS/Premium/Telegram-Kurz.
Code reference: src/output/renderers/trip_report.py:397
- AC-6: Mutation nicht ausfuehrbar (Edit-Gate/Auto-Mode verweigert Hook-Mutation); Zusicherung ueber Tests AC-6 (Trip+Orte, 5 Stufen) belegt.
Code reference: .claude/hooks/kanal_validator.py:201
Code reference: .claude/hooks/_kanal_parser.py:79
Code reference: .claude/hooks/_soll_aus_konfiguration.py:1352
- AC-8: Grep: keine Reste von STUFEN_FN/cloud_stufe/SMS_FORMAT_MODE_METRIC_IDS/sms_format_capable im Produktivcode.
Code reference: src/app/metric_catalog.py:828
Code reference: api/routers/config.py:111
Code reference: frontend/src/lib/types.ts:210
Code reference: frontend/src/routes/_design-system/einstelltabelle/beispieldaten.ts:91
Code reference: src/output/renderers/orte_sms.py:86
Code reference: src/output/renderers/comparison.py:609
Code reference: src/services/validator_render_service.py:621
- AC-9: ADR-0124:121, ADR-0125:74 tragen Nachtrag; test_adr_index_drift gruen.

### Findings
- F001 (LOW, edge_case): Orte-Pfad mit gespeichertem metric_formats=Einfach hat keinen eigenen Test in test_3260_s5 (AC-2 nur Trip). Mutation dort waere durch Builder-Guard (builder.py:253) unbeobachtbar (aequivalent); kein Wirkungsverlust.
Code reference: src/output/renderers/orte_sms.py:86
- F002 (LOW, anti_pattern): Hook-Dateien liessen sich nicht mutieren (Gate). Nur Testnachweis.
Code reference: .claude/hooks/kanal_validator.py:201

## Geprüfte Dateien

- sha256:8e72b8592605b917592694a457e7f7575886206958f8eba37ed4f1a2b7ad1f84  .claude/hooks/_kanal_parser.py
- sha256:922a0b4726ac8efa2ec7a739ab4c64ae7586a45638cbf90176947dd6b31bd7f9  .claude/hooks/_soll_aus_konfiguration.py
- sha256:b399f10c2bc124ff5350d356062f15a005c10df327404fdc8029a1a95ec30f36  .claude/hooks/kanal_validator.py
- sha256:41df29ee5ca516ebb9913455b475e48394e9728639d6dd5783dda680363b7156  api/routers/config.py
- sha256:c6760c007d3c7f04a290633f820d84505fc5794c9075841dbe5156c26a573bae  frontend/src/lib/types.ts
- sha256:ac3bf9f8fc21b8a23fce39797e50ea65f0c6a4fdb99b28812212e11167fe018d  frontend/src/routes/_design-system/einstelltabelle/beispieldaten.ts
- sha256:7d762425989a3884cb7f7aae00ed939e389bfa89c53ca6879422b48e9a58c543  src/app/metric_catalog.py
- sha256:80c00e106243805741330cad722adffb7d674da2bbc016244536fe0991290310  src/output/renderers/comparison.py
- sha256:00ac172f19512c19a280c78ca9e5ea672e6432c668b959cbf2f0e23d76c29a30  src/output/renderers/orte_sms.py
- sha256:6b4117069b2207a59c1f45312b6617b44127cb81d07f214c5e6eb4af41f2e53f  src/output/renderers/sms_trip.py
- sha256:d727d3f0d79daaf82612134cb2cbf244fbf09eaf1129d71371af1e392928e32f  src/output/renderers/trip_report.py
- sha256:9326764e9c927776ba7f1d4f1165284fd0c18682d0485ef3f09290d553dbf606  src/output/tokens/builder.py
- sha256:f404a121905300acec5ada325faaf7dd181ac236c94e3a628500504c89ba1129  src/output/tokens/metrics.py
- sha256:4c711163721b34081be156747fc09bc431c7db53fdd46a7549ba11c9a8babf20  src/services/validator_render_service.py

## Prüfbasis

- base: 89decec98e189e52e5b15413884e5a27981e8574
- blob:f3bbdde4b5f3b23a862692aae27fdc45d175f849  .claude/hooks/_kanal_parser.py
- blob:614b8077b3a8a486420fca27815c7b829cccec12  .claude/hooks/_soll_aus_konfiguration.py
- blob:48de508b8807c46bf0477a0a0d6e35a09ff3610d  .claude/hooks/kanal_validator.py
- blob:2abd9082c829d6296667c79f583ecfd3a01b4f26  api/routers/config.py
- blob:e7fddfd2dd51cb4533c91193ae56d75e05914fed  frontend/src/lib/types.ts
- blob:9ee565aeb02249eb12a4ebc479691ec448339a5c  frontend/src/routes/_design-system/einstelltabelle/beispieldaten.ts
- blob:b38419c0938606b55c9e206f1f87dc9404cb7314  src/app/metric_catalog.py
- blob:9bcf433bc0174796a309c7993fb20da72cbbb6fb  src/output/renderers/comparison.py
- blob:31050b798180ac30d1fb1798c6f44856e3c48b25  src/output/renderers/orte_sms.py
- blob:a69e548b2e50ba83239427902b83ae0a3f228928  src/output/renderers/sms_trip.py
- blob:456f66b7be485f13c9abcfb291c8b76f92ee9a9c  src/output/renderers/trip_report.py
- blob:04724cd998269f78bb44c792c22b82a24fb3ae0b  src/output/tokens/builder.py
- blob:d510f569a99e4ca405d5f46fc019c8d9276c3d01  src/output/tokens/metrics.py
- blob:e9cbbdf60848a6e425967b674e36ed9edb581cdc  src/services/validator_render_service.py
- fp:86b16c6008459a8947f919361706fb84722bf8b1b204a33a0047983b5640d602  .claude/hooks/_kanal_parser.py
- fp:e8b9adfbe1e0ba9a38525839a7ba8c600af91212bb8a71d920a25ec1265333f6  .claude/hooks/_soll_aus_konfiguration.py
- fp:4b96ca9cc471e08fc90f851c3d9fc0e5caf08f08fb3812d0f023dc0728649066  .claude/hooks/kanal_validator.py
- fp:64254114de0a85f504f22b23930e80f26d91e95cf94314b9d4b8677b43368193  api/routers/config.py
- fp:538384965ca2f6fe721fa544dff976daffc286c71802fa94db2da383ad33d92b  frontend/src/lib/types.ts
- fp:2519b4a8569371024ce144e98646639181bd8755989a1956259bedd8b36c23f9  frontend/src/routes/_design-system/einstelltabelle/beispieldaten.ts
- fp:f7f8534dfa1f4cdb21c86d3f1879bbc001ee94f38ce36f32769a7947565d2d1e  src/app/metric_catalog.py
- fp:669a893f91c96555bbc5dbcd1425a3491cbc2a9eca51c2e184defca887504f8d  src/output/renderers/comparison.py
- fp:b8d492cae1efeb72ca9a0d5f77af5cc556c29c727bb557bf868ce7156b78a3e1  src/output/renderers/orte_sms.py
- fp:d44e0f23043c88fdae3f4d1b1d991d8a73accba7f22e5c345a78321282d37612  src/output/renderers/sms_trip.py
- fp:d031236f45e3c4a639004d4fc27ca0e19a57528d883664ea4bffbee21556e408  src/output/renderers/trip_report.py
- fp:0e3293c7e5636a23a552c62a2a372264672d75839dbff2d6e009f232bd09b3f7  src/output/tokens/builder.py
- fp:62e96dfc567bbf60b87ed6c8e4efd585861c435dc1b69b32031fa83a3cfd45d9  src/output/tokens/metrics.py
- fp:66f611d9ad701b860257230539e25f11479690fe54abcc53d6af3e2d0453a753  src/services/validator_render_service.py
