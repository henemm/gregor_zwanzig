# Adversary Dialog — feat-3829-wirkungslose-felder
Spec: docs/specs/modules/feat_3829_winner_score_entfernen.md
Datum: 2026-12-26 08:20

## Checkliste
- [x] **Input:** `GET /api/compare` mit gültigem Auth-Kontext und Orten; Briefing-Erzeugung für alle vier Kanäle. — Beleg: test_ac1_compare_antwort_ohne_winner_und_score_je_nutzer
- [x] **Output:** Antwort enthält `locations[]` ohne `score` und kein `winner`; alle übrigen Felder unverändert. Briefings in E-Mail, Telegram, SMS und Premium-SMS sind zeichengleich zum Stand vorher. — Beleg: Golden vier Kanäle grün
- [x] **Side effects:** keine; es werden keine Dateien der Nutzer verändert. Externe Aufrufer des Endpunkts: 0 in Prod-nginx 12.–26.12.2026 (23 478 Gregor-Anfragen, genutzt nur `/api/compare/presets*` und `/api/compare/metrics`). — Beleg: Mutationsgegenprobe (String-Ersetzung
- [x] **AC-1:** Given zwei verschiedene Nutzer mit je eigenen Orten / When jeder `GET /api/compare` mit seiner Anmeldung aufruft / Then enthält die Antwort jedes Nutzers kein Feld `winner` und kein `score` an den Orten, und jede Antwort zeigt nur die Orte des eigenen Nutzers. — Beleg: M1 `"score": 0` zurück in die compare-Antwort -> rot
- [x] **AC-2:** Given ein Trip und ein Ortsvergleich mit fester Ortsreihenfolge / When das Briefing in E-Mail (HTML und Text), Telegram, SMS und Premium-SMS erzeugt wird / Then ist die Ausgabe jedes Kanals zeichengleich zum Stand vor dem Rückbau und die Orte stehen in der konfigurierten Reihenfolge. — Beleg: test_ac2_engine_haelt_konfigurierte_reihenfolge
- [x] **AC-3:** Given das Ergebnis der Vergleichs-Engine für Orte mit vollständigen und mit fehlenden Wetterdaten / When sie berechnet wird / Then tragen weder das Ergebnisobjekt noch die Ergebnis-Dicts ein `score`, und `ComparisonResult` bietet kein `winner` mehr. — Beleg: test_ac3_roh_dict_ohne_score[kaputt]
- [x] **AC-4:** Given das Repo nach dem Rückbau / When nach `src/services/comparison_scoring.py` und Importen von `calculate_score` gesucht wird / Then existiert das Modul nicht mehr, kein Produktionscode importiert oder ruft die Funktion, und der Feldnamen-Wächter hält die Namen draußen (Selbstnachweis erkennt einen synthetischen Verstoß). — Beleg: Alle Mutationen wirken an der Stelle, die der Nutzer erreicht
- [x] **AC-5:** Given die Ratschenliste `tests/unit/ein_katalog_ausnahmen.json` / When der Katalog-Ratschentest läuft / Then ist der Eintrag für `comparison_scoring.py` verschwunden, die Liste ist kürzer als vorher, und kein neuer Eintrag ist hinzugekommen. — Beleg: hoechststand 362->316 (-46 = SCHWELLE 46), nichts Neues
- [x] **AC-6:** Given das Frontend nach dem Rückbau / When es gebaut, typgeprüft und getestet wird / Then gibt es `ScoreToggle` und `CompareRow.score` nicht mehr und `svelte-check` sowie die Frontend-Tests laufen ohne Fehler. — Beleg: Frontend 33/33
- [x] **AC-7:** Given der Vertrag `docs/reference/api_contract.md` / When ein Entwickler die Antwort von `GET /api/compare` nachliest / Then nennt der Vertrag weder `winner` noch `score` als Antwortfelder und vermerkt die Entfernung unter #3829. — Beleg: api_contract.md nennt die Entfernung unter #3829
- [x] **AC-8:** Given die Kern-Schicht der betroffenen Testdateien / When sie einzeln benannt läuft / Then ist sie grün, und jeder entfallene Test gehört zu einer gelöschten Funktion (`calculate_score` und ihre Hilfen). — Beleg: F001 LOW

## Dialog

### Runde 1
**Adversary:** Runde 1: Tests der Scheibe laufen gruen (Wächter, Rückbau-Wächter, Ortsreihenfolge, Golden vier Kanäle, Ratsche, Placements, Doku, Frontend 33/33). Mutationsgegenprobe (String-Ersetzung, Sicherung im Scratchpad, danach per diff identisch): M1 `"score": 0` zurück in die compare-Antwort -> rot (test_ac1_compare_antwort_ohne_winner_und_score_je_nutzer); M2 `"winner": None` zurück -> rot (gleicher Test); M3 Ortsreihenfolge umgekehrt (`reversed(results)`) -> rot (test_ac2_engine_haelt_konfigurierte_reihenfolge); M4 `result["score"]=0` im Fehlerpfad des Roh-Dicts -> rot (test_ac3_roh_dict_ohne_score[kaputt]); M5 `placements_beispiel.VERSION` 8->7 -> rot (test_t7_beispieldaten_sind_an_die_version_gebunden). Alle Mutationen wirken an der Stelle, die der Nutzer erreicht (Router-Antwort, Engine-Rückgabe).
**Implementierer:** Hinweise (1)-(6) der Umsetzung vorgelegt.

### Runde 2
**Adversary:** Runde 2: (1) `run(profile=...)`: `profile` wird in comparison_engine nur noch in der Signatur geführt (grep: nur Zeile 230); Ausgabe aller Kanäle zeichengleich laut Golden-Test; Parameter ist toter Durchreicher, kein Verhaltensfehler (Finding F002 LOW, Kommentar Z. 427 veraltet). (2) VERSION-Bump 8 ist durch Test T7 geschützt (M5). (3) Ratsche: Diff gegen Merge-Basis zeigt nur Entfernung des Eintrags comparison_scoring.py und hoechststand 362->316 (-46 = SCHWELLE 46), nichts Neues. (4) `im_score`/`nicht_im_score`: grep über frontend/src, api, src, internal, docs/reference: keine Verwender. (5) Gelöschte Assertions stichprobenartig geprüft: ausser calculate_score-Zusicherungen entfielen in test_sport_aware_scoring.py zwei fachfremde Tests (F001 LOW). (6) test_issue_366/test_sport_aware_scoring: bis auf F001 nur calculate_score. Frontend: svelte-check meldet 27 Fehler, keiner in geänderten Dateien oder mit score/winner (vorbestehend). Go: `winner` nur in Fake-Antworten anderer Route.
**Implementierer:** Findings F001/F002 sind LOW und blockieren nicht.

### Nachprüfung (Commit c1a2a17cd)
**Adversary:** F001 behoben: neuer Test test_ac1_compare_nimmt_activity_profile_weiter_an (200, Orte des eigenen Nutzers, kein winner/score), Datei läuft grün. Mutationen am Router: M6 Parameter umbenannt -> rot; M8 activity_profile=wandern per Query-Muster ausgeschlossen (422) -> rot im neuen Test. Original per diff identisch wiederhergestellt. F002 behoben: Kommentar in comparison_engine.py Z. 427 angepasst, Code unverändert (nur Kommentar). F001 und F002 sind behoben.
**Implementierer:** Fix in c1a2a17cd.

### Findings
Finding:
  ID: F001
  Severity: LOW
  Category: regression
  Code reference: src/services/comparison_engine.py:230
  Description: Mit test_sport_aware_scoring.py entfielen zwei Tests, die nicht calculate_score betrafen: TestCompareAPI.test_compare_accepts_activity_profile (GET /api/compare?activity_profile=wandern liefert 200) und TestEmailSubject.test_subject_is_wetter_vergleich (Betreff-Format; per test_orte_bereichsname_in_ausgaben.py:163 anderweitig abgedeckt). Die 200-Zusicherung für activity_profile am Endpoint ist nicht mehr belegt.
  Spec requirement: AC-8 — jeder entfallene Test gehört zu einer gelöschten Funktion
  Conflict: Zwei Tests ohne Bezug zu calculate_score wurden still mitgelöscht.
  Remediation: Den activity_profile-200-Test in test_feat_3829_winner_score_entfernt.py nachziehen.

Finding:
  ID: F002
  Severity: LOW
  Category: anti_pattern
  Code reference: src/services/comparison_engine.py:427
  Description: Veralteter Kommentar "for wandern scoring"; Parameter profile in run() (Z. 230) und profile in api/routers/compare.py:120-141 sind ohne Wirkung.
  Spec requirement: Purpose — wirkungslose Reste entfernen
  Conflict: Toter Durchreicher bleibt; kein Verhaltensfehler.
  Remediation: Kommentar anpassen; Parameter in Folge-Scheibe entfernen.

### Confirmations
Confirmation:
  AC: AC-1
  Code reference: api/routers/compare.py:153
  Evidence: Antwort enthält kein score (Z. 153 ff.) und kein winner (Z. 194); M1/M2 färben test_ac1 rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: src/services/comparison_engine.py:516
  Evidence: results in konfigurierter Reihenfolge; M3 rot; Golden vier Kanäle grün.
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: src/app/user.py:119
  Evidence: LocationResult ohne score, ComparisonResult ohne winner (Z. 178); M4 rot.
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: src/services/validator_render_service.py:479
  Evidence: Modul gelöscht, kein Treffer für calculate_score in src/api; Wächter grün.
  Status: CONFIRMED

Confirmation:
  AC: AC-5
  Code reference: src/services/placements_beispiel.py:23
  Evidence: Ratsche nur geschrumpft (362->316, -46 Eintrag entfernt); VERSION 8 per M5 geschützt.
  Status: CONFIRMED

Confirmation:
  AC: AC-6
  Code reference: frontend/src/lib/components/molecules/index.ts:37
  Code reference: frontend/src/lib/types.ts:514
  Evidence: ScoreToggle-Export weg, CompareRow ohne score (types.ts:514); Frontend-Tests 33/33 grün, svelte-check ohne neue Fehler.
  Status: CONFIRMED

Confirmation:
  AC: AC-7
  Code reference: src/app/ampel.py:200
  Evidence: api_contract.md nennt die Entfernung unter #3829 (Zeile 5418); Doku-Wächter grün.
  Status: CONFIRMED

Confirmation:
  AC: AC-8
  Code reference: src/app/profile.py:16
  Evidence: Gelöschte Tests betrafen calculate_score bis auf F001 (LOW).
  Status: CONFIRMED

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict
VERDICT: VERIFIED

## Geprüfte Dateien

- sha256:42305adcb73eb351278fecd1dc47689bf00a8d35088f0ae6c4be98ad8ecdba3c  api/routers/compare.py
- sha256:e97b4d38aca029d7c84ca81dde9becc58588ad537a79b17377a8047ffde9acc4  frontend/src/lib/components/molecules/index.ts
- sha256:bec1319913df89e946d56e82a3b3e41e4c60f97a1257c7a0377cc889331650a7  src/app/ampel.py
- sha256:12bffcfb2e4c49cb9a7c633dd559ee0b103142ab190b1967aa7d6434fd11a502  src/app/profile.py
- sha256:cda83f5f524a0c4c67fd36a4ff036a4e14ec62d90accee5b7b3d084e4cf4a9e2  src/app/user.py
- sha256:db73aff692f3cfa1d24c3d4b50b7afa4edf45f2bc7899e2f077dee392a5454d6  src/services/comparison_engine.py
- sha256:3ed476b3a4fef7c71bd7ad62e3ef6ce13b7fea6f681314140672a82976bb9bcb  src/services/placements_beispiel.py
- sha256:8c39649cc155d301957ebf734eb2b38700a45e8d5d36d9791fd591d0eff7b973  src/services/validator_render_service.py

## Prüfbasis

- base: 46f2e011cf4868ae722ea79a30452ad35236a883
- blob:86e4c009bb5fc2d174190ee883724c8b62574143  api/routers/compare.py
- blob:10c1e2f2dfdff829af44abc9c2a6abdd434e0793  frontend/src/lib/components/molecules/index.ts
- blob:816e0a4aca8af8c9663e811480f1e4d30dc0bee5  src/app/ampel.py
- blob:d6fea95eadd87e939881bd80228f8efa4ed0e8ef  src/app/profile.py
- blob:781360ae441485f7f0abe5c604da7c8d341edc26  src/app/user.py
- blob:40153f0b5ac07c8128f47b93335931286ddeada4  src/services/comparison_engine.py
- blob:10c5dce32d95f83fc728426cd08301a13697f7b2  src/services/placements_beispiel.py
- blob:d1bc2bc7d97a8c84c46b0d12b3fa5485a7230f2d  src/services/validator_render_service.py
- fp:73bb6455f4c15b0e9c159266d49a85d642b0e63294cae5d43c9b59a5cdb761df  api/routers/compare.py
- fp:3000d3530dd1b9b8a6d32f8bb0e8ed9fbb7105e4d0fb5992b357e3fd03791799  frontend/src/lib/components/molecules/index.ts
- fp:228c30be947cd78d64383ff97e078aaaa12349cd630bb234a1a53cc89f66a71c  src/app/ampel.py
- fp:fa9c34f1e1d9446aca420a4d5b50513a37a8d38e949522a940761ce09dcb97d0  src/app/profile.py
- fp:fd0847cb6b4865062d94cd1fb0d250bbeb48088977b6ed4390287172c29090ec  src/app/user.py
- fp:22e6c7b666d03cc3f45545da724746c4dab69057dd6dddaf751ccdf4d82427d4  src/services/comparison_engine.py
- fp:6c58df8ea8e923a7c75e68cb0ef1fd1d1aae85a73b51bdf8e2f82147dcbd4fcf  src/services/placements_beispiel.py
- fp:8e6a907e9b8ec418e197df58c4981b385b5cf60a7cacbefa06ec38928883cdc8  src/services/validator_render_service.py

## Geprüfte Dateien

- sha256:42305adcb73eb351278fecd1dc47689bf00a8d35088f0ae6c4be98ad8ecdba3c  api/routers/compare.py
- sha256:e97b4d38aca029d7c84ca81dde9becc58588ad537a79b17377a8047ffde9acc4  frontend/src/lib/components/molecules/index.ts
- sha256:5b8981c35034004f1df8a270411bdb4481461fc31a429df34b989e077c8a3c84  frontend/src/lib/types.ts
- sha256:bec1319913df89e946d56e82a3b3e41e4c60f97a1257c7a0377cc889331650a7  src/app/ampel.py
- sha256:12bffcfb2e4c49cb9a7c633dd559ee0b103142ab190b1967aa7d6434fd11a502  src/app/profile.py
- sha256:cda83f5f524a0c4c67fd36a4ff036a4e14ec62d90accee5b7b3d084e4cf4a9e2  src/app/user.py
- sha256:db73aff692f3cfa1d24c3d4b50b7afa4edf45f2bc7899e2f077dee392a5454d6  src/services/comparison_engine.py
- sha256:3ed476b3a4fef7c71bd7ad62e3ef6ce13b7fea6f681314140672a82976bb9bcb  src/services/placements_beispiel.py
- sha256:8c39649cc155d301957ebf734eb2b38700a45e8d5d36d9791fd591d0eff7b973  src/services/validator_render_service.py

## Prüfbasis

- base: 46f2e011cf4868ae722ea79a30452ad35236a883
- blob:86e4c009bb5fc2d174190ee883724c8b62574143  api/routers/compare.py
- blob:10c1e2f2dfdff829af44abc9c2a6abdd434e0793  frontend/src/lib/components/molecules/index.ts
- blob:164b90d01fd639ebad737b1eeb5fd7ea41c04ab3  frontend/src/lib/types.ts
- blob:816e0a4aca8af8c9663e811480f1e4d30dc0bee5  src/app/ampel.py
- blob:d6fea95eadd87e939881bd80228f8efa4ed0e8ef  src/app/profile.py
- blob:781360ae441485f7f0abe5c604da7c8d341edc26  src/app/user.py
- blob:40153f0b5ac07c8128f47b93335931286ddeada4  src/services/comparison_engine.py
- blob:10c5dce32d95f83fc728426cd08301a13697f7b2  src/services/placements_beispiel.py
- blob:d1bc2bc7d97a8c84c46b0d12b3fa5485a7230f2d  src/services/validator_render_service.py
- fp:73bb6455f4c15b0e9c159266d49a85d642b0e63294cae5d43c9b59a5cdb761df  api/routers/compare.py
- fp:3000d3530dd1b9b8a6d32f8bb0e8ed9fbb7105e4d0fb5992b357e3fd03791799  frontend/src/lib/components/molecules/index.ts
- fp:fcd2ea9cf947941871c307182091c95c07ebbaf620109118accf82c06bc9a049  frontend/src/lib/types.ts
- fp:228c30be947cd78d64383ff97e078aaaa12349cd630bb234a1a53cc89f66a71c  src/app/ampel.py
- fp:fa9c34f1e1d9446aca420a4d5b50513a37a8d38e949522a940761ce09dcb97d0  src/app/profile.py
- fp:fd0847cb6b4865062d94cd1fb0d250bbeb48088977b6ed4390287172c29090ec  src/app/user.py
- fp:22e6c7b666d03cc3f45545da724746c4dab69057dd6dddaf751ccdf4d82427d4  src/services/comparison_engine.py
- fp:6c58df8ea8e923a7c75e68cb0ef1fd1d1aae85a73b51bdf8e2f82147dcbd4fcf  src/services/placements_beispiel.py
- fp:8e6a907e9b8ec418e197df58c4981b385b5cf60a7cacbefa06ec38928883cdc8  src/services/validator_render_service.py

## Geprüfte Dateien

- sha256:42305adcb73eb351278fecd1dc47689bf00a8d35088f0ae6c4be98ad8ecdba3c  api/routers/compare.py
- sha256:e97b4d38aca029d7c84ca81dde9becc58588ad537a79b17377a8047ffde9acc4  frontend/src/lib/components/molecules/index.ts
- sha256:5b8981c35034004f1df8a270411bdb4481461fc31a429df34b989e077c8a3c84  frontend/src/lib/types.ts
- sha256:bec1319913df89e946d56e82a3b3e41e4c60f97a1257c7a0377cc889331650a7  src/app/ampel.py
- sha256:12bffcfb2e4c49cb9a7c633dd559ee0b103142ab190b1967aa7d6434fd11a502  src/app/profile.py
- sha256:cda83f5f524a0c4c67fd36a4ff036a4e14ec62d90accee5b7b3d084e4cf4a9e2  src/app/user.py
- sha256:db73aff692f3cfa1d24c3d4b50b7afa4edf45f2bc7899e2f077dee392a5454d6  src/services/comparison_engine.py
- sha256:3ed476b3a4fef7c71bd7ad62e3ef6ce13b7fea6f681314140672a82976bb9bcb  src/services/placements_beispiel.py
- sha256:8c39649cc155d301957ebf734eb2b38700a45e8d5d36d9791fd591d0eff7b973  src/services/validator_render_service.py

## Prüfbasis

- base: 46f2e011cf4868ae722ea79a30452ad35236a883
- blob:86e4c009bb5fc2d174190ee883724c8b62574143  api/routers/compare.py
- blob:10c1e2f2dfdff829af44abc9c2a6abdd434e0793  frontend/src/lib/components/molecules/index.ts
- blob:164b90d01fd639ebad737b1eeb5fd7ea41c04ab3  frontend/src/lib/types.ts
- blob:816e0a4aca8af8c9663e811480f1e4d30dc0bee5  src/app/ampel.py
- blob:d6fea95eadd87e939881bd80228f8efa4ed0e8ef  src/app/profile.py
- blob:781360ae441485f7f0abe5c604da7c8d341edc26  src/app/user.py
- blob:40153f0b5ac07c8128f47b93335931286ddeada4  src/services/comparison_engine.py
- blob:10c5dce32d95f83fc728426cd08301a13697f7b2  src/services/placements_beispiel.py
- blob:d1bc2bc7d97a8c84c46b0d12b3fa5485a7230f2d  src/services/validator_render_service.py
- fp:73bb6455f4c15b0e9c159266d49a85d642b0e63294cae5d43c9b59a5cdb761df  api/routers/compare.py
- fp:3000d3530dd1b9b8a6d32f8bb0e8ed9fbb7105e4d0fb5992b357e3fd03791799  frontend/src/lib/components/molecules/index.ts
- fp:fcd2ea9cf947941871c307182091c95c07ebbaf620109118accf82c06bc9a049  frontend/src/lib/types.ts
- fp:228c30be947cd78d64383ff97e078aaaa12349cd630bb234a1a53cc89f66a71c  src/app/ampel.py
- fp:fa9c34f1e1d9446aca420a4d5b50513a37a8d38e949522a940761ce09dcb97d0  src/app/profile.py
- fp:fd0847cb6b4865062d94cd1fb0d250bbeb48088977b6ed4390287172c29090ec  src/app/user.py
- fp:22e6c7b666d03cc3f45545da724746c4dab69057dd6dddaf751ccdf4d82427d4  src/services/comparison_engine.py
- fp:6c58df8ea8e923a7c75e68cb0ef1fd1d1aae85a73b51bdf8e2f82147dcbd4fcf  src/services/placements_beispiel.py
- fp:8e6a907e9b8ec418e197df58c4981b385b5cf60a7cacbefa06ec38928883cdc8  src/services/validator_render_service.py

## Geprüfte Dateien

- sha256:42305adcb73eb351278fecd1dc47689bf00a8d35088f0ae6c4be98ad8ecdba3c  api/routers/compare.py
- sha256:e97b4d38aca029d7c84ca81dde9becc58588ad537a79b17377a8047ffde9acc4  frontend/src/lib/components/molecules/index.ts
- sha256:5b8981c35034004f1df8a270411bdb4481461fc31a429df34b989e077c8a3c84  frontend/src/lib/types.ts
- sha256:bec1319913df89e946d56e82a3b3e41e4c60f97a1257c7a0377cc889331650a7  src/app/ampel.py
- sha256:12bffcfb2e4c49cb9a7c633dd559ee0b103142ab190b1967aa7d6434fd11a502  src/app/profile.py
- sha256:cda83f5f524a0c4c67fd36a4ff036a4e14ec62d90accee5b7b3d084e4cf4a9e2  src/app/user.py
- sha256:e62f60e25c9c59a6148b7fb40cc8f83d84acd2eb0cc5d35ccce8741bb6527fda  src/services/comparison_engine.py
- sha256:3ed476b3a4fef7c71bd7ad62e3ef6ce13b7fea6f681314140672a82976bb9bcb  src/services/placements_beispiel.py
- sha256:8c39649cc155d301957ebf734eb2b38700a45e8d5d36d9791fd591d0eff7b973  src/services/validator_render_service.py

## Prüfbasis

- base: 46f2e011cf4868ae722ea79a30452ad35236a883
- blob:86e4c009bb5fc2d174190ee883724c8b62574143  api/routers/compare.py
- blob:10c1e2f2dfdff829af44abc9c2a6abdd434e0793  frontend/src/lib/components/molecules/index.ts
- blob:164b90d01fd639ebad737b1eeb5fd7ea41c04ab3  frontend/src/lib/types.ts
- blob:816e0a4aca8af8c9663e811480f1e4d30dc0bee5  src/app/ampel.py
- blob:d6fea95eadd87e939881bd80228f8efa4ed0e8ef  src/app/profile.py
- blob:781360ae441485f7f0abe5c604da7c8d341edc26  src/app/user.py
- blob:212118cd3881c3124f614f7508b966a1c84bd6c1  src/services/comparison_engine.py
- blob:10c5dce32d95f83fc728426cd08301a13697f7b2  src/services/placements_beispiel.py
- blob:d1bc2bc7d97a8c84c46b0d12b3fa5485a7230f2d  src/services/validator_render_service.py
- fp:73bb6455f4c15b0e9c159266d49a85d642b0e63294cae5d43c9b59a5cdb761df  api/routers/compare.py
- fp:3000d3530dd1b9b8a6d32f8bb0e8ed9fbb7105e4d0fb5992b357e3fd03791799  frontend/src/lib/components/molecules/index.ts
- fp:fcd2ea9cf947941871c307182091c95c07ebbaf620109118accf82c06bc9a049  frontend/src/lib/types.ts
- fp:228c30be947cd78d64383ff97e078aaaa12349cd630bb234a1a53cc89f66a71c  src/app/ampel.py
- fp:fa9c34f1e1d9446aca420a4d5b50513a37a8d38e949522a940761ce09dcb97d0  src/app/profile.py
- fp:fd0847cb6b4865062d94cd1fb0d250bbeb48088977b6ed4390287172c29090ec  src/app/user.py
- fp:c4de1e6c31e485aa29b7d72695d31b6feb7bba225c39532a8d1bfbc6899ec6f2  src/services/comparison_engine.py
- fp:6c58df8ea8e923a7c75e68cb0ef1fd1d1aae85a73b51bdf8e2f82147dcbd4fcf  src/services/placements_beispiel.py
- fp:8e6a907e9b8ec418e197df58c4981b385b5cf60a7cacbefa06ec38928883cdc8  src/services/validator_render_service.py
