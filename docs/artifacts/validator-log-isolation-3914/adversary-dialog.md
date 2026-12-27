# Adversary Dialog — validator-log-isolation-3914
Spec: docs/specs/fast/validator-log-isolation-3914.md
Datum: 2026-12-27 03:23

## Checkliste
- [x] **AC-1:** Given ein Testlauf, When ein Validator sein Protokoll schreibt, Then liegt die Datei im temporären Verzeichnis und das geteilte Protokoll-Verzeichnis ist unverändert. — Beleg: AC-1 jeweils rot
- [x] **AC-2:** Given `GZ_WORKFLOW_LOG_DIR` ist nicht gesetzt (Betrieb), When ein Validator schreibt, Then gilt unverändert der bisherige Ablageort im geteilten Hauptrepo. — Beleg: geteiltes _log vorher/nachher identisch (1969)
- [x] **AC-3:** Given die bestehenden Tests zu Validator-Protokollen und Renderer-Gate, When sie laufen, Then bleiben sie grün. — Beleg: 4 Dateien 85 passed

## Dialog

### Runde 1
Runde 1: Spec-Tests und Alt-Tests gelaufen. Erstbefund F001 (HIGH): tests/tdd/test_validatoren_lang_verdrahtung.py 12 rot, weil conftest-Override das Log aus der Hooks-Kopie umleitet (AC-3 damals verletzt). Details im Erstprotokoll adversary-dialog.md.
Code reference: tests/tdd/test_validatoren_lang_verdrahtung.py:150
Code reference: .claude/hooks/_validator_log.py:48
Code reference: .claude/hooks/briefing_mail_validator.py:1691
Code reference: .claude/hooks/deviation_alert_mail_validator.py:766
Code reference: .claude/hooks/email_spec_validator.py:89
Code reference: .claude/hooks/official_alert_mail_validator.py:568
Code reference: .claude/hooks/radar_alert_mail_validator.py:373
Code reference: .claude/hooks/kanal_validator.py:600

### Runde 2
Runde 2: Mutationsgegenprobe: Override je Validator (5), kanal-Abfrage und conftest-Fixture entfernt: AC-1 jeweils rot, Restore per cmp identisch. Nachpruefung: F001 per setenv in Fixture hooks_kopie behoben (Assertionen unveraendert), 4 Dateien 85 passed, geteiltes _log vorher/nachher identisch (1969).
Code reference: tests/tdd/test_validatoren_lang_verdrahtung.py:140
Code reference: tests/tdd/test_3914_validator_log_isolation.py:75

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

Eigene Laeufe (adversary-tests.txt .. tests4.txt) und Code-Lektuere.

## Verdict
**VERIFIED**

F001 behoben und belegt; AC-1 bis AC-3 erfuellt.

## Geprüfte Dateien

- sha256:26f366745708a42229a4beab0b6d76ad28e6978e0d76aab91f394d77ee21142d  .claude/hooks/_validator_log.py
- sha256:aa4df72b77863e762443fea63216f4818519a106ac01794c943874084315d3d3  .claude/hooks/briefing_mail_validator.py
- sha256:411792691c4ee7688c336131b6946cbff9257c260b95f2ca3ae6d7f9109c476f  .claude/hooks/deviation_alert_mail_validator.py
- sha256:b6e0c116553d4fc12947ac60789db4d8eb04a5cd99f6a0591c523c5162bf46b6  .claude/hooks/email_spec_validator.py
- sha256:ae4d28852297fa6dc90f00cf0bb08c62d8ab6a814e5c0c73927b7e3c7465002d  .claude/hooks/kanal_validator.py
- sha256:ffa5affce8f1b433c4211dd6a41684ee3480c3cfb2f72f1af3b2d91eb0a48281  .claude/hooks/official_alert_mail_validator.py
- sha256:b6c099551bf6c107393eae544211eb303d1eee5bdefe97b3822b42e0cf94aef3  .claude/hooks/radar_alert_mail_validator.py
- sha256:3a04318bb22911da73bf6e0cdf454a906f11c1c5b8b075c2e85f7b4cd80462ad  tests/tdd/test_3914_validator_log_isolation.py
- sha256:16c37663c79feb0020bf649a306e7c8849885df3986c81a4a58de1aab07f2a71  tests/tdd/test_validatoren_lang_verdrahtung.py

## Prüfbasis

- base: e65d62605f2738057eb8a8100ef46a12255932b4
- blob:86b3ebce66526208ee2ba1bf0f8dc477c9b9b748  .claude/hooks/_validator_log.py
- blob:f457a90f78a86c3401118f21c04cc9fb3d7481b1  .claude/hooks/briefing_mail_validator.py
- blob:658d77320743fb0f9d000239352600de370f0c98  .claude/hooks/deviation_alert_mail_validator.py
- blob:8ce48d1a8053c322ccdaedc89c88a8235c774f41  .claude/hooks/email_spec_validator.py
- blob:81eaf2edc027cb43bf0a1ea43b96d60205706b0b  .claude/hooks/kanal_validator.py
- blob:e4cdd33e3654c76ce8c190e22ca7fd03d22feddc  .claude/hooks/official_alert_mail_validator.py
- blob:a4d51287c933319b07bbbb8496acf7dae7782deb  .claude/hooks/radar_alert_mail_validator.py
- blob:1de8ad1b0895a5b2c9b25247bcaff1fb65fba657  tests/tdd/test_3914_validator_log_isolation.py
- blob:ed0c22f0a5f4c2e83bf9082f030cc6c938360875  tests/tdd/test_validatoren_lang_verdrahtung.py
- fp:354450898b411229af2b3cb29f3c6db9a6b97af0751b7d3b5a4cae8c8186d646  .claude/hooks/_validator_log.py
- fp:08b21d4ea79333f230ec023198b13cb9a05ea9cd5cf8ac97b06128a46bd42c2e  .claude/hooks/briefing_mail_validator.py
- fp:99837e032e2e255cef7c86b592dd35904c0e82f9f0ace8255148b75e812c21ac  .claude/hooks/deviation_alert_mail_validator.py
- fp:0c79c2c957e99552ff4dae953242cd606b04d5e90a4f6188bbbed725d945a5f3  .claude/hooks/email_spec_validator.py
- fp:6a7b396cde2754c9278b53f22c91481aa7e9e43d1833091774d1558210dfb71f  .claude/hooks/kanal_validator.py
- fp:08b21d4ea79333f230ec023198b13cb9a05ea9cd5cf8ac97b06128a46bd42c2e  .claude/hooks/official_alert_mail_validator.py
- fp:08b21d4ea79333f230ec023198b13cb9a05ea9cd5cf8ac97b06128a46bd42c2e  .claude/hooks/radar_alert_mail_validator.py
- fp:001f9a31d373b4bc5aab7d15e72a4b4095a3512627d89627153c6da203cc6650  tests/tdd/test_3914_validator_log_isolation.py
- fp:9e2e8cb0d6cc8c5711862115c02e5cee9c715173d372a73c5031121878248d41  tests/tdd/test_validatoren_lang_verdrahtung.py

## Geprüfte Dateien

- sha256:26f366745708a42229a4beab0b6d76ad28e6978e0d76aab91f394d77ee21142d  .claude/hooks/_validator_log.py
- sha256:aa4df72b77863e762443fea63216f4818519a106ac01794c943874084315d3d3  .claude/hooks/briefing_mail_validator.py
- sha256:411792691c4ee7688c336131b6946cbff9257c260b95f2ca3ae6d7f9109c476f  .claude/hooks/deviation_alert_mail_validator.py
- sha256:b6e0c116553d4fc12947ac60789db4d8eb04a5cd99f6a0591c523c5162bf46b6  .claude/hooks/email_spec_validator.py
- sha256:ae4d28852297fa6dc90f00cf0bb08c62d8ab6a814e5c0c73927b7e3c7465002d  .claude/hooks/kanal_validator.py
- sha256:ffa5affce8f1b433c4211dd6a41684ee3480c3cfb2f72f1af3b2d91eb0a48281  .claude/hooks/official_alert_mail_validator.py
- sha256:b6c099551bf6c107393eae544211eb303d1eee5bdefe97b3822b42e0cf94aef3  .claude/hooks/radar_alert_mail_validator.py
- sha256:3a04318bb22911da73bf6e0cdf454a906f11c1c5b8b075c2e85f7b4cd80462ad  tests/tdd/test_3914_validator_log_isolation.py
- sha256:16c37663c79feb0020bf649a306e7c8849885df3986c81a4a58de1aab07f2a71  tests/tdd/test_validatoren_lang_verdrahtung.py

## Prüfbasis

- base: e65d62605f2738057eb8a8100ef46a12255932b4
- blob:86b3ebce66526208ee2ba1bf0f8dc477c9b9b748  .claude/hooks/_validator_log.py
- blob:f457a90f78a86c3401118f21c04cc9fb3d7481b1  .claude/hooks/briefing_mail_validator.py
- blob:658d77320743fb0f9d000239352600de370f0c98  .claude/hooks/deviation_alert_mail_validator.py
- blob:8ce48d1a8053c322ccdaedc89c88a8235c774f41  .claude/hooks/email_spec_validator.py
- blob:81eaf2edc027cb43bf0a1ea43b96d60205706b0b  .claude/hooks/kanal_validator.py
- blob:e4cdd33e3654c76ce8c190e22ca7fd03d22feddc  .claude/hooks/official_alert_mail_validator.py
- blob:a4d51287c933319b07bbbb8496acf7dae7782deb  .claude/hooks/radar_alert_mail_validator.py
- blob:1de8ad1b0895a5b2c9b25247bcaff1fb65fba657  tests/tdd/test_3914_validator_log_isolation.py
- blob:ed0c22f0a5f4c2e83bf9082f030cc6c938360875  tests/tdd/test_validatoren_lang_verdrahtung.py
- fp:354450898b411229af2b3cb29f3c6db9a6b97af0751b7d3b5a4cae8c8186d646  .claude/hooks/_validator_log.py
- fp:08b21d4ea79333f230ec023198b13cb9a05ea9cd5cf8ac97b06128a46bd42c2e  .claude/hooks/briefing_mail_validator.py
- fp:99837e032e2e255cef7c86b592dd35904c0e82f9f0ace8255148b75e812c21ac  .claude/hooks/deviation_alert_mail_validator.py
- fp:0c79c2c957e99552ff4dae953242cd606b04d5e90a4f6188bbbed725d945a5f3  .claude/hooks/email_spec_validator.py
- fp:6a7b396cde2754c9278b53f22c91481aa7e9e43d1833091774d1558210dfb71f  .claude/hooks/kanal_validator.py
- fp:08b21d4ea79333f230ec023198b13cb9a05ea9cd5cf8ac97b06128a46bd42c2e  .claude/hooks/official_alert_mail_validator.py
- fp:08b21d4ea79333f230ec023198b13cb9a05ea9cd5cf8ac97b06128a46bd42c2e  .claude/hooks/radar_alert_mail_validator.py
- fp:001f9a31d373b4bc5aab7d15e72a4b4095a3512627d89627153c6da203cc6650  tests/tdd/test_3914_validator_log_isolation.py
- fp:9e2e8cb0d6cc8c5711862115c02e5cee9c715173d372a73c5031121878248d41  tests/tdd/test_validatoren_lang_verdrahtung.py
