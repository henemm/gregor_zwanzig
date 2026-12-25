# Adversary Dialog — wertebereiche-speicherung-entfernen
Spec: docs/specs/modules/rework_3741_wertebereiche_speicherung_entfernen.md
Datum: 2026-12-25 (Nachpruefung Commits 5341ffeb1, 5738e7b2e gegen Basis a3b31a899)

## Checkliste
- [x] **AC-1:** exportierte Namen genau die zwei lebenden (PROVEN)
- [x] **AC-2:** kein Treffer der 10 Namen ausser Kommentaren/Loesch-Nachweis (PROVEN)
- [x] **AC-3:** 7 Testdateien weg, Pruefstaende bereinigt (PROVEN)
- [x] **AC-4:** Guard-Tests unveraendert gruen (PROVEN)
- [x] **AC-5:** lebender Speicherweg unveraendert gruen (PROVEN)
- [x] **AC-6:** Ratsche/Endbilanz/Zaehlstellen stimmen, ABER Doku-Beleg-Tabelle rework_3020_testtabelle.md zitiert die umbenannten Testtitel (PROVEN in Runde 3)
- [x] **AC-7:** Stichproben der Streichungen durch lebende Tests gedeckt (PROVEN; zwei Nicht-Spec-Dateien siehe Runde 2)
- [x] **AC-8:** Frontend-Volllauf 12330 Tests, 1 rot (DISPROVEN, F001); svelte-check ohne neue Fehler; Lint/Build nicht vorhanden bzw. nicht gelaufen
- [ ] **AC-9 (nachgelagert):** Staging entfaellt in dieser Pruefung — NACHGELAGERT (lokaler Browser-Beleg 3348d5f28; Staging-Nachweis nach Deploy)

## Dialog

### Runde 1
**Adversary:** Volllauf `npm test` im Frontend (12330 Tests): pass 12326, fail 1, skipped 2 (beide Skips vorbestehend, `# SKIP` mit #228/#439). Rot: `rework_3020_rueckbau_waechter.test.ts` AC-6 (R1) `jeder_beleg_ist_testdatei_mit_testname`. Ursache: der Commit 5341ffeb1 hat drei Testtitel umbenannt (ac2_endbilanz_deckt_alle_47_ab: "genau 2 Eintraege ..." -> "genau 1 Eintrag ...", "HERKUNFT 1, Summe 2" -> "HERKUNFT 0, Summe 1"; endbilanz_summenzeile_stimmt: "(HERKUNFT 1 seit #3389)" -> "(HERKUNFT 0 seit #3741)", "nennt 1 HERKUNFT" -> "nennt 0 HERKUNFT"), die Belegtabelle docs/specs/modules/rework_3020_testtabelle.md (Beleg `pfad::Testname`, E017/E018/E023/E024) zitiert aber die alten Titel. Die Tabelle steht nicht in der Spec-Dateiliste, und das gezielte Testset des Implementierers (green-targeted.txt) enthielt rework_3020_rueckbau_waechter nicht. Zeilen in der Tabelle:
127:| `E017` | beleg | Umbenannt, gleiche Prüfung mit neuer Zahl (2 statt 24; #3
128:| `E018` | beleg | Umbenannt, gleiche Prüfung mit neuen Zahlen (1/0/1; #3385
133:| `E023` | beleg | Umbenannt, gleiche Prüfung mit neuer Zahl (HERKUNFT 1; #3
134:| `E024` | beleg | Umbenannt, gleiche Prüfung mit neuer Zahl (HERKUNFT 1; #3
Auf der Basis war der Waechter gruen (Titel stimmten), die Regression stammt aus dem Rueckbau. Importscan nach den 10 Namen ueber frontend/src, frontend/e2e, docs/reference: nur Kommentare und der Loesch-Nachweis-Block (trip_pfad_altfeld_loeschnachweis_3297.test.ts:835-844), im Modul selbst null Treffer (frontend/src/lib/components/shared/wetter-tab/wertebereicheVergleichSpeicherung.ts:22 und :32 sind die einzigen zwei Exporte). Alte Specs unter docs/specs/modules nennen Namen historisch, ohne Testbindung. Waisen: merkeNutzlast, waehleEigenfelder, buildComparePresetSavePayload, materializeActiveMetricKeys haben weiter Produktionsnutzer (alarmeVergleichSpeicherung.ts, tripSpeicherung.ts, anlegeVorbelegung.ts, CompareTabs.svelte). `buildComparePool` hat keinen Produktionsnutzer, war aber schon auf der Basis tot (Vergleich per git archive), keine neue Waise. waisen_waechter im 34-Dateien-Lauf gruen.
**Implementierer:** (nicht anwesend; Commit-Message behauptet gruene Ratschen und Zaehlstellen, deckt die Beleg-Tabelle nicht ab.)

### Runde 2
**Adversary:** (a) Nicht in der Spec genannte Dateien: compare_reiter_nutzlast_nur_eigene_felder.test.ts strich 2 Korridor-Leerungs-Faelle und die Wertebereiche-Seite der Waechter. Pruefung: im Produktionscode schreibt kein lebender Speicherer corridors/ideal_ranges (grep in frontend/src ohne Tests: nur corridorEditorState.ts/anlegeVorbelegung.ts Builder fuer Anlegen, wetterTabSpeicherung.ts sendet display_config nur ampel + active_metrics, f003_vergleich_speicherer_hub_schlange.test.ts:183-189 prueft genau das). Die Streichung der Korridor-Leerung ist daher begruendet; das active_metrics-Live-Argument wird vom umgestellten AC-3-Fall belegt (Test lief gruen). compare_retry_fehlerpfade_kein_verlust: F101 auf Alarme, F501 auf lebenden Zustellungs-Speicherer umgestellt, nichts ersatzlos gestrichen. (b) svelte-check: Kopie der Basis per git archive nach Scratchpad, beide Laeufe mit Maschinenausgabe: HEAD 27 Fehler; Basis-Kopie 44 (die 17 Mehr-Fehler nur in elementliste_abgleich*-Tests, weil dort ../scripts im Archiv fehlt; Artefakt der Kopie). Menge der HEAD-Fehler ist Teilmenge der Basis-Fehler (0 neue). (c) Mutationsprobe per String-Ersetzung mit externer Sicherung im Scratchpad: Mutation 1: Export flushPendingCorridorSave wieder angefuegt -> Loesch-Nachweis rot (2 fail); Mutation 2: await saveController.flush() entfernt in frontend/src/lib/components/shared/wetter-tab/wertebereicheVergleichSpeicherung.ts:39 -> 3 fail (Guard-Tests rot). Zurueckgesetzt: cmp identisch, git diff fuer die Datei leer, git status nur .claude/gate-events.jsonl (unversioniert, schon vorher). (d) Gezielter Lauf 34 Dateien (AC-4/5/6-Tests, Wächter, geänderte Tests): 451 Tests, 450 pass, 1 fail (nur F001). (e) Lint: kein Lint-Skript in frontend/package.json; Build nicht gelaufen (Hinweis, kein Befund).
**Implementierer:** (nicht anwesend)

## Confirmations
- AC: AC-1 | Code reference: frontend/src/lib/components/shared/wetter-tab/wertebereicheVergleichSpeicherung.ts:22 | Evidence: einzige Exporte Zeile 22 (SELBST_SPEICHERNDE_VERGLEICH_REITER) und Zeile 32 (sichereSelbstSpeichererVorReiterwechsel); Datei 40 Zeilen; Loesch-Nachweis gruen, Mutation 1 rot. Status: CONFIRMED
- AC: AC-4 | Code reference: frontend/src/lib/components/shared/wetter-tab/wertebereicheVergleichSpeicherung.ts:39 | Evidence: await saveController.flush() unveraendert; Mutation 2 macht vergleich_flush_guard_neue_kennungen und alarme_vergleich_flush_beim_reiterwechsel rot. Status: CONFIRMED
- AC: AC-2, AC-3, AC-5, AC-7 | Code reference: frontend/src/lib/components/shared/wetter-tab/wertebereicheVergleichSpeicherung.ts:11 | Evidence: Importscan, 7 Dateien weg (git diff --stat), lebender Weg gruen im 34-Dateien-Lauf. Status: CONFIRMED

## Structured Findings
Finding:
  ID: F001
  Severity: HIGH
  Category: regression
  Code reference: frontend/src/lib/components/shared/wetter-tab/wertebereicheVergleichSpeicherung.ts:1
  Description: Der Rueckbau hat Testtitel in ac2_endbilanz_deckt_alle_47_ab.test.ts und endbilanz_summenzeile_stimmt.test.ts umbenannt; docs/specs/modules/rework_3020_testtabelle.md belegt E017/E018/E023/E024 mit den alten Titeln, rework_3020_rueckbau_waechter.test.ts (AC-6 R1, jeder_beleg_ist_testdatei_mit_testname) ist rot.
  Spec requirement: AC-8 — Frontend-Testlauf nach dem Rueckbau grün; AC-6 — Zaehlstellen/Doku stimmen ueberein
  Conflict: Volllauf npm test: 12330 Tests, 1 fail. Auf der Basis gruen.
  Remediation: Die vier Belege in docs/specs/modules/rework_3020_testtabelle.md auf die neuen Titel umstellen (oder die Titel zurueckbenennen), danach npm test komplett laufen lassen; die Spec-Dateiliste um die Testtabelle ergaenzen.

### Runde 3
**Adversary:** Nachpruefung nach Fix-Commit 348bd1424. (1) `npm test` in frontend/ gesamt: fail 0, cancelled 0, skipped 2 (vorbestehend), todo 1 (pill_toene_kontrast, als todo markiert, kein Fehler). Waechter rework_3020_rueckbau_waechter einzeln: ℹ tests 37 ℹ pass 37 ℹ fail 0 ℹ skipped 0. (2) Verweisscan nach den geaenderten Testtiteln und den 7 geloeschten Testdateien ueber docs, frontend/src, frontend/e2e, tests, scripts: Treffer nur in historischen Specs/Kontexten (Dateinamen ohne Testbindung), im Loesch-Nachweis (trip_pfad_altfeld_loeschnachweis_3297.test.ts) und zufaellige Textgleichheit in zwei Python-Tests (tests/tdd, unbeteiligt). Keine weitere Beleg-Tabelle zitiert alte Titel; der Volllauf bestaetigt es. (3) AC-1 bis AC-8 gegen HEAD: Modul unveraendert seit Runde 2 (git diff 5738e7b2e..HEAD beruehrt nur docs/specs/modules/rework_3020_testtabelle.md), alle ACs weiter belegt, AC-6 und AC-8 jetzt PROVEN. (4) Diff 5738e7b2e..HEAD: genau eine Datei, 4 Zeilen (E017/E018/E023/E024), neue Titel stimmen mit den Testtiteln aus 5341ffeb1 ueberein, keine unerwuenschte Aenderung. Git status: nur .claude/gate-events.jsonl (unversioniert). Keine eigenen Hintergrundlaeufe gestartet.
**Implementierer:** (nicht anwesend)

## Confirmations (Runde 3)
- AC: AC-6, AC-8 | Code reference: frontend/src/lib/components/shared/wetter-tab/wertebereicheVergleichSpeicherung.ts:22 | Evidence: Volllauf fail 0, Waechter gruen, Testtabelle E017/E018/E023/E024 auf neue Titel; Modul unveraendert. Status: CONFIRMED

## Verdict (Runde 3)
VERIFIED. F001 behoben. Python-Gate nicht von mir gestartet (Orchestrator).

### Runde 4
**Adversary:** Delta seit Runde 3: Commit b4663c688 (compareMetricOrder.ts samt Tests, Ausnahme und Ratsche entfernt) und Rebase auf origin/main. (1) Verweisscan nach compareMetricOrder/materializeActiveMetricKeys/toggleCompareMetricKeyFromState/materializeOutlookMetricKeys in frontend/src, tests: Treffer nur (a) Kommentar in compareHubHydration.ts:121, (b) Kommentar in compareDefaultOrder.ts (im Commit bereinigt), (c) Daten-Tabelle rework_3020_rote_liste.ts E020-E022 (eingefrorene historische Liste, Wächter rework_3020_rueckbau_waechter einzeln: tests 37, pass 37, fail 0), (d) Text in der Ratsche-Konstante HOECHSTSTAND. Kein Import, kein Aufruf im App-Code oder in Tests. docs/context nur historisch. (2) Ein-Katalog-Ratsche: ein_katalog_ausnahmen.json Eintrag compareMetricOrder.ts entfernt, hoechststand 363 -> 362; HOECHSTSTAND im Test 362 mit Begruendung; pytest test_ein_katalog_eine_verarbeitung_ratsche.py: alle gruen (35 Punkte, keine Fehler). (3) Mutation (String-Ersetzung, Kopie ausserhalb des Repos gesichert, danach zurueckkopiert): hoechststand in der JSON auf 363 zurueck -> 4 Tests rot (test_erhoehte_anzahl_in_der_liste_macht_rot u. a.); Wiederherstellung verifiziert (git status tests/ sauber). (4) Gezielte Frontend-Tests compareDefaultOrder2989, trip_pfad_altfeld_loeschnachweis_3297, fix_3061_hub_hydrierer: tests 9, pass 9, fail 0. Frontend-Volllauf (12365) und qa_gate (32508) vom Orchestrator belegt, nicht wiederholt. Keine Hintergrundlaeufe gestartet.
**Implementierer:** (nicht anwesend)

## Confirmations (Runde 4)
- AC: AC-2, AC-3, AC-4, AC-6 | Code reference: frontend/src/lib/components/shared/wetter-tab/compareDefaultOrder.ts:5 | Evidence: kein Aufrufer der entfernten Namen, Kommentar bereinigt, Wächter 37/37, gezielte Tests 9/9. Status: CONFIRMED
- AC: AC-6 | Code reference: tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py:39 | Evidence: HOECHSTSTAND 362 deckt sich mit JSON hoechststand 362; Mutation auf 363 rot. Status: CONFIRMED
- AC: AC-9 | Evidence: nachgelagert (lokaler Browser-Beleg 3348d5f28; Staging nach Deploy). Status: NACHGELAGERT

## Herkunft der Vorbedingungen

kein Sprachprofil konfiguriert (`precondition_origins.default_lang`). Rueckbau ohne neue Schreibstellen; im Produktionscode wurden nur Exporte und eine Datei entfernt, keine Felder geschrieben.

## Verdict
**VERIFIED**
Runde 4: Delta b4663c688 plus Rebase ohne Befund. Frueher F001 (Runde 1) behoben. Gezielte Tests gruen, Mutation gefangen. AC-9 nachgelagert (Staging nach Deploy).

## Geprüfte Dateien

- sha256:70012e8a89d166a32162662ee79b724c468e197171e80ec58fd01b84a79ce3a5  frontend/src/lib/components/shared/wetter-tab/wertebereicheVergleichSpeicherung.ts

## Prüfbasis

- base: e3d6c8cb4734afeab6754884812c7be45933022e
- blob:42950027fd2a33acff387dbc7d7bef26eb0e5d5f  frontend/src/lib/components/shared/wetter-tab/wertebereicheVergleichSpeicherung.ts
- fp:a60dae5bd55351ce75c1a1630fe21cbc639f04b18e616ceb8fd8c8a4d7f36cac  frontend/src/lib/components/shared/wetter-tab/wertebereicheVergleichSpeicherung.ts
