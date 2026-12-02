# Context: fix-3672-versandzeit-ci

## Request Summary

Issue #3672 (Nebenbefund aus #3335, Adversary F002): `frontend/e2e/versandzeit-stundenwahl.spec.ts`
(Versandzeit hält nach Neuladen, #1379/#3335/#3332) steht nicht auf der CI-Positivliste
`.github/ci_e2e_specs.txt`; die 4 Fälle laufen nur in `/e2e-verify`. Hindernis: AC-4 nutzt
`page.waitForTimeout(600)` im GPX-Upload-Loop → Filter A der E2E-Ratsche schließt die Datei aus.
Ziel: feste Pause durch Warten auf Antwort/Zustand ersetzen, Datei aufnehmen, Ratschen nachziehen.

## Related Files

| Datei | Rolle |
|---|---|
| `frontend/e2e/versandzeit-stundenwahl.spec.ts:112-127` | AC-4: GPX-Loop mit `waitForResponse(...).catch(() => null)` + `waitForTimeout(600)` |
| `frontend/e2e/helpers.ts:1229-1240` | `tripGpxHochladen(page, mobil)`: pausenfreies Muster (waitForResponse ohne catch + `expect(eingaben).toHaveCount(rest)`), gleiche Fixture `e2e/fixtures/test-trip.gpx` (`ANLEGE_GPX`, :1184) |
| `.github/ci_e2e_specs.txt` | Positivliste; je Aufnahme Kommentarblock mit Filter A/B/C + Fallzahl |
| `.github/workflows/ci.yml:328` | `E2E_MIN_SPECS: 87` (exakt = `grep -c '^e2e/'`) |
| `.github/workflows/ci.yml:329` | `E2E_MIN_EXECUTED_HAUPT: 779` (exakt, Hauptlauf ohne bug-703) |
| `tests/unit/test_e2e_positivliste_ratschen_bindung.py` | Kern-Test: E2E_MIN_SPECS == Listenlänge |

## Existing Patterns

- Pausenfreier GPX-Upload in gelisteten Specs: `begriff-erklaerung.spec.ts:132-140`,
  `kontrast-trip-vergleich.spec.ts:254-261`, beide wie `tripGpxHochladen`. Dort wird der Datei-Input
  einer Etappe nach dem Parsen aus dem DOM entfernt (TripNewEditor `{#if s.gpx}`); `toHaveCount(rest)`
  ist der Zustandsnachweis.
- Letzte Aufnahme als Vorlage: #2916 (Kommentarblock am Listenende, ci.yml-Zahlen mit Herleitung angehängt).

## Dependencies / Dependents

- Nutzt `tippeDatum`, `tippeUhrzeit` (helpers), `s3b2795-zustellung.helpers` (oeffneZustellung, ...).
- Seed per API (`/api/trips`), Aufräumen in afterAll; AC-4 speichert keinen Trip (nur Bedienung im Anlege-Formular).
- `issue-776-metrics-toggle.spec.ts` hat dasselbe waitForTimeout-Muster — außerhalb des Scopes (nicht gelistet, kein Ticket-Auftrag).

## Existing Specs

- `docs/specs/fast/fix-3335-versandzeit-e2e.md`, `docs/specs/modules/versandzeit_stundenwahl.md`.

## Risks

- Datei-Input-Selektor `.tn-mobile input[type=file][accept=".gpx"]` = `tripGpxHochladen(page, true)`.
- Fallzahl: 4 Fälle → E2E_MIN_EXECUTED_HAUPT 779 → 783, E2E_MIN_SPECS 87 → 88; per
  `npx playwright test --list --project=tests` nachmessen.
- AC-1..AC-3 hängen von der Reihenfolge ab (gleicher Trip, AC-3 erwartet vorher gespeicherten Wert);
  CI läuft mit workers: 1 und fullyParallel? → in Analyse prüfen.
- Filter B: 3x grün im lokalen isolierten Stack nötig (`--repeat-each=3`).

## Analysis

**Type:** Feature (Testlücke schließen; Score 1 → Context + Analyse kombiniert)

### Affected Files

| Datei | Change | Inhalt |
|---|---|---|
| `frontend/e2e/versandzeit-stundenwahl.spec.ts` | MODIFY | AC-4: GPX-Loop mit `waitForTimeout(600)` und `.catch(() => null)` durch `tripGpxHochladen(page, true)` aus `helpers.ts` ersetzen (Antwort `/api/gpx/parse` abwarten + Input-Zahl sinkt); `path`-Import entfällt |
| `.github/ci_e2e_specs.txt` | MODIFY | Aufnahme-Kommentarblock (Filter A/B/C, Fallzahl 4) + `e2e/versandzeit-stundenwahl.spec.ts` |
| `.github/workflows/ci.yml` | MODIFY | `E2E_MIN_SPECS` 87 → 88, `E2E_MIN_EXECUTED_HAUPT` 779 → 783 (je Herleitung angehängt) |

### Scope / Risk

~25 LoC, 3 Dateien. Kein Produktcode. Risiko für CI: ein flackernder Fall machte den `e2e`-Check für alle PRs
rot → Filter B (3x grün, `--repeat-each=3`) ist Pflicht vor Aufnahme. Playwright: `workers: 1`, kein
`fullyParallel` → AC-1..AC-3 laufen in Dateireihenfolge (AC-3 toleriert jede gültige Rasterzeit als Ausgangswert).

### Technical Approach

1. Helper statt lokaler Kopie (Muster aus begriff-erklaerung/kontrast-trip-vergleich). Zusätzlich: das frühere
   `.catch(() => null)` verschluckte ein Ausbleiben der Parse-Antwort; der Helper scheitert dann laut.
2. Fallzahl per `npx playwright test --list --project=tests e2e/versandzeit-stundenwahl.spec.ts` messen.
3. Filter A per grep (kein waitForTimeout/skip/fixme/__dirname/Hauptrepo-Pfad, kein .staging.spec).
4. Filter B: 3x grün im lokalen isolierten Stack; Zielverbund misst der CI-Hauptlauf des PR.
5. Kern-Test `tests/unit/test_e2e_positivliste_ratschen_bindung.py` muss grün bleiben (E2E_MIN_SPECS == Listenlänge).

### RED-Nachweis

Zusicherung „läuft in der CI“: heute trifft Filter A (waitForTimeout) die Datei und sie fehlt auf der Liste.
Nachweis über einen Kern-Test „Datei gelistet + Filter A sauber“ (rot vor, grün nach der Änderung).

### Dependencies

`tripGpxHochladen` (helpers.ts:1229), Fixture `e2e/fixtures/test-trip.gpx`. Keine Dependents.

### Open Questions

Keine (keine Produktentscheidung).
