# Adversary Dialog — fix-3774-orange-pille
Spec: docs/specs/modules/fix_3774_risiko_eine_quelle.md
Datum: 2026-12-05 09:39

## Checkliste
- [x] **Input:** `risk` einer Etappe: `green`, `yellow`, `orange`, `red` oder fehlend.
- [x] **Output:** Unverändert. Hub-Übersicht und mobile Karte zeigen OK, Achten, Kritisch (orange), Risiko und „—“ über `riskToPill`.
- [x] **Side effects:** Keine sichtbare Änderung. Weniger Code, kleinerer Katalog.
- [x] **AC-1:** Given das Modul `frontend/src/routes/_home/cockpitHelpers.ts` / When es importiert wird / Then exportiert es weder `riskTone` noch den Typ `RiskPillTone`, und die übrigen Helfer der Startseite funktionieren unverändert.
- [x] **AC-2:** Given der Quelltext der Frontend-Anwendung / When nach `StageList` und `StageDetailRow` gesucht wird / Then existieren beide Komponentendateien nicht mehr, und keine Datei (Export, Prüfstand, Anker, Wächter-Liste) verweist auf sie.
- [x] **AC-3:** Given alle Quelldateien unter `frontend/src` / When nach einer Abbildung des Etappen-Risikos (green, yellow, orange, red) auf Pillen-Ton oder Pillen-Wort gesucht wird / Then liegt sie ausschließlich in `stageRisk.ts`; das Schaufenster `StagePill` (anderes Modell high/med/low) ist ausgenommen.
- [x] **AC-4:** Given eine Etappe mit Stufe orange / When die Hub-Übersicht (`TripStageRow`) oder die mobile Karte (`StageCardM`) gerendert wird / Then zeigt die Pille weiterhin `data-tone="orange"` und „Kritisch“, in Englisch „Critical“.
- [x] **AC-5:** Given die Nutzertexte-Kataloge DE und EN / When die Schlüssel auf Verwender geprüft werden / Then gibt es keine verwaisten Schlüssel der gelöschten Komponenten, und DE und EN enthalten dieselben Schlüssel; genutzte Schlüssel (z. B. `trip.etappe.distanz`) bleiben.
- [x] **AC-6:** Given der gesamte Stand nach dem Aufräumen / When die Frontend-Testsuite mit `node --test` und `svelte-check` läuft / Then sind beide grün, ohne Ausnahmelisten zu erweitern.
- [x] **AC-7:** Given Staging mit einem Trip, der eine Etappe der Stufe orange hat / When die Hub-Übersicht dieses Trips geöffnet wird / Then zeigt die Etappenzeile in Deutsch „Kritisch“ und in Englisch „Critical“ in Orange. Teilbeleg: etappen_pille_vier_stufen_3260 rendert TripStageRow und StageCardM mit Stufe orange in DE und EN (data-tone="orange", „Kritisch“/„Critical“), Mutationen m1/m2 rot. Live-Nachweis gegen Staging in /e2e-verify.

## Dialog

### Runde 1
**Adversary:**
Testlauf (benannte Dateien, frontend, node --test): 445 pass, 0 fail (docs/artifacts/fix-3774-orange-pille/test-targeted.txt). Vollsuite lief bis zum 580-s-Timeout ohne ein einziges "not ok" (test-full-frontend.txt, ohne Summenzeile). svelte-check: 31 Fehler, alle in unberuehrten Dateien (compare*, Tests, dialog-content); keiner in trip-detail/cockpitHelpers (svelte-check-errors.txt). Python-Ratsche tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py: 6 FAILED.

Finding:
  ID: F001
  Severity: HIGH
  Category: regression
  Code reference: tests/unit/ein_katalog_ausnahmen.json:38
  Description: Die Ausnahmeliste der Ratsche "Ein Katalog" (ADR-0127) fuehrt weiter "frontend/src/lib/components/trip-detail/StageDetailRow.svelte": FRONTEND_SCHWELLE 1. Die Datei ist geloescht.
  Spec requirement: AC-2 (keine Datei verweist auf StageDetailRow), AC-6 (ohne Ausnahmelisten zu erweitern; Gesamtstand gruen)
  Conflict: test_bestand_entspricht_der_ausnahmeliste meldet "(b) RUECKGANG ... hat 0 Funde, gelistet 1"; 5 weitere Tests der Datei folgen rot. Der Python-Job `test` in CI wird rot. Der Frontend-Test AC-2 sucht nur unter frontend/src und sieht den Eintrag nicht.
  Remediation: Eintrag per `python -m tests.helpers.katalog_verarbeitung_scan --schreibe-ausnahmen` entfernen (Liste verkleinern).

Finding:
  ID: F002
  Severity: MEDIUM
  Category: edge_case
  Code reference: frontend/src/lib/__tests__/risiko_eine_quelle_3774.test.ts:56
  Description: Das Suchmuster VERGLEICH/OBJEKT_ABBILDUNG erfasst nur `risk*` === Stufe und `stufe: <Ton>`. Mutation: `switch(r){case 'orange': return 'bad'}`, ein Wort-Objekt `{orange:'Kritisch',...}`, `rk == 'red'` (Variable nicht "risk"), `['orange','red'].includes(r)` in TripStageRow.svelte eingefuegt: Test bleibt GRUEN (m4, m5, m7, m8). AC-3 nennt ausdruecklich auch das Pillen-Wort.
  Spec requirement: AC-3 — Abbildung auf Pillen-Ton oder Pillen-Wort nur in stageRisk.ts
  Conflict: Wortabbildungen und switch/case umgehen den Waechter; er bewacht nur die haeufigste Schreibweise.
  Remediation: Muster erweitern um `case 'orange'`, Objektwerte mit Woertern (Kritisch/Achten/OK) und Literal-Stufen-Paare ausserhalb stageRisk.ts, oder Stufen-Literale ausser in Typ-Dateien/Whitelist generell zaehlen.

Finding:
  ID: F003
  Severity: LOW
  Category: anti_pattern
  Code reference: frontend/e2e/trip-detail-overview-left.spec.ts:45
  Description: Die E2E-Spec erwartet weiter die TestIDs trip-stage-list / trip-stage-empty der geloeschten StageList (Zeilen 45, 153, 287; Kommentar Zeile 11). Die Komponente war vorher schon nicht mehr eingebunden, die Spec also schon stale; durch die Loeschung ist sie endgueltig tot.
  Spec requirement: AC-2 (keine Datei verweist darauf; Spec zaehlt nur Export, Pruefstand, Anker, Waechter-Liste)
  Conflict: Hinweis auf verwaiste Referenz, nicht blockierend.
  Remediation: Spec/Tests entfernen oder in Nachbefund-Issue.

Confirmation:
  AC: AC-1
  Code reference: frontend/src/routes/_home/cockpitHelpers.ts:95
  Evidence: riskTone und RiskPillTone sind entfernt (stageStripState endet bei Zeile 93, danach weatherSummary). Mutation m9 (riskTone wieder eingefuegt) wird von AC-1- und AC-3-Test rot gemeldet.
  Status: CONFIRMED

Confirmation:
  AC: AC-2 (Dateien)
  Code reference: frontend/src/lib/components/trip-detail/index.ts:1
  Evidence: Export von StageList/StageDetailRow entfernt, Dateien geloescht. Mutation m10 (Export wieder eingefuegt) rot (AC-2-Test, etappen_pille, trip_hub_sprache). Gilt nur fuer frontend/src, siehe F001.
  Status: CONFIRMED

Confirmation:
  AC: AC-3
  Code reference: frontend/src/lib/utils/stageRisk.ts:21
  Evidence: riskToPill ist die einzige Abbildung. Mutationen m3 (`{orange:'warn'}`) und m6 (`x.risk === 'orange'`) in TripStageRow.svelte macht risiko_eine_quelle_3774.test.ts rot. Einschraenkung F002.
  Status: CONFIRMED

Confirmation:
  AC: AC-4
  Code reference: frontend/src/lib/utils/stageRisk.ts:23
  Evidence: m1 (orange-Ton -> bad) und m2 (orange-Label -> rot) machen etappen_pille_vier_stufen_3260.test.ts rot (TripStageRow und StageCardM, DE und EN). m11 (null -> good/OK) ebenfalls rot. Beide Verwender rufen riskToPill (TripStageRow.svelte:17, StageCardM.svelte:70).
  Status: CONFIRMED

Confirmation:
  AC: AC-5
  Code reference: frontend/src/lib/i18n/messages/de/trip.json:52
  Evidence: Entfernt in DE und EN je trip.etappe.hm, .wind, trip.risiko.gering/mittel/hoch; trip.etappe.distanz bleibt. Mutation m13 (verwaister Schluessel nur in DE) wird von katalog_schluessel_haben_verwender, Paritaet und Anker-Test rot. Anker f9KatalogAnker.ts passt.
  Status: CONFIRMED

Confirmation:
  AC: AC-6 (Ratsche Bestandsobergrenze)
  Code reference: frontend/src/lib/__tests__/bausteine_waechter_regeln.ts:704
  Evidence: BESTAND_OBERGRENZE 154 -> 152 bei zwei entfernten BESTAND-Eintraegen (Verschaerfung, keine Ausnahme-Erweiterung). Mutation m12 (zurueck auf 154) rot. Gilt fuer die Frontend-Ratsche; die Python-Ratsche ist rot (F001), daher AC-6 gesamt nicht erfuellt.
  Status: CONFIRMED

Confirmation:
  AC: Output/Side effects (trip_hub_sprache, Golden)
  Code reference: frontend/src/lib/components/trip-detail/__tests__/trip_hub_sprache.test.ts:147
  Evidence: Umgeschriebener Etappen-Test ist schmaler, aber die englischen Kennzahlen (Distance, Ascent, Descent, Max elevation, Segments) sind weiter in Zeile 180 abgedeckt; Pille ueber etappen_pille-Test. Golden-Dateien: nur 5 geloeschte Zeilen je Datei (git diff), reine Loeschung. Datums-Test `Wed 1 Jul` der Etappenzeile entfaellt mit der Komponente (TripStageRow zeigt kein Datum).
  Status: CONFIRMED

### Runde 2
**Adversary:** Gegenpruefung der Vollstaendigkeit: Grep nach StageList|StageDetailRow|riskTone ausserhalb 3774-Test: nur StagePill.svelte (eigene lokale Variable riskTone fuer high/med/low, laut Spec ausgenommen), e2e-Spec (F003), Python-Ausnahmeliste (F001), archivierte Docs. Mutations-Rueckspielung: alle Mutationen per Sicherungskopie zurueckgespielt; `git diff HEAD` vor und nach identisch (cmp). Zwei Rueckspiel-Pannen im Script (index.ts, trip.json ohne Sicherung) manuell per Gegen-String-Ersetzung beziehungsweise Kopie behoben und per Diff verifiziert. AC-7 ist /e2e-verify vorbehalten. Verdict: BROKEN wegen F001.
**Implementierer:** Fix-Loop 1 hat F001 bis F003 adressiert (Ausnahmeliste, erweiterter Waechter, E2E-Specs).

### Runde 3
**Adversary:** Nachpruefung Fix-Loop 1. Python-Ratsche tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py: 35 Punkte, alle gruen (adversary2-pytest.txt). Frontend node --test, 8 benannte Dateien (3774, etappen_pille, deadTripOverviewComponentsRemoved, Katalog-Verwender, Paritaet, bausteine_waechter, _wirkort, trip_hub_sprache): 469 tests, 469 pass, 0 fail (adversary2-node.txt). svelte-check: 31 Fehler, unveraendert gegenueber Runde 1, keiner in trip-detail, cockpitHelpers oder _home (adversary2-svelte-check.txt).

Confirmation:
  AC: F001 behoben
  Code reference: tests/unit/ein_katalog_ausnahmen.json:36
  Evidence: Eintrag StageDetailRow.svelte entfernt, hoechststand 381 -> 380; HOECHSTSTAND im Test ebenfalls 380 (test_ein_katalog_eine_verarbeitung_ratsche.py:39). Liste verkleinert, nicht erweitert. Ratsche gruen.
  Status: CONFIRMED

Confirmation:
  AC: F003 behoben
  Code reference: frontend/e2e/trip-detail-overview-left.spec.ts:46
  Evidence: grep trip-stage-list und trip-stage-empty in frontend/e2e und frontend/src: 0 Treffer. Die Spec prueft jetzt TripStageRow ueber trip-stage-row-<index> (TripStageRow.svelte:37 vergibt genau diese TestID). Die auf die Karten bezogenen ACs (8, 9, 10, 18) sind entfernt, der Kommentar in issue-302-trip-detail-redesign.spec.ts:126 aktualisiert. Hinweis: E2E-Lauf selbst gehoert zu /e2e-verify.
  Status: CONFIRMED

Confirmation:
  AC: AC-1
  Code reference: frontend/src/routes/_home/cockpitHelpers.ts:88
  Evidence: grep riskTone/RiskPillTone in cockpitHelpers.ts: 0 Treffer; stageStripState (Zeile 88) und weatherSummary (Zeile 96) bestehen weiter.
  Status: CONFIRMED

Confirmation:
  AC: AC-2
  Code reference: frontend/src/lib/components/trip-detail/index.ts:1
  Evidence: index.ts exportiert nur TripTabs, WaypointsPanel, FullProfile, SavePresetDialog, DetailCard. Grep StageList/StageDetailRow ausserhalb docs/.claude/node_modules: nur der AC-2-Test selbst und ein Kommentar in der Python-Ratsche (HOECHSTSTAND-Zeile 39).
  Status: CONFIRMED

Confirmation:
  AC: AC-6
  Code reference: tests/unit/ein_katalog_ausnahmen.json:213
  Evidence: Frontend-Suite der benannten Dateien 469/469 gruen, Python-Ratsche gruen, svelte-check ohne neue Fehler; Ausnahmelisten nur verkleinert (381 -> 380, BESTAND_OBERGRENZE 154 -> 152). Vollsuite-Lauf der Runde 1 lief ohne ein einziges not ok.
  Status: CONFIRMED

### Runde 4
**Adversary:** F002 per Mutation nachgeprueft. Sicherungskopien in /tmp/claude-1000/s/882715753818/scratchpad/ (TripStageRow.bak, StageCardM.bak). Je Mutation eine Zeile per String-Einfuegung in TripStageRow.svelte und StageCardM.svelte, Zielsuite risiko_eine_quelle_3774.test.ts (Normalstand 19 pass, 0 fail). Ergebnis (adversary2-mutationen.txt): alle 10 Mutationen ROT (18 pass, 1 fail): switch/case 'orange', Wort-Objekt {orange:'Kritisch',...}, `rk == 'red'`, `['orange','red'].includes(r)`, Vergleich mit Template-Literal. Rueckspielung per Kopie, cmp identisch, `git diff HEAD | sha256sum` vor und nach den Mutationen identisch (d27f000e...86b). Falschpositive: Normalstand ueber alle Quelldateien gruen; Gegenproben im Test fuer Ternaer, Typ-Union, Kommentar, CSS und `{tone:'orange'}` gruen. Die sechs Fremd-Ampel-Dateien (Wetter-Ampel) sind nur ausgenommen, solange sie weder Risk noch Risiko noch Pill erwaehnen; Gegenprobe belegt das. Frueherer Befund F002 ist damit behoben (Code reference: frontend/src/lib/__tests__/risiko_eine_quelle_3774.test.ts:53).

Confirmation:
  AC: AC-3
  Code reference: frontend/src/lib/__tests__/risiko_eine_quelle_3774.test.ts:143
  Evidence: Waechter erkennt Vergleich, case, Objektschluessel und Stufen-Array unabhaengig vom Variablennamen; 10 Umgehungs-Gegenproben plus 10 Mutationen in den echten Verwendern rot. riskToPill (stageRisk.ts:21) bleibt die einzige Abbildung.
  Status: CONFIRMED

Confirmation:
  AC: AC-4 und AC-5
  Code reference: frontend/src/lib/components/trip-detail/TripStageRow.svelte:17
  Evidence: etappen_pille_vier_stufen_3260 und Katalog-Tests in den 469 gruenen Tests; Verhalten und Kataloge unveraendert gegenueber Runde 1.
  Status: CONFIRMED

AC-7 (Staging, orange in DE "Kritisch" / EN "Critical"): offen, /e2e-verify vorbehalten.

## Herkunft der Vorbedingungen

Entfällt: Im Projekt ist `precondition_origins.default_lang` nicht gesetzt; die Spec nennt keine Vorbedingung mit externer Herkunft (reines Entfernen toter Komponenten).

## Verdict
**VERIFIED** (Fix-Loop 1). F001 (HIGH), F002 (MEDIUM) und F003 (LOW) sind behoben und belegt. Keine neuen Findings. AC-1 bis AC-6 belegt, AC-7 (Staging) bleibt /e2e-verify vorbehalten. Arbeitsbaum nach den Mutationen unveraendert (git diff HEAD Hash identisch).

## Geprüfte Dateien

- sha256:92ab721a65eb2d29091622ebdb311ac2d10e654f2658b821c3c3bacd83cf032c  frontend/e2e/trip-detail-overview-left.spec.ts
- sha256:a0693c3835d1c54700c498495ebb24f5ae0cd4448fd073f764e924ee0fa727e8  frontend/src/lib/__tests__/bausteine_waechter_regeln.ts
- sha256:ede3a3279759d51c7dc28b343d4a9b1ee9ddf5d258f35be5b62b256dce947156  frontend/src/lib/__tests__/risiko_eine_quelle_3774.test.ts
- sha256:ce90bf526c226059fb89b1f4d70d246367c57cf1cc37c1ef1b3b35148c0672b2  frontend/src/lib/components/trip-detail/TripStageRow.svelte
- sha256:4338401071a31e19bf14f41bd567d2ffba3693981037fdcda3761bf85ceba441  frontend/src/lib/components/trip-detail/__tests__/trip_hub_sprache.test.ts
- sha256:7b12da0e5cebee4ae679441659d8a677285746ea152feb805bf57e5d052ac212  frontend/src/lib/components/trip-detail/index.ts
- sha256:93ec6056bdafd4422563e5fdff5a7d88fb5e1bcf0f8a1cb44390ff19f8f3250a  frontend/src/lib/i18n/messages/de/trip.json
- sha256:62a9a42bbafea98e24c9eb7c9d8cc56c6a42b806ca50d23e4f423f2d63d1672e  frontend/src/lib/utils/stageRisk.ts
- sha256:1223c02c68ee74d48eabbf8aa62de696425d882b5b0d3f73bc1dfd43d13c6e37  frontend/src/routes/_home/cockpitHelpers.ts
- sha256:2fb325d251422379b4f51a6c843e2ef897835992db46d4b8d45bf85c3effb4b8  tests/unit/ein_katalog_ausnahmen.json

## Prüfbasis

- base: 7c02ee8cd0bf27bec46b75b29c5415f014675eea
- blob:33959ea277ee67544b9944600c39d55875af116d  frontend/e2e/trip-detail-overview-left.spec.ts
- blob:d1335559a61de16d725ecfe03f7dd6d846513d07  frontend/src/lib/__tests__/bausteine_waechter_regeln.ts
- blob:50fba0e70da5d546c217fbd442ab482bc8319d4d  frontend/src/lib/__tests__/risiko_eine_quelle_3774.test.ts
- blob:54dba63f681170387a58b78e14b0ea6a6dd8f73c  frontend/src/lib/components/trip-detail/TripStageRow.svelte
- blob:86f77c1509f9e6ea0972306bfd2b40760012d2d1  frontend/src/lib/components/trip-detail/__tests__/trip_hub_sprache.test.ts
- blob:a7370d7f396cd62228330eb14fc3870332270e36  frontend/src/lib/components/trip-detail/index.ts
- blob:8a5e39b304e718c8bbf5631595d156bafedfc1c1  frontend/src/lib/i18n/messages/de/trip.json
- blob:a9451ef5d0a952c6f0b9bb7cf7e1c415360ce457  frontend/src/lib/utils/stageRisk.ts
- blob:dc08d54024037f8167761110e6d357069975819d  frontend/src/routes/_home/cockpitHelpers.ts
- blob:067e0697f3516f9b51338c54c36ee62c2a51e319  tests/unit/ein_katalog_ausnahmen.json
- fp:6f31fe03262ef61b4c5d7fcd4fc3ea28ab697b419a17cab9142c94ca49896a4d  frontend/e2e/trip-detail-overview-left.spec.ts
- fp:69da75390528de5e2a1d86c7c91e5544edc37bf62b3b6c7468853989b586cb60  frontend/src/lib/__tests__/bausteine_waechter_regeln.ts
- fp:7c79d037e21a845f4b818aae1eb03aeb1e6aee70991aa7c1fea9abf03715e10f  frontend/src/lib/__tests__/risiko_eine_quelle_3774.test.ts
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  frontend/src/lib/components/trip-detail/TripStageRow.svelte
- fp:473056126c76cbfa30d5bd06b8d08fe8bbe9ce530702a1ec2ca518fb2a96c305  frontend/src/lib/components/trip-detail/__tests__/trip_hub_sprache.test.ts
- fp:a3c10d16d334f377a7904758c1cae8d04291b6baf6035d96fecbc895c3e3d3f0  frontend/src/lib/components/trip-detail/index.ts
- fp:c5ebee89c47996b7923a9f5714470c67e9ce54a146a5303aa9747c1730631012  frontend/src/lib/i18n/messages/de/trip.json
- fp:e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855  frontend/src/lib/utils/stageRisk.ts
- fp:ddc73f41b2d4b2d7de872628d8ab6dfe3d71eb90fedab6f39ed0d5d43c5a75fb  frontend/src/routes/_home/cockpitHelpers.ts
- fp:70d41f620f5bdb372a3ff738f98ace04b3cde763ac66ca1c2a1f3302a49c7c4c  tests/unit/ein_katalog_ausnahmen.json
