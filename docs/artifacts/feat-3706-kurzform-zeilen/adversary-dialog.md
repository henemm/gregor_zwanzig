# Adversary Dialog — feat-3706-kurzform-zeilen
Spec: docs/specs/modules/feat_3706_telegram_kurzform_zeilen.md
Datum: 2026-12-03 21:25

## Checkliste
- [x] **Input:** Telegram-Kurzform-Versand eines Trip-Briefings an einen Nutzer mit `telegram_style == "kurzform"` (Orte-Briefing, Alarme, amtliche Warnung und Entwarnung: siehe Folge-Scheiben).
- [x] **Output:** derselbe Inhalt wie die SMS, mit Zeilenumbrüchen nach den Zeilenregeln oben.
- [x] **Side effects:** keine; SMS, Premium-SMS und E-Mail unverändert; keine neuen Settings-Schlüssel.
- [x] **AC-1:** Given ein Trip-Briefing im Kurzstil mit Etappe und mehreren Werten / When der Telegram-Kurzform-Text erzeugt wird / Then ergibt der Text mit je Umbruch-Folge zu einem Leerzeichen normalisiert (`re.sub(r"\s*\n+\s*", " ", tg)`) exakt den SMS-Text Zeichen für Zeichen.
- [x] **AC-6:** Given die bestehenden SMS-Goldens und SMS-Tests / When die SMS aller Textarten gerendert wird / Then ist jede SMS byte-gleich zum Stand vor der Änderung, ohne dass ein SMS-Golden neu freigegeben wird.
- [x] **AC-7:** Given ein Trip-Briefing mit mehreren Werten / When die Telegram-Kurzform erzeugt wird / Then steht jedes Wertepaar (Token) in einer eigenen Zeile.
- [x] **AC-8:** Given der Etappenkopf eines Trip-Briefings mit Etappenname inklusive Leerzeichen und `km0-11` / When die Telegram-Kurzform erzeugt wird / Then bleibt der Etappenkopf samt Etappenname eine einzige Zeile.
- [x] **AC-9 (nach Nachpruefung PROVEN):** Given ein Trip-Briefing mit Token mit innerem Leerzeichen (z. B. `G45->72@Do15 13-18`) / When die Telegram-Kurzform erzeugt wird / Then bleibt jedes dieser Token genau eine Zeile.
- [x] **AC-12:** Given ein Nutzer mit Sprache Deutsch und einer mit Englisch, beide im Kurzstil / When dasselbe Trip-Briefing gerendert wird / Then sind Token und Zeilenstruktur identisch (Kurzform bleibt sprachunabhängig, ADR-0104), nur Etappennamen können abweichen.
- [x] **AC-13:** Given ein Trip-Briefing, das die 160-Zeichen-Grenze überschreitet / When SMS und Telegram-Kurzform erzeugt werden / Then entfallen in beiden dieselben Token (identische Kürzungsentscheidung).
- [x] **AC-14:** Given Nutzer mit Telegram-Langform (`rich`), E-Mail und Premium-SMS / When Briefing und Alarm versendet werden / Then bleiben deren Texte unverändert zum Stand vor der Änderung.
- [x] **AC-15:** Given die SMS-Vorschau und Ad-hoc-Befehlsantworten im Kurzstil / When sie aufgerufen werden / Then zeigen sie weiterhin den SMS-Text einzeilig wie bisher.
- [x] **AC-16:** Given ein mehrzeiliger Telegram-Kurzform-Text in der Staging-Mitschrift / When `staging_kanal_pruefen.py` die Telegram-Prüfung für Trip und Orte aufruft / Then liegt dem Validator ein normalisierter einzeiliger Text vor und die Prüfung besteht, ohne Änderung an `kanal_validator.py` und den Hook-Dateien. normalisierten Text; Exit 0; Hook-Dateien unverändert (git diff leer).

## Dialog

### Runde 1
**Adversary:** Tests (benannte Dateien, Worktree): test_3706_a0/a1/a2/b/c, test_telegram_kurzstil_trip_briefing, test_trip_briefing_aufbau, tests/golden/test_sms_golden, test_telegram_briefing_golden, test_versand_texte_golden, test_alarm_golden, test_amtliche_warnungen_golden = 86 passed, 11 xfailed (Artefakt docs/artifacts/feat-3706-kurzform-zeilen/adversary-test-run2.txt). Zusaetzlich test_3573/test_3571 staging_kanal_pruefen = 46 passed. Die 11 xfail sind genau die Tests der Folge-Scheiben A2 (3), B (5), C (3), je `xfail(strict=True)` mit Verweis #3758/#3759/#3760; die Spec (Lieferschnitt 2026-12-03, Changelog: ACs eingeengt auf AC-1, 6, 7, 8, 9, 12-16) deckt das: spec-konform. strict=True erzwingt das Entfernen des Marks, sobald A2/B/C geliefert sind.
- Code reference: src/output/tokens/render.py:42-47 (`_draw` mit `trenner`), render.py:98-110 (`render_line`: gekuerzt wird immer an der SMS-Form, `_truncate` ruft `_draw` ohne Trenner; Trenner-Laenge 1 = Leerzeichen-Laenge, daher identische Kuerzungsentscheidung, AC-13).
- Code reference: src/output/renderers/sms_trip.py:607 (Default `trenner=" "`, SMS byte-gleich, AC-6) und :759 (`render_line(token_line, max_length, trenner)` ersetzt `render_sms`, das nur an render_line delegierte; app/cli.py nutzt weiter `render_sms`).
- Code reference: src/output/renderers/trip_report.py:503-507 (`telegram_kurzform_text` = derselbe Formatter, gleiche `_sms_kwargs`, max_length=160, trenner Newline) und :526 (Feld im TripReport); `sms_text` und `premium_sms_text` unveraendert.
- Code reference: src/app/models.py:970-972 (neues optionales Feld am TripReport; kein Settings-Schluessel, kein loader-/Persistenz-Eintrag; ohne Feld Rueckfall auf `sms_text`).
- Code reference: src/services/notification_service.py:958-959 (nur der Trip-Briefing-Telegram-Kurzform-Zweig liest das neue Feld; SMS-Zweig :910 und Premium :934 lesen unveraendert `sms_text`/`premium_sms_text`; preview_service.py:283 und placements_view_service.py:493-495 lesen `sms_text`, AC-15). Grep: kein Schreiber von `report.sms_text` nach dem Rendern, kein Auseinanderlaufen moeglich.
- Code reference: .claude/tools/staging_kanal_pruefen.py:250-252 (Normalisierung nur bei stil == "kurzform", AC-16); keine Aenderung unter .claude/hooks.
- Direkte Probe (render_line, Token `G45->72@Do15 13-18`, Kopf `Col de Lar km0-11`, 0/3/30 Debug-Token): Kopf eine Zeile, `!G45->72@Do15 13-18` eine Zeile, normalisiert == SMS in allen Faellen, auch bei Kuerzung. Implementierung erfuellt AC-8/AC-9.
- Edge-Faelle: Etappenname mit Leerzeichen und km-Bereich (test_ac8); DE/EN identisch (test_ac12); Kuerzung >160 mit 11 amtlichen Warn-Token (test_ac13: SU2 entfaellt in beiden, `!TS:H@11` bleibt); rich, E-Mail, Premium, SMS: Goldens gruen; einzige geaenderte Goldens sind die zwei `versand_*_kurzform.telegram.txt` mit FREIGABE art=fachlich, Beleg #3706.
**Implementierer:** nicht beteiligt (Kontextisolation).

### Runde 2 (Mutations-Gegenprobe per String-Ersetzung, Sicherung im Scratchpad, nach jeder Mutation identisch zurueckgesetzt; am Ende `git diff -- src .claude/tools` byte-gleich zu vorher)
Zielsuite: a0, a1, test_telegram_kurzstil_trip_briefing, test_trip_briefing_aufbau, Goldens sms/telegram_briefing/versand_texte, test_sms_einfach_roh_je_metrik, test_telegram_kurzform_ignoriert_telegram_auswahl.
**Adversary:** Gefangen (rot): M1 render.py nicht-gekuerzter Zweig ignoriert Trenner; M2 gekuerzter Zweig ignoriert Trenner (a1 AC-13); M3 Default-Trenner Newline (SMS mehrzeilig); M4 trenner in sms_trip.py nicht durchgereicht; M5 notification_service liest sms_text statt Kurzform; M6 trip_report ohne Trenner; M7 Kurzform mit max_length=200 (AC-13); M8 Feld nicht gesetzt; M9 Staging-Normalisierung entfernt (a0); M10 Premium liest Kurzform (Golden premium_sms); M11 SMS-Versand liest Kurzform; M12 preview_service liest Kurzform; M13/M17 Kopf wird gesplittet bzw. veraendert (AC-8). M14/M16 aequivalente Mutanten (Trenner-Laenge 1), zu Recht gruen.
**UNGEFANGEN: M15** (src/output/tokens/render.py:47, `_draw` ersetzt Leerzeichen innerhalb eines Tokens durch den Trenner) bleibt bei 89 passed gruen. Kein laufender Test hat ein Token mit innerem Leerzeichen; AC-9 ist nur in den xfail-Tests von B/C belegt. Produktivcode korrekt (Probe), aber AC-9 fuer die Lieferung #3706 durch keinen laufenden Test bewacht. Finding F001.
**Implementierer:** n/a.

## Herkunft der Vorbedingungen

- Telegram- und SMS-Nutzlast: real zugestellt an lokale Aufzeichnungs-Server (Telegram-Stub, seven.io-Stub) ueber `NotificationService.send_trip_report` (test_3706_a1, Fixtures aus test_telegram_kurzstil_trip_briefing), keine Mocks.
- Kuerzungs-Vorbedingung (AC-13): der Test prueft selbst, dass `SU2` in der SMS fehlt und `!TS:H@11` bleibt; 11 OfficialAlert als Eingabe.
- Goldens: aus dem echten Versandweg, Freigabe `fachlich` in tests/golden/FREIGABE.json.
- Staging-Werkzeug-Text: echte `_pruefe_telegram` mit Aufzeichnungs-Runner (#3571/#3573-Fixtures).

## Nachpruefung (Runde 3)
Neuer Test tests/tdd/test_3706_a1_trip_briefing_zeilen.py::test_ac9_token_mit_innerem_leerzeichen_bleibt_eine_zeile (render_line direkt). Mutation M15 erneut per String-Ersetzung (Sicherung im Scratchpad, cmp-identisch wiederhergestellt): Test rot (1 failed, 4 passed); ohne Mutation gruen. Voller Lauf (17 Dateien inkl. test_3571/3573): siehe docs/artifacts/feat-3706-kurzform-zeilen/test-run-output.txt. src unveraendert (Diff gegen vorab gesicherten Patch identisch).
Code references (unveraendert geprueft):

Code reference: src/app/models.py:970
Code reference: src/output/renderers/sms_trip.py:759
Code reference: src/output/renderers/trip_report.py:503
Code reference: src/output/tokens/render.py:47
Code reference: src/services/notification_service.py:958
Code reference: .claude/tools/staging_kanal_pruefen.py:250

## Findings

- F001 [RESOLVED in Runde 3] MEDIUM edge_case (Testluecke): AC-9 (Trip) ohne laufenden Test. Code reference: src/output/tokens/render.py:47. Mutation M15 ungefangen. Remediation: Test (z. B. render_line-Direkttest oder Trip mit amtlicher Warnung) mit Token `G45->72@Do15 13-18`, Assert unzerteilte Zeile.
- F002 LOW/informativ, nicht blockierend (Auto-Freigabe im Workflow-State protokolliert, Spec-Kopf wird nach Freigabe nicht editiert): Spec-Frontmatter `status: draft` und `- [ ] Approved` unmarkiert, FREIGABE.json vermerkt PO-Abnahme. Code reference: docs/specs/modules/feat_3706_telegram_kurzform_zeilen.md:7,15. Vor Phase-6-Gate abgleichen.

## Verdict

VERDICT: VERIFIED (alle ACs belegt, F001 resolved per Mutation M15 rot/gruen, 11 xfail spec-konform)

## Geprüfte Dateien

- sha256:f7f7acd1db58f4c226b53e82ac260540d7a6c73692f38109c42fd7dc7dd03fe3  .claude/tools/staging_kanal_pruefen.py
- sha256:2d08955022fac29f5ac230cc25b25df40728e9f19c656fff72859c8d48b68693  src/app/models.py
- sha256:28f86beee2a6ca3e8f507f8ffd493fe10483c2ac222bd5c35600fa95201e52f5  src/output/renderers/sms_trip.py
- sha256:bcd4a3e60f24a421ded7616aa0a1ec6e60d33bf519a425943a0e29f6c0027794  src/output/renderers/trip_report.py
- sha256:db2952a0cf647d39aa4d5cb95609d8f95e38c6b6f69ae93f3fc95d6c6bcf23d0  src/output/tokens/render.py
- sha256:fc793401d4978961301bb972b72ff299f2513c71e8826d1519e8bd79553d6102  src/services/notification_service.py

## Prüfbasis

- base: 91e68b2129a766c13c8e4b1a23c811b1e474f6f3
- blob:b5a89a8d38e48a2fe382976285564540b9cd8a7c  .claude/tools/staging_kanal_pruefen.py
- blob:1a75a0a40a460426f872513e23fd1a5b9d039d27  src/app/models.py
- blob:85ec443237b8718ba9936ddcf1f6207f7efbba29  src/output/renderers/sms_trip.py
- blob:7d33f5eaa0327a5959e39c3f2dbe0e40ddf5a228  src/output/renderers/trip_report.py
- blob:3034d962c76dac59f141273c155b7b9c6ca0c027  src/output/tokens/render.py
- blob:a5500abc4925a9c1d401db5ca2d0fd70d5289172  src/services/notification_service.py
- fp:c725d88efe134fd3c57b6e733657788f823894e27038ae7235994fbc1c999f5a  .claude/tools/staging_kanal_pruefen.py
- fp:c3bb9452c74a9ef27a49ac95bc94defd4dca9a020cc7309aa834521371cb872c  src/app/models.py
- fp:39b69d068615fb992aebc9a8c0f02abb30d7a02ce0531f31833f8844ba952a97  src/output/renderers/sms_trip.py
- fp:bdee42397bcdb6147a6ec97d50f3d3886075a85ac3f97712d19bbf52804811b4  src/output/renderers/trip_report.py
- fp:db15ec16ca7155e21d35f42d7c3961494c379bb473165e323e14628db4a1e47e  src/output/tokens/render.py
- fp:9234109a478707a490b5ae1e9aa7c473ce4da41405ad5891a436c912d8143641  src/services/notification_service.py

## Geprüfte Dateien

- sha256:f7f7acd1db58f4c226b53e82ac260540d7a6c73692f38109c42fd7dc7dd03fe3  .claude/tools/staging_kanal_pruefen.py
- sha256:2d08955022fac29f5ac230cc25b25df40728e9f19c656fff72859c8d48b68693  src/app/models.py
- sha256:28f86beee2a6ca3e8f507f8ffd493fe10483c2ac222bd5c35600fa95201e52f5  src/output/renderers/sms_trip.py
- sha256:bcd4a3e60f24a421ded7616aa0a1ec6e60d33bf519a425943a0e29f6c0027794  src/output/renderers/trip_report.py
- sha256:db2952a0cf647d39aa4d5cb95609d8f95e38c6b6f69ae93f3fc95d6c6bcf23d0  src/output/tokens/render.py
- sha256:fc793401d4978961301bb972b72ff299f2513c71e8826d1519e8bd79553d6102  src/services/notification_service.py

## Prüfbasis

- base: e9e26b3b3affd0255e1ea86e8b9327a49219fc87
- blob:b5a89a8d38e48a2fe382976285564540b9cd8a7c  .claude/tools/staging_kanal_pruefen.py
- blob:1a75a0a40a460426f872513e23fd1a5b9d039d27  src/app/models.py
- blob:85ec443237b8718ba9936ddcf1f6207f7efbba29  src/output/renderers/sms_trip.py
- blob:7d33f5eaa0327a5959e39c3f2dbe0e40ddf5a228  src/output/renderers/trip_report.py
- blob:3034d962c76dac59f141273c155b7b9c6ca0c027  src/output/tokens/render.py
- blob:a5500abc4925a9c1d401db5ca2d0fd70d5289172  src/services/notification_service.py
- fp:c725d88efe134fd3c57b6e733657788f823894e27038ae7235994fbc1c999f5a  .claude/tools/staging_kanal_pruefen.py
- fp:c3bb9452c74a9ef27a49ac95bc94defd4dca9a020cc7309aa834521371cb872c  src/app/models.py
- fp:39b69d068615fb992aebc9a8c0f02abb30d7a02ce0531f31833f8844ba952a97  src/output/renderers/sms_trip.py
- fp:bdee42397bcdb6147a6ec97d50f3d3886075a85ac3f97712d19bbf52804811b4  src/output/renderers/trip_report.py
- fp:db15ec16ca7155e21d35f42d7c3961494c379bb473165e323e14628db4a1e47e  src/output/tokens/render.py
- fp:9234109a478707a490b5ae1e9aa7c473ce4da41405ad5891a436c912d8143641  src/services/notification_service.py
