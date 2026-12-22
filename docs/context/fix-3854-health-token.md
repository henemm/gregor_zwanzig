# Context: fix-3854-health-token (#3854)

## Request Summary
`GET /api/health` liefert ohne Anmeldung `commit`, `version`, `python_core`, `webauthn_rpid` (Prod + Staging; Staging-nginx nimmt den Pfad bewusst von Basic-Auth aus, #1030). Künftig ohne gültigen `X-GZ-Status-Token` nur `{"status":"ok"|"degraded"}`, mit Token volle Antwort. Herkunft henemm-infra#676, Security-Funde henemm-security#934/#956/#259.

## Related Files
| File | Relevance |
|------|-----------|
| `internal/handler/proxy.go:30-58` | `HealthHandler(pythonURL, gitCommit, rpID)` — baut die volle Antwort bedingungslos |
| `internal/middleware/status_token.go` | `StatusTokenHeader`, `RequireStatusToken` (sha256 + ConstantTimeCompare, fail-closed bei leerem Token) — Vergleichslogik wiederverwenden |
| `internal/router/router.go:76,286,412` | `statusToken := config.EffectiveMachineSecret("GZ_STATUS_TOKEN", …)`; Route `/api/health` |
| `.github/workflows/ci.yml:590-609` | Job (environment `production`) „Warten bis Staging aktuellen Commit hat“ liest `commit` ohne Header |
| `.github/workflows/ci.yml:611-624` | Smoke-Test prüft nur HTTP-Code → unbetroffen |
| `.claude/hooks/prod_selftest.py:369-400` | `_check_health` verlangt `webauthn_rpid` → Header nötig |
| `.claude/commands/e2e-verify.md:33,40` | liest `commit` per curl |
| `.claude/tools/staging_messlauf.py:168` | nur Erreichbarkeit → unbetroffen |
| `.claude/tools/befehl_antwortzeit.py:217-251` | Vorbild: `_konfig("GZ_STATUS_TOKEN")` aus Umgebung oder `.env` |
| `frontend/src/routes/account/+page.server.ts:26` | Kontoseite holt `/api/health` serverseitig; `+page.svelte:1331` zeigt `v{version}` |
| `frontend/src/lib/server/apiBase.ts` | Muster `$env/dynamic/private` für Server-Umgebung |
| `frontend/src/lib/stores/verbindung.svelte.ts:88` | Erreichbarkeitsprobe, nutzt nur Erfolg → unbetroffen |
| Go-Tests: `internal/handler/{handler,health_commit,health_rpid}_test.go`, `internal/router/health_rpid_verdrahtung_test.go`, `cmd/server/main_rpid_wirkung_test.go` | erwarten volle Antwort ohne Header |
| `docs/reference/api_contract.md:273` | Vertrag `/api/health` |

## Existing Patterns
- Maschinen-Token `X-GZ-Status-Token` schützt bereits `/api/scheduler/status` (#2155 S2, ADR-0079).
- Werkzeuge lesen `GZ_STATUS_TOKEN` aus Umgebung oder `.env`.

## Dependencies / Infrastruktur (geprüft 2026-12-13)
- `GZ_STATUS_TOKEN` ist in Prod- und Staging-`.env` gesetzt, **identischer Wert** (Hash-Vergleich).
- `gregor-frontend` lädt `EnvironmentFile=/home/hem/gregor_zwanzig/.env` → SvelteKit-Server kann das Token lesen (Kontoseite behält Versionsanzeige ohne sichtbare Änderung).
- GitHub: keine Repo-Secrets; Environment `production` hat nur `STAGING_BASIC_AUTH`. Für den CI-Warteschritt muss `GZ_STATUS_TOKEN` als Environment-Secret angelegt werden (Wert vom Server per Pipe, nie ausgeben).
- Issue nennt `e2e_telegram_live.py`/`staging_telegram_live.py` als Verbraucher — sie lesen `/api/health` nicht (Commit kommt aus dem Staging-Checkout). Kein Änderungsbedarf.

## Risks & Considerations
- Reihenfolge: CI-Secret muss vor dem Merge existieren, sonst scheitert der Staging-Warteschritt (12 Versuche, dann Exit 1).
- Ohne Token im CI-Lauf liefert der Endpoint nur Kurzform → `commit` leer → Warteschritt rot. Fail-laut ist gewollt.
- henemm-infra-Skripte lesen nur `.status` → unbetroffen.
- HTTP-Code bleibt 200 (auch degraded) — Monitoring/BetterStack unverändert.
- Python-Core-Abfrage läuft weiterhin bei jedem Aufruf (Status braucht sie).

## Analysis

**Typ:** Bug (Sicherheit). **Reproduziert** 2026-12-13: `curl /api/health` ohne Header auf Prod und Staging liefert Schlüssel `commit, python_core, status, version, webauthn_rpid`.

**Root Cause:** `internal/handler/proxy.go:50-56` (`HealthHandler`) kodiert alle Felder bedingungslos; kein Zugriffsschutz für Details.

### Varianten
| Variante | Dateien | App-LoC | Bewertung |
|---|---|---|---|
| V1: `middleware.StatusTokenValid(token, r)` extrahiert, von `RequireStatusToken` und `HealthHandler` genutzt; alle Verbraucher senden Header | ~17 (3 App-Code + Frontend-Load) | ~25 | **gewählt** — eine Vergleichslogik, Version bleibt sichtbar |
| V2: Vergleich in `HealthHandler` duplizieren | ~16 | ~28 | zwei Kopien sicherheitsrelevanter Logik, Drift-Risiko |
| V3: wie V1, Kontoseite lässt Versionszeile weg | ~16 | ~28 | sichtbare Änderung ohne Nutzen; Frontend hat das Token ohnehin |

### Plan (V1)
- `middleware.StatusTokenValid(token string, r *http.Request) bool` (sha256 + ConstantTimeCompare, `token==""` → false); `RequireStatusToken` nutzt sie.
- `HealthHandler(pythonURL, gitCommit, rpID, statusToken)`: ohne gültiges Token nur `{"status":…}`; HTTP 200 unverändert. `router.go:286` reicht `statusToken` durch.
- Frontend `account/+page.server.ts`: eigener Header-Satz für den Health-Aufruf mit `X-GZ-Status-Token` aus `$env/dynamic/private` (nur wenn gesetzt); Token nie an andere Endpunkte oder den Client.
- `prod_selftest.py`: Header aus `GZ_STATUS_TOKEN` (Umgebung oder `.env`); fehlt das Token → klarer FAIL der rpid-Prüfung (fail-laut).
- `ci.yml` Warteschritt: `env: GZ_STATUS_TOKEN: ${{ secrets.GZ_STATUS_TOKEN }}`, Header mitsenden. Environment-Secret `GZ_STATUS_TOKEN` in `production` **vor dem Merge** anlegen (Wert vom Server per Pipe).
- `e2e-verify.md`: curl mit Header (Token aus `.env`).
- Doku: `api_contract.md:273`, `openapi.yaml` (`HealthResponse` Detailfelder optional), `AGENTS.md:245`.
- Tests: 5 Go-Testdateien auf neue Signatur/Header; neu: kein Token → Kurzform, falsches Token → Kurzform, leeres konfiguriertes Token + leerer Header → Kurzform, gültiges Token → volle Antwort; Python-Selftest-Tests prüfen (`tests/tdd/test_prod_selftest_rpid_gate.py`).

### Rollout-Reihenfolge
1. GitHub-Environment-Secret anlegen. 2. Selftest + Handler gemeinsam ausliefern (neuer Selftest gegen alte Prod ist unschädlich, Header wird ignoriert). 3. Staging-Warteschritt sendet Header. 4. Prod-Deploy, Selftest. 5. henemm-infra#676-Sitzung benachrichtigen.

**Risiko:** Mittel — Sicherheitsfläche und Lieferkette (CI-Warteschritt, Selftest) betroffen; Kundensicht unverändert.
