# Adversary Dialog — fix-3854-health-token
Spec: docs/specs/modules/health_status_token.md
Datum: 2026-12-13 13:37

## Checkliste
- [x] **Input:** `GET /api/health`, optional mit Header `X-GZ-Status-Token`.
- [x] **Output:** ohne gültiges Token exakt `{"status":"ok"}` bzw. `{"status":"degraded"}`; mit gültigem Token zusätzlich `version`, `python_core`, `commit`, `webauthn_rpid`. Immer HTTP 200.
- [x] **Side effects:** Python-Core-Abfrage läuft weiterhin bei jedem Aufruf. Keine neuen Berechtigungen, keine neuen AppStorage-Schlüssel, keine neuen Abhängigkeiten; neue Pflicht-Konfiguration für Werkzeuge: `GZ_STATUS_TOKEN` (Selftest, CI-Secret).
- [x] **AC-1:** Given ein Aufruf von `/api/health` auf Prod oder Staging ohne Header `X-GZ-Status-Token` / When die Antwort gelesen wird / Then enthält sie ausschließlich das Feld `status` (`ok` oder `degraded`), und `commit`, `version`, `python_core` und `webauthn_rpid` fehlen vollständig.
- [x] **AC-2:** Given ein Aufruf von `/api/health` mit einem falschen Token im Header / When die Antwort gelesen wird / Then liefert der Endpunkt dieselbe Kurzform wie ohne Header (HTTP 200, nur `status`), ohne Fehlerhinweis auf das Token.
- [x] **AC-3:** Given der Server hat kein Token konfiguriert (leeres `GZ_STATUS_TOKEN`) / When `/api/health` mit leerem oder fehlendem Header aufgerufen wird / Then liefert der Endpunkt nur die Kurzform (fail-closed, leer gleich leer gilt nicht als gültig).
- [x] **AC-4:** Given der Server hat ein Token konfiguriert / When `/api/health` mit genau diesem Token im Header aufgerufen wird / Then enthält die Antwort zusätzlich `commit`, `version`, `python_core` und `webauthn_rpid` mit den bisherigen Werten.
- [x] **AC-5:** Given der Python-Core ist nicht erreichbar / When `/api/health` mit oder ohne gültiges Token aufgerufen wird / Then antwortet der Endpunkt weiterhin mit HTTP 200 und `status` ist `degraded` (mit Token zusätzlich `python_core: unavailable`).
- [x] **AC-6:** Given ein angemeldeter Nutzer öffnet die Kontoseite / When die Seite geladen wird / Then sieht er weiterhin die Versionsanzeige (`v…`), und das Status-Token taucht weder in der ausgelieferten Seite noch in den Daten an den Browser noch in Aufrufen anderer Endpunkte auf.
- [x] **AC-7:** Given der Prod-Selbsttest läuft mit gesetztem `GZ_STATUS_TOKEN` (Umgebung oder `.env`) / When er die Health-Prüfung ausführt / Then ist sie grün; Given das Token fehlt / When er läuft / Then schlägt die Prüfung laut mit klarer Meldung fehl, statt still zu überspringen.
- [x] **AC-8:** Given die CI wartet nach dem Push auf Staging / When der Warteschritt `/api/health` mit dem Secret `GZ_STATUS_TOKEN` abfragt / Then erkennt er den aktuellen Commit und läuft grün durch; ohne Secret bleibt `commit` leer und der Schritt scheitert sichtbar.
- [x] **AC-9:** Given die Route `/api/scheduler/status` ist mit `RequireStatusToken` geschützt / When die Vergleichslogik in `StatusTokenValid` ausgelagert wird / Then verhält sich die Route unverändert (gültiges Token 200, falsches oder fehlendes oder leer konfiguriertes Token 401).

## Dialog

### Runde 1
**Adversary:** Prüft alle 12 Punkte gegen die Spec, gezielte Läufe grün (Go handler/middleware/router/cmd/server, pytest rpid_gate + attestation, Frontend-Load-Test 5/5). Mutations-Gegenprobe 17 Mutationen, 16 gefangen:
- Leeres Token gültig → gefangen (`TestHealthLeerKonfiguriertesTokenFailClosed`). Code reference: internal/middleware/status_token.go:40
- Vergleich `|| true` / invertiert / falscher Header-Name → gefangen (`TestStatusTokenValid`, `TestRequireStatusTokenUnveraendert`, Health-Tests).
- Details ohne Prüfung → gefangen (4 Handler-Tests). Code reference: internal/handler/proxy.go:55
- Router reicht `""` oder festes Token → gefangen (`TestHealthRouteReichtStatusTokenDurch`, `TestLaufenderServerFuehrtAbgeleiteteRPID`). Code reference: internal/router/router.go:286
- Token an alle Aufrufe / in Rückgabedaten / in URL / Health ohne Header / leerer Header → gefangen. Code reference: frontend/src/routes/account/+page.server.ts:21
- Selbsttest: fehlendes Token → True, Header entfernt, falscher Env-Name, `.env`-Pfade entfernt → gefangen. Code reference: .claude/hooks/prod_selftest.py:374
- **F001 (MEDIUM, anti_pattern):** `if not health_ok:` → `if False:` überlebt; AC-7-Verdrahtung in `run_selftest` ungetestet. Code reference: .claude/hooks/prod_selftest.py:858. Remediation: Test, der `run_selftest` ohne Token laufen lässt, Exit 1 + Hinweis erwartet, ohne sudo.
- AC-8 Code: `env` am Warteschritt im Job mit `environment: production` (ci.yml:597). AC-6-Live, AC-8-Live, Live-curls: Nachweis folgt nach Push/Staging.
Verdict Runde 1: VERIFIED mit F001 zur Nachbesserung.

**Implementierer:** F001 behoben (Commit 14dfb70a7): neuer Test `TestRunSelftestOhneStatusToken::test_run_selftest_ohne_token_exit_1_mit_hinweis` (tests/tdd/test_prod_selftest_rpid_gate.py) lässt `run_selftest` ohne `GZ_STATUS_TOKEN` (Umgebung gelöscht, cwd/REPO_DIR ohne `.env`, lokaler Test-Server) laufen; erwartet Exit 1, `**Verdict: FAIL**`, Hinweis `GZ_STATUS_TOKEN`, kein `/api/health`-Abruf. `findings=[]` lässt den Lauf ohne Abbruch vor dem sudo-Wächter mit Exit 0 enden, daher trennscharf. Mit Mutation rot („bekam 0“), ohne grün (12/12); Datei per cmp byte-gleich zurück.

### Runde 2
**Adversary:** F001-Nachweis geprüft. Der neue Test ist nicht trivial: rc==1, `**Verdict: FAIL**`, `GZ_STATUS_TOKEN` im Bericht, keine /api/health-Anfrage; Ende in Phase 2, kein sudo. Mutation `if not health_ok:` → `if False:` (Code reference: .claude/hooks/prod_selftest.py:858) → `FAILED …::test_run_selftest_ohne_token_exit_1_mit_hinweis`, also gefangen. Rückbau per cmp IDENTICAL. Ohne Mutation 12/12 grün (`............ [100%]`); Go handler/middleware/router ok. Neue Befunde: keine. Verdict Runde 2: VERIFIED.
**Implementierer:** Keine weiteren Änderungen nötig. Offene Live-Nachweise (AC-6 Kontoseite auf Staging, AC-8 CI-Warteschritt mit Secret, curl ohne/mit Token gegen Staging und Prod) folgen in /60-validate, /e2e-verify und beim Deploy.

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Code-Referenzen

Code reference: internal/middleware/status_token.go:40
Code reference: internal/handler/proxy.go:55
Code reference: internal/router/router.go:286
Code reference: frontend/src/routes/account/+page.server.ts:21
Code reference: .claude/hooks/prod_selftest.py:858

## Verdict

VERDICT: VERIFIED — 18 Mutationen, alle gefangen (nach F001-Nachbesserung); keine offenen Befunde. Bekannte umgebungsabhängige Fehler in test_prod_selftest_1708c_dead_trips_guard.py (sudo auf macOS) sind vorbestehend, Ticket #3856.

## Geprüfte Dateien

- sha256:d0f7a93d65c6bdfbd6ef0584b959ef95b32044092a38a16ef1b01784244ba630  .claude/hooks/prod_selftest.py
- sha256:7e4df6baac4086ba15d8c16b49666d92a36975e1c16facd542bca26f45f1af1c  frontend/src/routes/account/+page.server.ts
- sha256:fce00d8f4a24a6ac2a2276b3e1009bdd8fad700dbe66c3cba000e0012db974c4  internal/handler/proxy.go
- sha256:c0d1fd5b00d05d0d365e8ae1412d85afb858527a4bfcdcc9624001f309adac8c  internal/middleware/status_token.go
- sha256:206d9d9a750c3315256785ac1b03dc275ab0b36998c2dae2b9cfa4c8fdfe9bef  internal/router/router.go

## Prüfbasis

- base: 05fd3a2f733b0719c7fe27e100ba1afb18a6016f
- blob:a692c5fabfcdfe9e4527d4a7cbf2efe6f308b5a3  .claude/hooks/prod_selftest.py
- blob:c2174c2c7198cca7870c823b841cafedc6dd386f  frontend/src/routes/account/+page.server.ts
- blob:5f35480fde396de8fdb5160602b22005c9c45d25  internal/handler/proxy.go
- blob:3d97901f2a3c555cf577e631067c90e9165a67ec  internal/middleware/status_token.go
- blob:6c8b316576f0269a16836c36fc7f7695b9380efe  internal/router/router.go
- fp:2dcf4218dd0ee2766da9cc86b34bb42490353f918dc662856e76d3c88e80f2c7  .claude/hooks/prod_selftest.py
- fp:4f5d75bd3fd06cf75718efa728fd5c119bf65491b40ce56a9d16931ecf9248c9  frontend/src/routes/account/+page.server.ts
- fp:a7a903a5eb7f78eea0d8a700220de56557d2a1ab591d6d2a01923db007b11064  internal/handler/proxy.go
- fp:341a563236b1b6c18c9c6e04159b08be3d2a81acb2c881b759e1c0672db5d732  internal/middleware/status_token.go
- fp:006e03f21bb71ce8e48cdc943926409f88a37c5be62d1f558165ceef46edc838  internal/router/router.go

## Freigabe trotz AMBIGUOUS

PO-Freigabe 2026-12-13: Adversary 2 Runden VERIFIED (18/18 Mutationen gefangen). Lokaler macOS-Volllauf 26 rot: 25 identisch auf Basis 05fd3a2f7 (Linux-/sudo-Umgebung, vgl. #3852, #3856), 1 Zeit-Flake radar_parallel_fetch einzeln grün. Verbindlicher Volllauf = Linux-CI des PR, muss 0 failed sein; qa_gate-Config-Fehler henemm/agent-os-openspec#885.

(workflow.py override-ambiguous, 2026-12-13T21:52:01)
