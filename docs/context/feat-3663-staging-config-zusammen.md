# Context: feat-3663-staging-config-zusammen (#3663)

## Request Summary
Scheiben-Playwright-Configs 1895/2213/1393/1350 (Scheibe A) und 774/bundle-i/fix-1047 (Scheibe B)
auf eine gemeinsame Staging-Config zusammenführen. Abgetrennt aus #2942
(`docs/context/feat-2942-playwright-nachlese.md`).

## Ist-Stand (geprüft 2026-12-01)
- `frontend/e2e/playwright.fix-1350.staging.config.ts` existiert **nicht mehr** (gelöscht in
  ee63973ce, #3079). Punkt „1350 reparieren“ entfällt.
- `frontend/playwright.1895.staging.config.ts` (31 Z.): Setup `fix-1895-modus-rueckbau.staging.setup.ts`
  → `e2e/playwright/.auth/staging-1895.json`, Spec `gewitter-absolutregel-gesperrt.spec.ts`, timeout 60 s.
- `frontend/playwright.2213.staging.config.ts` (31 Z.): eigenes Setup
  `e2e/fix-2213-bauliche-aenderung.staging.setup.ts` (33 Z., identischer API-Login, lädt zusätzlich
  `/home/hem/gregor_zwanzig_staging/.env` mit `gz-main-path`-Marker), Spec
  `etappen-bauliche-aenderung-speichert.spec.ts`, timeout 60 s, workers 1.
- `frontend/e2e/playwright.fix-1393.staging.config.ts` (46 Z.): testDir `.`, eigenes Setup
  `e2e/fix-1393-stage-cascade.staging.setup.ts` (39 Z., identischer API-Login), Spec
  `fix-1393-stage-cascade.staging.spec.ts`, timeout 180 s, workers 1, actionTimeout 15 s,
  screenshot only-on-failure, reporter list. **Die Spec selbst** liest `staging-1393.json` als
  `AUTH_FILE` (Z. 30) für ihren afterAll-Räumlauf → muss auf die gemeinsame storageState-Datei zeigen.
- Das 1895-Setup ist der de-facto-gemeinsame Login: 21 weitere Configs nutzen es mit
  `e2e/playwright/.auth/staging-1895.json`; es bleibt unverändert.
- Scheibe B: `playwright.774.config.ts`, `playwright.bundle-i.staging.config.ts`,
  `e2e/playwright.fix-1047.staging.config.ts` nutzen eigene, selbst registrierte Konten
  (`e2e774user`, `bundle-i-e2e-user`); Zusammenlegung wechselt das Konto. fix-1047 nennt sich selbst
  „Wegwerf-Config“.

## Related Files
- `frontend/e2e/stagingZugang.ts` (`ausUmgebung`), `frontend/e2e/prodUrlGuard.ts`
- `frontend/e2e/pruefkontoZugang.ts` (#3423, nicht betroffen)
- Ratschen: `tests/unit/test_2243_playwright_loeschscheibe.py` (pinnt nur playwright.config.ts,
  playwright.staging.config.ts, playwright.675.config.ts), `tests/unit/test_2942_playwright_nachlese.py`,
  `tests/unit/test_ts_repo_path_hardcoding.py` (gz-main-path-Marker; fällt mit 2213-Setup weg).
- Kein Hook, keine Doku und kein Skill nennt die drei Config-Dateinamen (grep 2026-12-01);
  nur Context-/Spec-Dokumente aus #2243/#2942 (Historie, nicht anfassen).

## Existing Patterns
- Mehrere Specs in einer Config mit gemeinsamem Setup: `playwright.bundle-i.staging.config.ts`.
- Projekt-spezifische Optionen (timeout, actionTimeout) lassen sich je Playwright-Projekt setzen.

## Nachweis / Ausführung
- Staging-Läufe vom Mac nur über `ssh henemm-pruefen spec-run <config> <spec>`
  (`.claude/commands/e2e-verify.md`): nur git-verfolgte, unveränderte Dateien im Staging-Checkout,
  keine Umgebungsvariablen durchreichbar → neue Config ist erst nach Merge + Staging-Deploy lauffähig.
  Baseline vorher mit den alten Configs möglich.
- `testDir`-Unterschied: 1393-Config liegt in `e2e/` mit testDir `.`; die neue Config liegt in
  `frontend/` mit testDir `e2e`.

## Risks
- 2213 und 1393 legen Trips an und räumen ab; parallel mit 1895 unter demselben Konto → workers 1
  in der gemeinsamen Config (wie bisher 2213/1393).
- 1393-Räumlauf greift auf storageState-Datei zu → Pfad muss stimmen, sonst bleiben Test-Trips liegen.
- 2213-Setup lud Staging-.env selbst; auf dem Server-Weg (`spec-run`) kommt die Staging-.env schon
  durch, das 1895-Setup genügt (21 Configs laufen so).
- Scheibe B ändert das Testkonto und liegt mit Scheibe A über dem Änderungslimit → eigenes Folge-Issue.

## Analysis

**Type:** Feature (Test-Werkzeug, Aufräumen/Zusammenführen), kein Produktcode.

**Entscheidung Scope:** Dieses Ticket liefert **Scheibe A** (1895/2213/1393; 1350 ist bereits
gelöscht). **Scheibe B** (774/bundle-i/fix-1047, Kontowechsel) und die Bestandsaufnahme der
übrigen Configs gehen in ein Folge-Issue: zusammen lägen sie über dem Änderungslimit
(±250 LoC, Löschungen zählen mit; Scheibe A allein ≈180 Z. Löschung + ≈50 Z. neu), und der
Kontowechsel ist eine eigene, nur auf Staging nachweisbare Entscheidung.

### Affected Files
| Datei | Change | Grund |
|---|---|---|
| `frontend/playwright.staging-gemeinsam.config.ts` | CREATE | gemeinsame Staging-Config: Setup-Projekt = 1895-Setup, je Spec ein Projekt (`1895`, `2213`, `1393`), workers 1, 1393-Projekt mit timeout 180 s / actionTimeout 15 s / screenshot only-on-failure |
| `frontend/playwright.1895.staging.config.ts` | DELETE | ersetzt |
| `frontend/playwright.2213.staging.config.ts` | DELETE | ersetzt |
| `frontend/e2e/playwright.fix-1393.staging.config.ts` | DELETE | ersetzt |
| `frontend/e2e/fix-2213-bauliche-aenderung.staging.setup.ts` | DELETE | Duplikat des 1895-Setups |
| `frontend/e2e/fix-1393-stage-cascade.staging.setup.ts` | DELETE | Duplikat des 1895-Setups |
| `frontend/e2e/fix-1393-stage-cascade.staging.spec.ts` | MODIFY (1 Z.) | Räumlauf-AUTH_FILE → `staging-1895.json` |
| `tests/unit/test_3663_staging_config_zusammen.py` | CREATE | Ratsche: alte Dateien weg, keine Verweise, `playwright test --list -c` der neuen Config listet alle drei Specs je in eigenem Projekt |

`fix-1895-modus-rueckbau.staging.setup.ts` bleibt unverändert (21 weitere Configs).

### Scope / Risk
~8 Dateien, ≈+110/−185 LoC. Risiko niedrig: nur Test-Werkzeug. Einzige Wirkfalle: der
1393-Räumlauf liest die storageState-Datei; falscher Pfad ⇒ liegengebliebene Test-Trips.

### Baseline (Staging, alte Configs, 2026-12-01)
- 2213: 2 passed, 4 failed (AC-1/2/8/9 – UI-Drift der Spec selbst, z. B. Button „Lückenlos
  anschließen“ nicht klickbar). Vorbestehend, nicht Gegenstand dieses Tickets (Testfall-Nachlese).
- 1895: 1 passed, 6 failed (Tab „Etappen“ in `tn-mobile-tabbar` nicht gefunden – UI-Drift, vorbestehend).
- 1393: über `spec-run` **nicht ausführbar** – der Prüfzugang nimmt nur `frontend/playwright.*.config.ts` an ("abgelehnt: spec-run <playwright.*.config.ts> …"). Die Zusammenlegung macht 1393 erstmals vom Mac aus fahrbar.

**Nachweis-Kriterium:** gleiche Ergebnisse je Testfall wie Baseline, gefahren über die neue
Config (`ssh henemm-pruefen spec-run playwright.staging-gemeinsam.config.ts <spec>`) nach
Merge + Staging-Deploy; Setup läuft genau einmal.

### Open Questions
Keine an den PO: Testkonto-Frage von Scheibe B ist Tech-Lead-Entscheidung im Folge-Issue #3688.

## RED-Befund (Phase 5, 2026-12-02)

`test_ac3_keine_verweise_auf_alte_namen` findet neben den zu löschenden Dateien zwei Kommentar-Verweise
„Analog playwright.1895.staging.config.ts“ in `frontend/playwright.1743-f002.staging.config.ts:7` und
`frontend/playwright.2794-s3a2.staging.config.ts:7`. Sie würden nach dem Löschen ins Leere zeigen;
in Phase 6 auf `playwright.staging-gemeinsam.config.ts` umstellen (je 1 Kommentarzeile, kein Verhalten).
Lokal: `frontend/node_modules` ist im Worktree ein (ignorierter) Symlink auf das Hauptrepo, damit die Runner-Fälle laufen.
