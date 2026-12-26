---
entity_id: gate_3998_prod_neustart_sperre
type: module
created: 2026-12-25
updated: 2026-12-25
status: draft
version: "1.0"
tags: [hooks, infrastructure, gate, safety, prod-protection]
supersedes: []
---

<!-- Issue #3998 — Sperre gegen getippten Neustart der Produktion (Analyse: henemm-infra#189) -->

# Gate #3998 — Prod-Neustart-Sperre (PreToolUse:Bash)

## Approval

- [ ] Approved

## Purpose

Ein Tippfehler einer Claude-Sitzung (Befehl meint Staging, trifft Produktion) soll die laufenden Dienste `gregor-api`, `gregor-python`, `gregor-frontend` nicht mehr stoppen oder neu starten können. Bisher steht das nur als Text in der CLAUDE.md. Neuer Projekt-Hook `prod_restart_gate.py` neben `prod_send_gate.py`: erkennt einen `systemctl`-Aufruf mit zerstörendem Verb auf einem Produktionsdienst und blockt vor der Ausführung. Entscheidung (Leitstand henemm-infra, 25.12.2026): Variante 6 der Bestandsaufnahme in henemm-infra#189; nicht neu verhandeln.

## Scope

- **Drin:** neuer Hook, Eintrag in `.claude/settings.json`, Tests, Verweis in der Gate-Doku, Hinweis am Rollback-Abschnitt des Betriebshandbuchs.
- **Nicht drin:** Rechte entziehen, `permissions.deny`, Sperre im Plugin, Sitzungen anderer Repos, `docker`, andere Dienste. Schutz vor Versehen, nicht vor Absicht.

## Source

- **File:** `.claude/hooks/prod_restart_gate.py` (NEU), `.claude/settings.json`
- **Identifier:** `main()`, `find_violation(command)`

## Estimated Scope

- **LoC:** ca. +90 App-Code (Hook), Tests extra
- **Files:** 5 (Hook, Settings, Test, Gate-Doku, Playbook)
- **Effort:** small

## Dependencies

`prod_send_gate.py` als Vorbild (gleiches Hook-Muster). Keine Plugin-Abhängigkeit: der Hook liest das JSON von stdin selbst.

## Verhalten

- Verben, die blocken: `stop`, `restart`, `try-restart`, `kill`, `disable`, `mask`.
- Geschützte Dienste: `gregor-api`, `gregor-python`, `gregor-frontend`, mit und ohne `.service`; Listen mehrerer Dienste; Muster (`gregor-*`, `gregor-{api,python}`), die einen geschützten Dienst treffen.
- Erkannt auch hinter `sudo`/`sudo -n`, in `ssh <host> …`, `sh -c "…"` und in mit `;`, `&&`, `||`, `|` verketteten Befehlen.
- Frei: alle `-staging`-Dienste, `status`, `start`, `journalctl`, `deploy-gregor-prod.sh`, reine Textfundstellen (`grep`, `echo`, `gh`, `git commit` o. Ä.).
- Notausweg: dem Befehl vorangestelltes `PROD_NEUSTART=ja`; die Blockmeldung nennt ihn.
- Fehlertolerant: ungültige Eingabe oder interner Fehler ⇒ Exit 0 (blockt nie jede Shell); fehlt die Datei, überspringt der Settings-Eintrag sie.

## Acceptance Criteria

- **AC-1:** Given ein Bash-Befehl `sudo systemctl restart gregor-api`, When der Hook ihn per stdin-JSON erhält, Then endet er mit Exit 2 und die Meldung nennt `PROD_NEUSTART=ja`.

- **AC-2:** Given jedes der Verben stop, restart, try-restart, kill, disable, mask auf jedem der drei Produktionsdienste, mit und ohne `.service`, When der Hook sie erhält, Then Exit 2.

- **AC-3:** Given Listen (`gregor-api gregor-python`), Muster (`gregor-*`, `gregor-{api,python}`), `sudo -n`, `ssh host sudo systemctl …`, `sh -c "…"` oder Verkettung (`cd x && sudo systemctl restart gregor-api`), When der Hook sie erhält, Then Exit 2.

- **AC-4:** Given `systemctl restart gregor-api-staging`, `gregor-python-staging`, `gregor-frontend-staging`, `systemctl status gregor-api`, `systemctl start gregor-api`, `journalctl -u gregor-api` und `deploy-gregor-prod.sh`, When der Hook sie erhält, Then Exit 0.

- **AC-5:** Given reine Textfundstellen (`grep "systemctl restart gregor-api" f`, `echo …`, `gh issue comment … --body "systemctl restart gregor-api"`), When der Hook sie erhält, Then Exit 0.

- **AC-6:** Given `PROD_NEUSTART=ja sudo systemctl restart gregor-api`, When der Hook ihn erhält, Then Exit 0.

- **AC-7:** Given leere, ungültige (kein JSON) oder unvollständige Eingabe, When der Hook läuft, Then Exit 0 und kein Absturz mit Traceback.

- **AC-8:** Given `.claude/settings.json`, When ein Bash-Aufruf geprüft wird, Then ist der Hook als PreToolUse-Bash-Eintrag mit Dateiexistenz-Prüfung verdrahtet (fehlende Datei blockt keine Shell) und `test_settings_hook_pfade` bleibt grün.

- **AC-9 (nachgelagert):** Given eine frische Sitzung und ein Teilagent, When `ssh ungueltig.invalid sudo systemctl restart gregor-api` aufgerufen wird, Then blockt der Hook vor der Ausführung (kein SSH-Verbindungsversuch).

- **AC-10 (nachgelagert):** Given die nächste reguläre Auslieferung, When `deploy-gregor-prod.sh` läuft, Then wird sie nicht angehalten.

## Test Plan

- `tests/tdd/test_issue_3998_prod_restart_gate.py`: Hook als echter Subprozess mit stdin-JSON (kein Mock, nie ein echter Dienstbefehl). Zuerst rot (Hook fehlt), dann grün. Abdeckung AC-1 bis AC-8.
- AC-9 und AC-10: Nachweis in einer frischen Sitzung bzw. Teilagent und bei der nächsten regulären Auslieferung (nachgelagert).

## Definition of Done

- Alle Tests grün, `test_settings_hook_pfade` grün, CI (6 Checks) grün.
- Hook live in `main`, Gate-Doku und Playbook-Hinweis ergänzt.
- Sperre nachweislich wirksam (AC-9), nächste Auslieferung läuft durch (AC-10), Issue geschlossen.
