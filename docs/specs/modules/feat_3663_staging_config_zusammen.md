---
entity_id: feat_3663_staging_config_zusammen
type: feature
created: 2026-12-01
updated: 2026-12-01
status: draft
workflow: feat-3663-staging-config-zusammen
version: "1.0"
tags: [playwright, staging, test-werkzeug, aufraeumen]
---

# Gemeinsame Staging-Config für die Playwright-Scheiben 1895, 2213 und 1393 (#3663)

## Approval

- [ ] Approved

## Purpose

Die drei Staging-Playwright-Configs für die Scheiben 1895, 2213 und 1393 sowie zwei duplizierte Login-Setups werden zu einer einzigen Config `frontend/playwright.staging-gemeinsam.config.ts` zusammengeführt, die das bereits von 21 weiteren Configs genutzte 1895-Setup verwendet. Das beseitigt Duplikate im Test-Werkzeug und senkt den Pflegeaufwand; Produktcode ist nicht betroffen.

## Source

- **File:** `frontend/playwright.staging-gemeinsam.config.ts` (neu)
- **Identifier:** Playwright-`defineConfig` mit Setup-Projekt und den Projekten `1895`, `2213`, `1393`

Schicht: reines Test-Werkzeug unter `frontend/` und `tests/unit/`; weder Go-API noch Python-Core noch produktive Oberfläche werden berührt. Kein Trip/Ortsvergleich-Pendant, keine Nutzerdaten-Bewegung im Produkt, kein Briefing-/Alarm-Inhalt (Kanäle nicht betroffen).

## Estimated Scope

- **LoC:** ca. +110 / −185 (Löschungen zählen mit; unter dem Limit von ±250 je Scheibe, siehe Scope-Entscheidung)
- **Files:** 8
- **Effort:** low

### Scope-Entscheidung

Dieses Ticket liefert nur **Scheibe A** (1895/2213/1393). Die Config für 1350 ist bereits gelöscht (ee63973ce, #3079), der Punkt entfällt. **Scheibe B** (`playwright.774.config.ts`, `playwright.bundle-i.staging.config.ts`, `e2e/playwright.fix-1047.staging.config.ts`; sie nutzen eigene Konten, die Zusammenlegung wechselt das Testkonto) und die Bestandsaufnahme der übrigen Configs gehen in das Folge-Issue #3688. Zusammen lägen beide Scheiben über dem Änderungslimit.

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `frontend/playwright.staging-gemeinsam.config.ts` | CREATE | gemeinsame Config: Setup-Projekt = 1895-Setup, je Spec ein Projekt (`1895`, `2213`, `1393`), workers 1, 1393-Projekt mit timeout 180 s, actionTimeout 15 s, screenshot only-on-failure |
| `frontend/playwright.1895.staging.config.ts` | DELETE | ersetzt |
| `frontend/playwright.2213.staging.config.ts` | DELETE | ersetzt |
| `frontend/e2e/playwright.fix-1393.staging.config.ts` | DELETE | ersetzt |
| `frontend/e2e/fix-2213-bauliche-aenderung.staging.setup.ts` | DELETE | Duplikat des 1895-Setups |
| `frontend/e2e/fix-1393-stage-cascade.staging.setup.ts` | DELETE | Duplikat des 1895-Setups |
| `frontend/e2e/fix-1393-stage-cascade.staging.spec.ts` | MODIFY | 1 Zeile: Räumlauf-`AUTH_FILE` zeigt auf `staging-1895.json` |
| `tests/unit/test_3663_staging_config_zusammen.py` | CREATE | Ratsche: alte Dateien weg, keine Verweise, `playwright test --list` der neuen Config |

`frontend/e2e/fix-1895-modus-rueckbau.staging.setup.ts` bleibt unverändert (21 weitere Configs nutzen es).

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `frontend/e2e/fix-1895-modus-rueckbau.staging.setup.ts` | Setup | gemeinsamer API-Login, schreibt `e2e/playwright/.auth/staging-1895.json` |
| `frontend/e2e/stagingZugang.ts` (`ausUmgebung`) | Modul | Zugangsdaten aus Umgebung (`GZ_VALIDATOR_*`) |
| `frontend/e2e/prodUrlGuard.ts` | Modul | Schutz gegen Prod-URL |
| `frontend/playwright.bundle-i.staging.config.ts` | Vorlage | Muster: mehrere Specs in einer Config mit gemeinsamem Setup |
| `tests/unit/test_2243_playwright_loeschscheibe.py`, `tests/unit/test_2942_playwright_nachlese.py`, `tests/unit/test_ts_repo_path_hardcoding.py` | Ratschen | bleiben grün; letztere verliert mit dem 2213-Setup den `gz-main-path`-Marker (kein Eingriff nötig) |
| `ssh henemm-pruefen spec-run` | Werkzeug | Staging-Läufe nur über git-verfolgte, unveränderte Dateien im Staging-Checkout |

## Implementation Details

Die neue Config liegt in `frontend/` mit `testDir: 'e2e'` (die alte 1393-Config lag in `e2e/` mit testDir `.`; Spec-Pfade werden entsprechend angepasst). Aufbau:

- Setup-Projekt `setup` führt `fix-1895-modus-rueckbau.staging.setup.ts` genau einmal aus und schreibt `e2e/playwright/.auth/staging-1895.json`.
- Drei Projekte `1895` (Spec `gewitter-absolutregel-gesperrt.spec.ts`, timeout 60 s), `2213` (Spec `etappen-bauliche-aenderung-speichert.spec.ts`, timeout 60 s) und `1393` (Spec `fix-1393-stage-cascade.staging.spec.ts`, timeout 180 s, `actionTimeout` 15 s, screenshot only-on-failure, Reporter list). Alle haben `dependencies: ['setup']` und `storageState: e2e/playwright/.auth/staging-1895.json`.
- `workers: 1` global, weil 2213 und 1393 Trips anlegen und abräumen und unter demselben Konto nicht parallel zu 1895 laufen dürfen.
- Die 1393-Spec liest die storageState-Datei im `afterAll`-Räumlauf; `AUTH_FILE` wird auf `staging-1895.json` umgestellt, sonst blieben Test-Trips liegen.
- Das 2213-Setup lud zusätzlich die Staging-`.env`; auf dem `spec-run`-Weg kommt sie bereits durch, das 1895-Setup genügt (wie bei den 21 weiteren Configs).

Keine Änderung an Gate-Configs, Hooks oder bestehenden Ratschen. Alle Schritte laufen autark ohne menschliche Override-Sperre.

## Expected Behavior

- **Input:** `npx playwright test --list -c playwright.staging-gemeinsam.config.ts` (in `frontend/`, mit Dummy-Werten für `GZ_VALIDATOR_*`); später `ssh henemm-pruefen spec-run playwright.staging-gemeinsam.config.ts <spec>` auf Staging.
- **Output:** Die Fälle der drei Specs erscheinen je im eigenen Projekt; auf Staging gleiche Ergebnisse je Testfall wie mit den alten Configs.
- **Side effects:** keine; alte Configs und Setups entfallen.

## Test Plan

### Automated Tests (TDD RED)

Datei `tests/unit/test_3663_staging_config_zusammen.py`, deterministisch, ohne Netz, ohne Mocks; nutzt `npx playwright test --list` mit Dummy-Umgebungswerten.

- [ ] Test 1: GIVEN die Repo-Dateien / WHEN `--list` für die neue Config läuft / THEN erscheinen Fälle aus den drei Specs je in den Projekten `1895`, `2213`, `1393` sowie das Setup-Projekt.
- [ ] Test 2: GIVEN die Projektliste (`--list --reporter=json`) / WHEN die Projektoptionen gelesen werden / THEN gelten timeout 180 s und actionTimeout 15 s nur für `1393`, 60 s für `1895`/`2213`, workers 1, Abhängigkeit vom Setup und storageState `staging-1895.json`.
- [ ] Test 3: GIVEN das Repo / WHEN die fünf gelöschten Dateien geprüft werden / THEN existieren sie nicht.
- [ ] Test 4: GIVEN alle `.ts`/`.json`/`.sh`/`.py`-Dateien unter `frontend/` / WHEN nach den alten Config-/Setup-Namen und `staging-2213.json`/`staging-1393.json` gesucht wird / THEN gibt es keinen Treffer.
- [ ] Test 5: GIVEN die 1393-Spec / WHEN ihr Räumlauf-Pfad aufgelöst wird / THEN zeigt er auf `staging-1895.json`, das Setup `fix-1895-…` existiert unverändert.

Die Staging-Prüfung (AC-6) ist Teil von `/e2e-verify` nach Merge und Deploy, nicht der Kern-Schicht.

## Acceptance Criteria

- **AC-1:** Given das Repo nach der Änderung / When in `frontend/` `npx playwright test --list -c playwright.staging-gemeinsam.config.ts` mit Dummy-Werten für `GZ_VALIDATOR_*` läuft / Then gibt es genau eine gemeinsame Staging-Config `frontend/playwright.staging-gemeinsam.config.ts`, die die Fälle der drei Specs je in einem eigenen Projekt (`1895`, `2213`, `1393`) auflistet, jedes abhängig vom Setup-Projekt mit `fix-1895-modus-rueckbau.staging.setup.ts` und storageState `e2e/playwright/.auth/staging-1895.json`.
  - Test: Auflisten der Config liefert Fälle aller drei Specs in den richtigen Projekten (Test 1, 2).

- **AC-2:** Given die gemeinsame Config / When ihre Projektoptionen gelesen werden / Then gilt workers 1 global, das Projekt `1393` hat timeout 180 s und actionTimeout 15 s, die Projekte `1895` und `2213` haben timeout 60 s.
  - Test: Projektoptionen aus der aufgelösten Config prüfen (Test 2).

- **AC-3:** Given die Änderung ist umgesetzt / When das Repo durchsucht wird / Then existieren die drei alten Configs und die Setups 2213 und 1393 nicht mehr, und keine ausführbare Datei unter `frontend/` verweist auf sie oder auf `staging-2213.json` bzw. `staging-1393.json`.
  - Test: Dateien fehlen, Verweissuche über ausführbare Dateien ohne Treffer (Test 3, 4).

- **AC-4:** Given der Räumlauf der 1393-Spec nach dem Test / When er die Zugangsdatei lädt / Then nutzt er die gemeinsame storageState-Datei `staging-1895.json`, sodass angelegte Test-Trips abgeräumt werden können.
  - Test: aufgelöster Pfad der 1393-Spec zeigt auf `staging-1895.json` (Test 5).

- **AC-5:** Given das 1895-Setup und die 21 weiteren Configs, die es nutzen / When die Änderung umgesetzt ist / Then bleibt das 1895-Setup unverändert und alle diese Configs sind weiter auflistbar.
  - Test: Setup-Datei unverändert gegenüber `main`; `--list` einer Stichprobe der weiteren Configs bleibt erfolgreich (Test 5).

- **AC-6:** Given Merge und Staging-Deploy sind erfolgt / When je Spec `ssh henemm-pruefen spec-run playwright.staging-gemeinsam.config.ts <spec>` läuft / Then entspricht das Ergebnis je Testfall der Baseline mit den alten Configs (Baseline 2026-12-01 über den Prüfzugang: 2213 = 2 grün, 4 rot; 1895 = 1 grün, 6 rot; beide Rotanteile vorbestehend wegen UI-Drift der Specs, nicht Gegenstand dieses Tickets), das Setup läuft genau einmal. 1393 war über den Prüfzugang bisher gar nicht ausführbar (`spec-run` nimmt nur Configs `frontend/playwright.*.config.ts` an); über die gemeinsame Config läuft es erstmals: Then meldet das Setup keinen Login-Fehler und der Räumlauf löscht jeden angelegten Test-Trip (HTTP 2xx im Log), das Testfall-Ergebnis wird im Issue dokumentiert.
  - Test: Staging-Läufe in `/e2e-verify` je Spec, Vergleich pro Testfall gegen die Baseline.

## Definition of Done

- [ ] AC-1 bis AC-5 durch `tests/unit/test_3663_staging_config_zusammen.py` abgedeckt und grün.
- [ ] Bestehende Playwright-Ratschen (`test_2243_playwright_loeschscheibe.py`, `test_2942_playwright_nachlese.py`, `test_ts_repo_path_hardcoding.py`) bleiben grün.
- [ ] Mutations-Gegenprobe: falscher storageState-Pfad im 1393-Räumlauf oder fehlendes Projekt in der gemeinsamen Config macht mindestens einen Test rot.
- [ ] AC-6 auf Staging nachgewiesen (Ergebnis je Testfall gleich Baseline).

## Known Limitations

- Die vier roten 2213-Fälle (AC-1/2/8/9 der Spec, z. B. Button „Lückenlos anschließen“ nicht klickbar) sind vorbestehende UI-Drift und nicht Gegenstand dieses Tickets.
- Die neue Config ist erst nach Merge und Staging-Deploy über `spec-run` lauffähig (nur git-verfolgte Dateien, keine durchreichbaren Umgebungsvariablen); die Baseline entsteht vorher mit den alten Configs.
- Scheibe B (774, bundle-i, fix-1047) und der Kontowechsel liegen in #3688.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Aufräumen im Test-Werkzeug nach etabliertem Muster (`playwright.bundle-i.staging.config.ts`); keine Entscheidungsfläche aus `docs/adr/` betroffen.

## Changelog

- 2026-12-01: Initial spec created
