---
entity_id: health_status_token
type: module
created: 2026-12-13
updated: 2026-12-13
status: implemented
supersedes: []
version: "1.0"
tags: [security, health, status-token, "#3854"]
---

# /api/health: Detailfelder nur mit Status-Token

## Approval

- [ ] Approved

## Purpose

`GET /api/health` liefert heute ohne Anmeldung Commit, Version, Python-Core-Status und Passkey-RP-ID (Prod und Staging; Staging-nginx nimmt den Pfad bewusst von Basic-Auth aus, #1030). Das ist unnötige Angriffsfläche (henemm-security#934/#956/#259, henemm-infra#676). Künftig sieht ohne gültigen `X-GZ-Status-Token` jeder nur `{"status":"ok"}` bzw. `{"status":"degraded"}`; die Details gibt es nur mit Token.

## Source

- **File:** `internal/handler/proxy.go`
- **Identifier:** `HealthHandler`

> **Schicht-Hinweis:** Go-API (`internal/`) ist die Hauptschicht (Handler, Middleware, Router). Daneben betroffen: SvelteKit-Server-Load der Kontoseite, Werkzeuge (`.claude/hooks/prod_selftest.py`, `.claude/commands/e2e-verify.md`), CI (`.github/workflows/ci.yml`) und Doku. Python-Core bleibt unverändert. Kein Trip/Compare-Pendant, keine Nutzerdaten (kein Zwei-Nutzer-Test nötig), kein Briefing-/Alarm-Inhalt (Kanäle nicht betroffen).

## Estimated Scope

- **LoC:** ~25 App-Code (Go + Frontend-Load), dazu Tests und Doku
- **Files:** ~17 (3 Go-App-Dateien, 1 Frontend-Load, 5 Go-Tests, 1 Python-Test, Selftest, CI, 3 Doku-/Befehlsdateien)
- **Effort:** medium (Risiko mittel: Sicherheitsfläche und Lieferkette)

## Scope

- **Drin:** Antwortumfang von `GET /api/health` abhängig vom Status-Token; geteilte Vergleichsfunktion; alle Verbraucher, die Detailfelder lesen (Kontoseite, Prod-Selbsttest, CI-Warteschritt, `/e2e-verify`); Tests und Doku.
- **Draußen:** nginx-Konfiguration auf Staging (Kommentar passt henemm-infra#676 an), Schließen der Security-Funde (henemm-infra#676), henemm-infra-Skripte (lesen nur `.status`), Python-Core, Token-Rotation oder getrennte Tokens für Prod und Staging.

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `middleware.RequireStatusToken` / `StatusTokenHeader` | Go-Modul | bestehende Token-Prüfung (ADR-0079), Vergleichslogik wird extrahiert und geteilt |
| `config.EffectiveMachineSecret("GZ_STATUS_TOKEN", …)` (`router.go`) | Go-Funktion | liefert das konfigurierte Token; wird an `HealthHandler` durchgereicht |
| `GZ_STATUS_TOKEN` in Prod- und Staging-`.env` | Konfiguration | gesetzt, identischer Wert (geprüft 2026-12-13) |
| `gregor-frontend` `EnvironmentFile` (`.env`) | Betrieb | SvelteKit-Server liest Token über `$env/dynamic/private` |
| GitHub-Environment-Secret `GZ_STATUS_TOKEN` (Environment `production`) | CI | für den Staging-Warteschritt; vor dem Merge anzulegen (Wert vom Server per Pipe, nie ausgeben) |
| `.claude/tools/befehl_antwortzeit.py` (`_konfig`) | Vorbild | Token aus Umgebung oder `.env` lesen |

## Implementation Details

Gewählt ist Variante V1 (eine geteilte Vergleichslogik). Verworfen: V2 (Vergleich in `HealthHandler` duplizieren: zwei Kopien sicherheitsrelevanter Logik, Drift-Risiko) und V3 (Kontoseite lässt Versionszeile weg: sichtbare Änderung ohne Nutzen, Frontend hat das Token ohnehin). Kippen würde V1 nur eine Abkehr von ADR-0079 (Status-Token als Maschinen-Token).

1. `internal/middleware/status_token.go`: neue `StatusTokenValid(token string, r *http.Request) bool`. sha256 beider Seiten + `subtle.ConstantTimeCompare`; `token == ""` liefert immer `false` (fail-closed). `RequireStatusToken` ruft sie auf, Verhalten (401 `{"error":"unauthorized"}`) bleibt gleich.
2. `internal/handler/proxy.go`: `HealthHandler(pythonURL, gitCommit, rpID, statusToken)`. Status wird wie bisher aus dem Python-Core-Check berechnet. Ohne gültiges Token nur `{"status":…}`, mit gültigem Token zusätzlich `version`, `python_core`, `commit`, `webauthn_rpid`. HTTP-Code bleibt 200, auch bei `degraded` (Monitoring unverändert).
3. `internal/router/router.go` (Zeile ~286): `statusToken` an `HealthHandler` durchreichen.
4. `frontend/src/routes/account/+page.server.ts`: der Health-Aufruf bekommt einen eigenen Header-Satz mit `X-GZ-Status-Token` aus `$env/dynamic/private` (nur wenn gesetzt). Token wird nie an andere Endpunkte oder an den Client gegeben; Versionsanzeige `v{version}` bleibt.
5. `.claude/hooks/prod_selftest.py` (`_check_health`): Header aus `GZ_STATUS_TOKEN` (Umgebung oder `.env`). Fehlt das Token, FAIL mit klarer Meldung (fail-laut), nicht still überspringen.
6. `.github/workflows/ci.yml` (Warteschritt „Warten bis Staging aktuellen Commit hat“): `env: GZ_STATUS_TOKEN: ${{ secrets.GZ_STATUS_TOKEN }}` und Header im curl. Ohne Token wäre `commit` leer und der Schritt rot (gewollt).
7. `.claude/commands/e2e-verify.md`: curl mit Header (Token aus `.env`).
8. Doku: `docs/reference/api_contract.md` (Vertrag `/api/health`), `openapi.yaml` (`HealthResponse`: Detailfelder optional), `AGENTS.md`.

Unbetroffen (geprüft): CI-Smoke-Test (nur HTTP-Code), `staging_messlauf.py`, `verbindung.svelte.ts`, henemm-infra-Skripte (lesen nur `.status`), `e2e_telegram_live.py`/`staging_telegram_live.py` (lesen `/api/health` nicht).

Rollout-Reihenfolge: (1) Environment-Secret anlegen, (2) Selftest und Handler gemeinsam ausliefern (neuer Selftest gegen alte Prod ist unschädlich, Header wird ignoriert), (3) Staging-Warteschritt sendet Header, (4) Prod-Deploy und Selbsttest, (5) henemm-infra#676-Sitzung benachrichtigen.

## Expected Behavior

- **Input:** `GET /api/health`, optional mit Header `X-GZ-Status-Token`.
- **Output:** ohne gültiges Token exakt `{"status":"ok"}` bzw. `{"status":"degraded"}`; mit gültigem Token zusätzlich `version`, `python_core`, `commit`, `webauthn_rpid`. Immer HTTP 200.
- **Side effects:** Python-Core-Abfrage läuft weiterhin bei jedem Aufruf. Keine neuen Berechtigungen, keine neuen AppStorage-Schlüssel, keine neuen Abhängigkeiten; neue Pflicht-Konfiguration für Werkzeuge: `GZ_STATUS_TOKEN` (Selftest, CI-Secret).

## Acceptance Criteria

- **AC-1:** Given ein Aufruf von `/api/health` auf Prod oder Staging ohne Header `X-GZ-Status-Token` / When die Antwort gelesen wird / Then enthält sie ausschließlich das Feld `status` (`ok` oder `degraded`), und `commit`, `version`, `python_core` und `webauthn_rpid` fehlen vollständig.
  - Test: Go-Handlertest ohne Header prüft den exakten JSON-Schlüsselsatz `{status}`; Live-Nachweis per curl gegen Staging und Prod nach Deploy.

- **AC-2:** Given ein Aufruf von `/api/health` mit einem falschen Token im Header / When die Antwort gelesen wird / Then liefert der Endpunkt dieselbe Kurzform wie ohne Header (HTTP 200, nur `status`), ohne Fehlerhinweis auf das Token.
  - Test: Go-Handlertest mit falschem Token erwartet exakt `{status}` und Status 200.

- **AC-3:** Given der Server hat kein Token konfiguriert (leeres `GZ_STATUS_TOKEN`) / When `/api/health` mit leerem oder fehlendem Header aufgerufen wird / Then liefert der Endpunkt nur die Kurzform (fail-closed, leer gleich leer gilt nicht als gültig).
  - Test: Go-Handlertest mit `statusToken=""` und leerem Header sowie ohne Header erwartet nur `{status}`.

- **AC-4:** Given der Server hat ein Token konfiguriert / When `/api/health` mit genau diesem Token im Header aufgerufen wird / Then enthält die Antwort zusätzlich `commit`, `version`, `python_core` und `webauthn_rpid` mit den bisherigen Werten.
  - Test: Go-Handlertests (`health_commit`, `health_rpid`, `handler`) und Router-/Main-Verdrahtungstest senden den Header und erwarten die volle Antwort.

- **AC-5:** Given der Python-Core ist nicht erreichbar / When `/api/health` mit oder ohne gültiges Token aufgerufen wird / Then antwortet der Endpunkt weiterhin mit HTTP 200 und `status` ist `degraded` (mit Token zusätzlich `python_core: unavailable`).
  - Test: Go-Handlertest mit nicht erreichbarem Python-Core (Port ohne Dienst) prüft Code 200 und Status in beiden Varianten.

- **AC-6:** Given ein angemeldeter Nutzer öffnet die Kontoseite / When die Seite geladen wird / Then sieht er weiterhin die Versionsanzeige (`v…`), und das Status-Token taucht weder in der ausgelieferten Seite noch in den Daten an den Browser noch in Aufrufen anderer Endpunkte auf.
  - Test: Frontend-Test des Server-Loads (Health-Aufruf trägt Header, andere Aufrufe nicht, zurückgegebene Daten enthalten kein Token); UI-/E2E-Prüfung der Kontoseite auf Staging zeigt die Version.

- **AC-7:** Given der Prod-Selbsttest läuft mit gesetztem `GZ_STATUS_TOKEN` (Umgebung oder `.env`) / When er die Health-Prüfung ausführt / Then ist sie grün; Given das Token fehlt / When er läuft / Then schlägt die Prüfung laut mit klarer Meldung fehl, statt still zu überspringen.
  - Test: Python-Test (`tests/tdd/test_prod_selftest_rpid_gate.py` erweitert) gegen echten lokalen Test-Server: mit Token PASS, ohne Token FAIL mit Hinweis auf `GZ_STATUS_TOKEN`.

- **AC-8:** Given die CI wartet nach dem Push auf Staging / When der Warteschritt `/api/health` mit dem Secret `GZ_STATUS_TOKEN` abfragt / Then erkennt er den aktuellen Commit und läuft grün durch; ohne Secret bleibt `commit` leer und der Schritt scheitert sichtbar.
  - Test: CI-Lauf des Pull Requests (Staging-Warteschritt grün); Gegenprobe curl gegen Staging ohne Header liefert keinen Commit.

- **AC-9:** Given die Route `/api/scheduler/status` ist mit `RequireStatusToken` geschützt / When die Vergleichslogik in `StatusTokenValid` ausgelagert wird / Then verhält sich die Route unverändert (gültiges Token 200, falsches oder fehlendes oder leer konfiguriertes Token 401).
  - Test: bestehende Middleware-/Scheduler-Status-Tests bleiben grün, ergänzt um Tests für `StatusTokenValid` (gültig, falsch, leer).

## Test Plan

- **Rot zuerst (Nutzersicht):** neuer Go-Handlertest ruft `/api/health` ohne Header auf und erwartet exakt `{status}`; heute rot, weil alle Detailfelder kommen.
- **Go-Unit/Handler:** Kurzform ohne, mit falschem und mit leer konfiguriertem Token (AC-1–3); volle Antwort mit gültigem Token (AC-4); `degraded` bleibt 200 in beiden Varianten (AC-5); `StatusTokenValid` und `RequireStatusToken` unverändert (AC-9). Bestehende Tests (`handler`, `health_commit`, `health_rpid`, Router- und Main-Verdrahtung) auf neue Signatur und Header umstellen.
- **Frontend:** Test des Server-Loads der Kontoseite: Header nur am Health-Aufruf, kein Token in den zurückgegebenen Daten (AC-6).
- **Python:** `tests/tdd/test_prod_selftest_rpid_gate.py` gegen echten lokalen Test-Server, mit und ohne Token (AC-7).
- **Live:** CI-Staging-Warteschritt grün (AC-8); nach Deploy curl ohne, mit falschem und mit gültigem Token gegen Staging und Prod; Kontoseite auf Staging zeigt die Version.
- Keine Mocks im Sinne von Mock-Theater; Python-Core-Ausfall über nicht belegten Port.

## Definition of Done

- Alle ACs durch Tests belegt, Kern-Schicht grün, alle sechs CI-Checks grün.
- GitHub-Environment-Secret `GZ_STATUS_TOKEN` existiert vor dem Merge.
- Staging und Prod liefern ohne Header nur `{"status":"ok"}`; mit Token volle Antwort; Prod-Selbsttest Exit 0.
- Doku (`api_contract.md`, `openapi.yaml`, `AGENTS.md`) aktualisiert, henemm-infra#676 per Kommentar benachrichtigt, Issue #3854 geschlossen.

## Known Limitations

- Wer das Status-Token kennt, sieht weiter alle Details; das Token ist ein geteiltes Maschinen-Geheimnis (ADR-0079), Prod und Staging nutzen denselben Wert.
- Der Status `ok`/`degraded` bleibt öffentlich (Monitoring braucht ihn).
- Fehlt das CI-Secret beim Merge, scheitert der Staging-Warteschritt nach 12 Versuchen bewusst.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine (baut auf ADR-0079 auf)
- **Rationale:** Wiederverwendung des bestehenden Maschinen-Tokens und seiner Vergleichslogik; keine neue Grundsatzentscheidung, keine Abweichung von einem ADR.

## Changelog

- 2026-12-13: Initial spec created (#3854)
