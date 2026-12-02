---
entity_id: fix_3672_versandzeit_ci_positivliste
type: bugfix
created: 2026-12-02
updated: 2026-12-02
status: draft
version: "1.0"
workflow: fix-3672-versandzeit-ci
tags: [e2e, ci, positivliste, versandzeit]
---

# E2E versandzeit-stundenwahl in die CI-Positivliste aufnehmen (#3672)

## Approval

- [ ] Approved

## Purpose

Die vier Fälle der Versandzeit-Spec (Versandzeit hält nach Neuladen, 05:30 bleibt 05:30, 05:50 wird abgewiesen) laufen bisher nur in `/e2e-verify`, nicht in der CI. Grund: AC-4 der Spec nutzt eine feste Pause (`waitForTimeout(600)`), die Filter A der E2E-Ratsche ausschließt. Die Spec wird pausenfrei gemacht und auf die Positivliste gesetzt, damit jeder PR diesen Nutzerschutz mitprüft.

## Source

- **File:** `frontend/e2e/versandzeit-stundenwahl.spec.ts` (AC-4, Zeilen 112-127)
- **Identifier:** Test AC-4 (GPX-Upload-Schleife), Ersatz durch `tripGpxHochladen(page, true)` aus `frontend/e2e/helpers.ts:1229`

> **Schicht-Hinweis:** Reine Testinfrastruktur (Playwright-Spec, CI-Konfiguration, Kern-Test). Kein Produktcode in Frontend, Go-API oder Python-Core.
>
> **Querschnitts-Prüfpunkte:** Trip/Ortsvergleich-Teilung nicht betroffen (keine neue Komponente). Mandantentrennung nicht betroffen (der Seed läuft über die API mit dem E2E-Nutzer, es werden keine Nutzerdaten systemseitig bewegt). Kanäle nicht betroffen (kein Briefing- oder Alarm-Inhalt).

## Estimated Scope

- **LoC:** ca. +60/-15 (davon ca. 45 Test mit Begründungen, ca. 15 Spec/Liste/CI)
- **Files:** 5 (davon 1 neue Testdatei)
- **Effort:** low

## Scope

| Datei | Änderung | Inhalt |
|---|---|---|
| `frontend/e2e/versandzeit-stundenwahl.spec.ts` | MODIFY | AC-4: Schleife mit `waitForTimeout(600)` und `.catch(() => null)` durch `tripGpxHochladen(page, true)` ersetzen; ungenutzter `path`-Import entfällt |
| `.github/ci_e2e_specs.txt` | MODIFY | Aufnahme-Kommentarblock (Filter A/B/C, Fallzahl 4) und Eintrag `e2e/versandzeit-stundenwahl.spec.ts` |
| `.github/workflows/ci.yml` | MODIFY | `E2E_MIN_SPECS` 87 auf 88, `E2E_MIN_EXECUTED_HAUPT` 779 auf 783, jeweils mit angehängter Herleitung |
| `tests/unit/test_e2e_versandzeit_positivliste.py` | CREATE | Kern-Test: Datei gelistet und Filter A sauber (RED-Nachweis) |
| `tests/unit/test_2243_playwright_loeschscheibe.py` | MODIFY | Pins der Positivlisten-Ratsche 87->88 / 779->783 nachziehen |

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `tripGpxHochladen` (`frontend/e2e/helpers.ts:1229`) | helper | Pausenfreier GPX-Upload: wartet auf `/api/gpx/parse` ohne `catch` und prüft per `toHaveCount`, dass die Datei-Eingabe verschwindet |
| `frontend/e2e/fixtures/test-trip.gpx` | fixture | Von `tripGpxHochladen` genutzte GPX-Datei (`ANLEGE_GPX`) |
| `tippeDatum`, `tippeUhrzeit`, `s3b2795-zustellung.helpers` | helper | Bestehende Bedienhilfen der Spec, unverändert |
| `.github/ci_e2e_specs.txt` | config | Positivliste, die der CI-Job `e2e` ausführt |
| `.github/workflows/ci.yml` | config | Ratschen-Schwellen `E2E_MIN_SPECS`, `E2E_MIN_EXECUTED_HAUPT` |
| `tests/unit/test_e2e_positivliste_ratschen_bindung.py` | test | Bestehender Kern-Test (Schwelle == Listenlänge), muss grün bleiben |

## Implementation Details

1. AC-4 verwendet `tripGpxHochladen(page, true)` statt der lokalen Schleife (Muster wie in `begriff-erklaerung.spec.ts:132-140` und `kontrast-trip-vergleich.spec.ts:254-261`). Der Helper wartet auf die Parse-Antwort und prüft den Zustand (Datei-Eingabe der Etappe verschwindet aus dem DOM). Das frühere `.catch(() => null)` verschluckte ein Ausbleiben der Antwort; der Helper scheitert nun laut.
2. Fallzahl vor dem Setzen der Schwelle messen: `npx playwright test --list --project=tests e2e/versandzeit-stundenwahl.spec.ts` (erwartet 4). Die Schwellen werden erst danach gesetzt.
3. Aufnahme-Kommentarblock in `ci_e2e_specs.txt` nach dem Muster der letzten Aufnahme (#2916, Block am Listenende), `ci.yml`-Zahlen mit Herleitung im Kommentar.
4. Filter A per Kern-Test, Filter B per `--repeat-each=3` im lokalen isolierten Stack. Den Zielverbund (Gesamtlauf in der CI) misst der CI-Hauptlauf des PR.
5. Reihenfolge: Playwright läuft mit `workers: 1`, ohne `fullyParallel`; AC-1 bis AC-3 der Datei laufen in Dateireihenfolge, AC-3 toleriert jede gültige Rasterzeit als Ausgangswert.

Der neue Kern-Test (`tests/unit/test_e2e_versandzeit_positivliste.py`) liegt neben `test_e2e_positivliste_ratschen_bindung.py`, weil dieses die Bindung Schwelle/Liste schon prüft; ein Test auf Dateiinhalt der Spec gehört fachlich nicht dorthin. Pfade werden relativ zur Testdatei aufgelöst (Pfadregel #1409). Der Test prüft: (a) Eintrag steht in `ci_e2e_specs.txt`, (b) die Spec enthält weder `waitForTimeout`, `test.skip`, `test.fixme` noch `describe.skip` (Filter A).

**Testart-Begründung (Marker `# doc-compliance-test`):** Die Zusicherung "läuft in der CI" ist keine Laufzeiteigenschaft, die ein Verhaltenstest abbilden könnte. Der CI-Job liest genau die Textdatei `ci_e2e_specs.txt` und wendet Filter A auf genau den Quelltext der Spec an. Der Dateiinhalt ist also selbst die Zusicherung, nicht ihr Stellvertreter. Der Test trägt den Marker und ist weder Mock noch Netz. Das Verhalten (Versandzeit hält, 05:50 wird abgewiesen) wird von der Playwright-Spec selbst geprüft (AC-4).

## Expected Behavior

- **Input:** PR mit geänderter Spec, Positivliste und Schwellen.
- **Output:** Der CI-Job `e2e` führt `versandzeit-stundenwahl.spec.ts` mit 4 Fällen aus; Schwellen entsprechen Listenlänge (88) und erwarteter Fallzahl (783).
- **Side effects:** Der CI-Hauptlauf wird um die 4 Fälle länger. Kein Produktcode, keine Daten, keine Gate-Konfiguration geändert.

## Test Plan

### Automated Tests (TDD RED)

- [ ] Test 1 (`# doc-compliance-test`): GIVEN die Positivliste im Worktree-Stand / WHEN gelesen / THEN steht `e2e/versandzeit-stundenwahl.spec.ts` darin. Heute rot.
- [ ] Test 2 (`# doc-compliance-test`): GIVEN der Spec-Quelltext / WHEN auf Filter A geprüft / THEN kein `waitForTimeout`, `test.skip`, `test.fixme`, `describe.skip`. Heute rot (`waitForTimeout(600)`).
- [ ] Test 3: Bestehender `test_echte_ci_yml_und_positivliste_sind_exakt_gebunden` bleibt grün (E2E_MIN_SPECS == 88).
- [ ] Test 4 (Playwright, Filter B): alle 4 Fälle der Spec 3x hintereinander grün (`--repeat-each=3`) im lokalen isolierten Stack.

## Acceptance Criteria

- **AC-1:** Given das Anlege-Formular mit hochgeladener GPX-Datei in AC-4 der Versandzeit-Spec / When die Datei gewählt wird / Then wartet der Test auf die Parse-Antwort und darauf, dass die Datei-Eingabe der Etappe verschwindet, ohne feste Pause und ohne verschluckten Fehler.
  - Test: Playwright AC-4 nutzt `tripGpxHochladen`; bleibt die Parse-Antwort aus, scheitert der Test mit Fehler statt stillem Weiterlaufen.

- **AC-2:** Given die CI-Positivliste und die Versandzeit-Spec / When die CI die Liste liest und Filter A anwendet / Then steht die Datei mit Aufnahme-Kommentar (Filter A/B/C, Fallzahl) auf der Liste und enthält kein `waitForTimeout`, `test.skip`, `test.fixme` oder `describe.skip`.
  - Test: Kern-Test `test_e2e_versandzeit_positivliste.py` (Marker `# doc-compliance-test`, Dateiinhalt ist hier die Zusicherung, weil die CI genau diese Liste liest); vor der Änderung rot, danach grün.

- **AC-3:** Given die Positivliste mit 88 Einträgen und der gemessenen Fallzahl 4 / When die Ratschen-Schwellen in `ci.yml` geprüft werden / Then entspricht `E2E_MIN_SPECS` der Listenlänge (88) und `E2E_MIN_EXECUTED_HAUPT` ist von 779 um die gemessene Fallzahl auf 783 erhöht, mit angehängter Herleitung.
  - Test: Bestehender Kern-Test `test_echte_ci_yml_und_positivliste_sind_exakt_gebunden` grün; Fallzahl per `playwright test --list --project=tests` vorab gemessen.

- **AC-4:** Given der lokale isolierte Stack / When alle 4 Fälle der Datei dreimal hintereinander laufen (`--repeat-each=3`) / Then sind alle Durchläufe grün, und der Nutzerschutz bleibt unverändert geprüft: Versandzeit hält nach Neuladen, 05:30 bleibt 05:30, 05:50 wird abgewiesen.
  - Test: Playwright `versandzeit-stundenwahl.spec.ts` mit `--repeat-each=3` gegen den isolierten Stack (Filter B); die Prüfungen der Fälle AC-1 bis AC-3 der Spec werden nicht abgeschwächt.

## Definition of Done

- [ ] Spec freigegeben; neuer Kern-Test rot vor, grün nach der Änderung; Ratschen-Bindungstest grün
- [ ] Filter A sauber (grep), Filter B 3x grün im lokalen isolierten Stack (`--repeat-each=3`)
- [ ] PR mit allen 6 CI-Checks grün (der `e2e`-Hauptlauf bestätigt `E2E_MIN_EXECUTED_HAUPT` exakt)
- [ ] Merge, Deploy, Selftest; Issue #3672 geschlossen

## Known Limitations

- Filter B misst lokal 3 Wiederholungen; den Zielverbund (alle Specs zusammen) misst erst der CI-Hauptlauf des PR.
- `issue-776-metrics-toggle.spec.ts` enthält dasselbe `waitForTimeout`-Muster, ist aber nicht gelistet und liegt außerhalb dieses Tickets.
- Ein flackernder Fall würde den `e2e`-Check für alle PRs rot machen; deshalb ist Filter B vor der Aufnahme Pflicht.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Es wird nur ein bestehender Prozess angewandt (Aufnahme in die Positivliste nach den Filtern A/B/C, #1771); keine neue Entscheidungsfläche.

## Changelog

- 2026-12-02: Initial spec created (Issue #3672, Nebenbefund aus #3335)
- 2026-12-02: Fix-Loop 1 (Adversary F001): Ratschen-Pins in test_2243 nachgezogen
