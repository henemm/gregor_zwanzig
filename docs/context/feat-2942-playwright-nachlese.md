# Context: feat-2942-playwright-nachlese

Issue #2942, Folgeticket aus #2243 (Spec `docs/specs/modules/rework_2243_playwright_loeschscheibe.md`, Known Limitations).

## Request Summary

Vier Reste der Playwright-Löschscheibe #2243 nachziehen:
1. Scheiben-Configs (1895, 2213, 774, bundle-i, feat-1395-s3, fix-1047, fix-1350, fix-1350t3, fix-1393) auf ein lokales + ein Staging-Config zusammenführen.
2. Fallprüfung der Testid-Kandidaten (issue-943-activity-edit, trip-detail-overview-left, waypoints-editor confirm/reject, issue-407-waypoint-editor-screen, orts-gruppen-c2, orts-vergleich-c1).
3. feat-880-autosave-overlay AC-6: läuft der Fall lokal?
4. `__dirname` in ESM: Probe, nur echte Ausfälle bereinigen.

## Ist-Stand (Recherche 2026-12-01)

### 1. Configs (cwd = frontend)
- frontend/ hat 55 `playwright*.config.ts` (46 staging, 9 lokal), frontend/e2e weitere 23 (alle staging).
- Schon erledigt: `feat-1395-s3` (gelöscht in #3374), `fix-1350t3` (gelöscht in #2794).
- `playwright.1895.staging.config.ts`, `playwright.2213.staging.config.ts`, `e2e/playwright.fix-1393.staging.config.ts`: Setups sind reiner API-Login (Basic-Auth `GZ_VALIDATOR_*`, App-Login `GZ_AUTH_*`/`E2E_*`), funktional identisch bis auf den storageState-Dateinamen (2213-Setup lädt zusätzlich `/home/hem/gregor_zwanzig_staging/.env`). 1393 hat 180 s Timeout, workers 1, actionTimeout 15 s.
- **Das 1895-Setup ist de facto der gemeinsame Staging-Login:** 21 Configs nutzen `fix-1895-modus-rueckbau.staging.setup.ts` mit `e2e/playwright/.auth/staging-1895.json`.
- `playwright.774.config.ts` (trotz Name staging) und `playwright.bundle-i.staging.config.ts`: eigene feste Konten (`e2e774user`, `bundle-i-e2e-user`, Passwort aus `GZ_E2E_774_PASS`/`GZ_E2E_BUNDLE_I_PASS`), registrieren das Konto bei Bedarf, 429-Retry. Zusammenlegung ändert also, unter welchem Konto die Fälle laufen.
- `e2e/playwright.fix-1047.staging.config.ts` nutzt das bundle-i-Setup mit cwd-relativem Pfad.
- `e2e/playwright.fix-1350.staging.config.ts` ist **kaputt**: kein Setup, storageState `staging-1332.json` wird von nichts mehr geschrieben.
- `playwright.staging.config.ts` fährt nur issue-661 (eigenes Setup, App-User-Fallback `'default'`).
- Playwright 1.59 löst `use.storageState` relativ zur cwd auf (nicht zur Config).

### 2. Testid-Kandidaten
Laufen im lokalen Default-Config, aber nicht in CI (nicht in `.github/ci_e2e_specs.txt`).
- issue-943-activity-edit, issue-407-waypoint-editor-screen: bereits gelöscht (#3207).
- trip-detail-overview-left.spec.ts: 12 Fälle; nur Testid `trip-overview` (Zeile ~297, AC-16-Fall) fehlt im Quellcode.
- waypoints-editor.spec.ts: `waypoint-confirm-*`/`waypoint-reject-*` existieren nicht (AC-6, AC-10 tot; AC-11 nur vakuum-grün via `not.toBeVisible`); AC-12 nutzt `waypoints-save-btn` aus `WaypointsPanel.svelte`, das keine Route einbindet.
- orts-gruppen-c2.spec.ts: Selektor `input#group, input[name="group"]` trifft nicht (LocationForm rendert `Select id="location-group"`).
- orts-vergleich-c1.spec.ts: setzt Seitenleiste „Meine Orte" + Knopf „Vergleichen" voraus, beides existiert nicht: tote Spec.

### 3. feat-880 AC-6
`e2e/feat-880-autosave-overlay.spec.ts:219-227` lädt hart `playwright/.auth/staging-880.json` ohne Schutz; lokal ENOENT bzw. Staging-Cookies gegen localhost. Kandidat: storageState aus `test.info().project.use.storageState`, oder Fall auf Staging-Projekt beschränken.

### 4. `__dirname`
`frontend/package.json` hat `"type": "module"`. Alle 43 e2e-Dateien und 18 e2e-Configs mit `__dirname` leiten es über `fileURLToPath(import.meta.url)` her; keine nackte CommonJS-Nutzung. Kein echter Ausfall zu erwarten.

## Related Files
- frontend/playwright.config.ts, frontend/playwright.staging.config.ts
- frontend/playwright.{1895,2213}.staging.config.ts, frontend/playwright.774.config.ts, frontend/playwright.bundle-i.staging.config.ts
- frontend/e2e/playwright.fix-{1047,1350,1393}.staging.config.ts
- frontend/e2e/*.staging.setup.ts (1895, 2213, 1393, 774, bundle-i)
- frontend/e2e/{trip-detail-overview-left,waypoints-editor,orts-gruppen-c2,orts-vergleich-c1,feat-880-autosave-overlay}.spec.ts

## Dependencies / Dependents
- `tests/unit/test_3374_tote_browserpruefungen_geloescht.py` (globbt alle Configs, prüft keine Verweise auf gelöschte Stämme).
- `tests/unit/test_2243_playwright_loeschscheibe.py:166-179` (verwaiste Configs fehlen, config/staging/675 existieren).
- `tests/unit/test_ts_repo_path_hardcoding.py` (TS-Pfadwächter; 2213-Setup enthält Staging-Pfad).
- Kommentar-Verweise: 1743-f002, 2794-s3a2, 2213, e2e/issue-1059 Configs.
- Keine Verweise in package.json, .github/workflows, scripts/, .claude/.

## Existing Patterns
- Zusammenlegungs-Muster: mehrere Specs in einem Config (bundle-i), gemeinsames Setup (1895).
- Lösch-Muster und Prüftests aus #2243/#3374/#3207 (Python-Unit-Test prüft Abwesenheit + keine Verweise).

## Risks
- Scope: echte Konsolidierung aller 78 Configs ist weit über dem Limit (4-5 Dateien/±250 LoC); Issue nennt nur 9, davon 2 schon weg.
- Kontowechsel bei 774/bundle-i/fix-1047 (eigene Konten → gemeinsamer Login) kann Daten-Annahmen der Specs verletzen.
- Staging-Läufe sind nur mit Zugangsdaten möglich; Nachweis lokal per Listing (`--list`) statt Volllauf.
- Löschen von Specs ist nur zulässig, wo das geprüfte Verhalten nachweislich nicht mehr existiert (Test-Politik).

## Analysis

### Type
Feature/Rework (Test-Infrastruktur, keine Produktänderung).

### Entscheidung zum Schnitt
Strategische Bewertung (Plan/Sonnet) mit Varianten: V1 alles (~14 Dateien, ~600 LoC, Kontowechsel), V2 Nachlese + Konsolidierung 1895/2213/1393/1350 (~11-12 Dateien), V3 nur Punkte 2-4 (~6 Dateien, ~150 LoC). Gewählt: **V3** für #2942; die Config-Zusammenlegung (Punkt 1) geht komplett in **#3663** (Scheibe A 1895/2213/1393/1350 inkl. Reparatur fix-1350, Scheibe B 774/bundle-i/fix-1047 mit Kontofrage). Grund: Scoping-Limit; Konsolidierung nur mit Staging-Läufen nachweisbar, Nachlese deterministisch.

### Affected Files (Change Type)
| Datei | Änderung |
|---|---|
| frontend/e2e/orts-vergleich-c1.spec.ts | DELETE: alle 7 Fälle prüfen die Seitenleiste „Meine Orte" + Knopf „Vergleichen", beides 0 Treffer in frontend/src (nur Testdaten-Name in fa4_zustand_und_lader.test.ts) |
| frontend/e2e/orts-gruppen-c2.spec.ts | MODIFY: Selektor `input#group, input[name="group"]` → `#location-group` (LocationForm.svelte:145-147); Kommentar `location-form-group` korrigieren |
| frontend/e2e/waypoints-editor.spec.ts | MODIFY: AC-6, AC-10 löschen (waypoint-confirm/-reject existieren nicht, suggested-Zustand entfernt #523); AC-12 löschen (`waypoints-save-btn` nur in WaypointsPanel.svelte, von keiner Route eingebunden, nur Export in trip-detail/index.ts:2); AC-11: vakuum-Zeile `waypoint-confirm-0 not.toBeVisible` entfernen, rename/delete bleiben |
| frontend/e2e/trip-detail-overview-left.spec.ts | MODIFY: AC-15 Zeile ~297 nutzt tote Testid `trip-overview` (TripOverview mit #3207 entfernt) → Undefined-Prüfung auf bestehenden Bereich umstellen |
| frontend/e2e/feat-880-autosave-overlay.spec.ts | MODIFY: AC-6 storageState aus `test.info().project.use.storageState` statt hart `playwright/.auth/staging-880.json` (lokal admin.json, Staging staging-880.json) |
| tests/unit/test_2942_playwright_nachlese.py | CREATE: deterministischer Nachweis (Muster test_2243_playwright_loeschscheibe.py) |

### Scope / Risk
~6 Dateien, ca. −150 / +80 LoC. Risiko niedrig: nur Testcode; keine der Specs steht in `.github/ci_e2e_specs.txt` (geprüft), CI bleibt unberührt.

### Technical Approach
1. RED: Python-Unit-Test prüft (a) orts-vergleich-c1 fehlt und „Meine Orte"/„Vergleichen"-UI fehlt im Quellcode, (b) waypoints-editor enthält keine toten Testids (`waypoint-confirm`, `waypoint-reject`, `waypoints-save-btn`), (c) orts-gruppen-c2 nutzt `location-group`, nicht `input#group`, (d) trip-detail-overview-left nutzt nur Testids, die in frontend/src existieren, (e) feat-880 enthält keinen harten `staging-880.json`-Pfad in der Spec, (f) `__dirname`-Probe: keine e2e-/Config-Datei nutzt `__dirname` ohne Herleitung über `import.meta.url`.
2. GREEN: Specs anpassen/löschen.
3. Verifikation: `npx playwright test --list` (lokal) für die geänderten Specs; lokaler Lauf der geänderten Specs gegen Vorschauserver, soweit möglich.

### `__dirname`-Probe (Punkt 4)
Kein Handlungsbedarf: package.json `"type": "module"`, alle Nutzungen über `fileURLToPath(import.meta.url)`. Wird als Wächter-Test (f) festgehalten.

### Dependencies
Keine Verweise auf orts-vergleich-c1 außer Doku/Archiv (Developer prüft per grep vor Löschen).

### Open Questions
Keine (reine Test-Infrastruktur, technische Entscheidung).
