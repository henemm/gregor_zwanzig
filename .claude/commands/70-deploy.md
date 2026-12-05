# Phase 8: Auslieferung nach Produktion (Gregor Zwanzig)

Ersetzt das generische `70-deploy`-Template des Plugins (Vercel/Heroku/AWS-Beispiele), das
mit diesem Projekt nichts zu tun hat. Der Ablauf hier ist der einzige gueltige.

**Läuft autonom, ohne Freigabe-Halt (PO-Vorgabe 2026-08-03, korrigiert 2026-08-05 via #1511).**
Die Kette Staging-Poll → `/e2e-verify` → Schritt 4 (Prod-Deploy) → Schritt 4b (Selftest) →
Issue-Close zieht **am Stück** durch, ohne auf ein `go` zu warten. Ein selbst formulierter
„Tech-Lead-Brief" mit anschließender Bitte um `go` ist eine verbotene Prozessfrage, nur in
Freitextform. Einzige erlaubte Unterbrechung: ein echtes Hard Gate scheitert (Staging-Verdict
BROKEN, Selftest-Exit ≠ 0) — dann eskalieren mit konkretem Befund statt weiterzumachen.

## Setup

```bash
# Hook-Pfad: (1) CLAUDE_PLUGIN_ROOT (2) installed_plugins.json (3) .claude/hooks
_H="${CLAUDE_PLUGIN_ROOT:+${CLAUDE_PLUGIN_ROOT}/core/hooks}"
if [ -z "$_H" ]; then _p="$(python3 -c 'import json,os;d=json.load(open(os.path.expanduser("~/.claude/plugins/installed_plugins.json")));print(next((e["installPath"] for k,v in d.get("plugins",{}).items() if k.startswith("agent-os-openspec@") for e in [next((x for x in v if x.get("scope")=="user"),v[0])]),""))' 2>/dev/null)"; [ -n "$_p" ] && [ -d "$_p/core/hooks" ] && _H="$_p/core/hooks"; fi
_H="${_H:-.claude/hooks}"
wf() { python3 "$_H/workflow.py" "$@"; }
```

Jeder Bash-Aufruf ist eine neue Shell: diesen Block **jedem Bash-Aufruf voranstellen**, der
`wf` nutzt (Funktion statt Variable, damit es in bash und zsh laeuft).

Seitenleiste (#2873): Jeder Schritt setzt seinen Stand per `ship-status` (Push/Merge) bzw.
`deploy-status` (Prod), **immer mit Issue-Nummer `<N>`**: `ship-status done <N>` archiviert
den Workflow (Phase `phase8_complete`, Ausgabe `ARCHIVED=…`), ohne Nummer findet ein
spaeterer Aufruf ihn nicht mehr.

## Voraussetzungen

- `workflow.py status` ⇒ Phase `phase8_complete`, Adversary-Verdict VERIFIED (oder
  AMBIGUOUS mit ausdruecklichem PO-OK)
- Arbeitsbaum sauber, Branch auf `origin/main` (der Rebase-Waechter blockt sonst den Commit)

## Schritt 1 — Branch pushen, PR mergen (PO-go 2026-08-05: kein Direkt-Push auf main)

```bash
wf ship-status running <N>
git push -u origin HEAD:<themen-branch>
gh pr create --fill
# CI-Ampel abwarten: alle 6 Checks gruen auf dem letzten Stand, sonst erst fixen
gh pr merge --merge --delete-branch
wf ship-status done <N>   # archiviert den Workflow (ARCHIVED=…)
```

CI bleibt rot oder Merge unmoeglich: `wf ship-status failed <N> --note "<Befund>"`, Befund ans Issue.

Vor dem Push steht der Spec-Kopf der ausgelieferten Spec auf `status: implemented`, und jede
Spec, die sie ablöst, traegt `superseded_by` (Gegenseite `supersedes`; Waechter
`tests/test_spec_supersedes_drift.py`, #3817).

⚠️ Vorher `git fetch origin` und rebasen. **Nie `git stash`** (geteilter Stapel ueber alle
Arbeitsordner) — externe Sicherung anlegen, `git -c rebase.autoStash=true rebase origin/main`,
danach `md5sum -c` gegenpruefen. Der Autostash loest die Vormerkung teilweise auf: nach dem
Rebase erneut `git add`.

## Schritt 2 + 3 — Staging: `/e2e-verify`

**Sofort** `/e2e-verify` aufrufen — der Befehl enthaelt den aktiven Poll auf den
Staging-Stand (prueft den Commit, stoesst bei Abweichung `auto-deploy-gregor-staging.sh` an,
fasst 5× nach). **Kein eigenes Warten, keine selbstgebauten Poll-Schleifen, keine Ankuendigung
„ich warte 5 Minuten".**

`/e2e-verify` fuehrt auch die Nachweis-Ablage aus (Schritt 5 dort):
`staging_gate.py --write-verdict … --findings-json` legt `.claude/e2e_verified/<HEAD>.json`
in der **geteilten Ablage** an und loest den Pfad selbst auf.

🔴 **Die Nachweis-Datei NIE von Hand schreiben.** Wer attestiert, muss selbst gemessen haben —
ein selbst geschriebener Nachweis ist wertlos, egal wie ehrlich sein Inhalt ist. Wird die
Verifikation an einen Agenten delegiert, schreibt **dieser** die Attestation, nicht der
Orchestrierer. Sobald du das Format einer Nachweis-Datei nachschlaegst, um sie selbst zu
erzeugen: anhalten. Ein Format nachschlagen heisst, es gibt einen Erzeuger — und du bist es
nicht.

Verdict BROKEN: `wf deploy-status failed <N> --note "Staging BROKEN: <Befund>"`, dann eskalieren.

**Ausnahme reine Doku-/Werkzeug-Aenderungen** (nur `.md`/`docs/`/`.claude/`/`.gitignore`, kein
Code in `src/`/`api/`/`internal/`/`frontend/`/`cmd/`): Schritt 2+3 entfaellt, Schritt 4
ebenfalls, solange der Drift-Monitor ruhig ist. Im Zweifel trotzdem ausliefern. Dann
`wf deploy-status done --note "nur Doku/Werkzeug, kein Prod-Deploy nötig" <N>`.

## Schritt 4 — Prod-Deploy

```bash
wf deploy-status running <N>
bash /home/hem/henemm-infra/scripts/deploy-gregor-prod.sh
```

**Kein CI-Deploy mehr (#3394):** Die CI liefert nicht nach Produktion aus. Liegt der Nachweis
fuer `origin/main` vor (`scripts/ci_prod_gate.sh` meldet `PROD_GATE=open`), liefert der Server
per Pull-Deploy (Cron */5) selbst aus; dieser Schritt 4 vom Server bleibt erlaubt und ist
dank Idempotenz unschaedlich.

`systemctl restart` allein reicht **nie**. Das Skript nimmt ein `flock`-Lock, synchronisiert
hart auf `origin/main` (Daten unberuehrt, WIP gesichert), baut Go-Binary + Frontend, startet
alle drei Dienste neu und macht einen Smoke-Test. Parallel-sitzungssicher — jederzeit aus
jeder Sitzung.

⚠️ **Das Skript liefert immer den aktuellen Gesamtstand aus, also auch fremde Commits.**
Danach pruefen und dem PO nennen:

```bash
git merge-base --is-ancestor <eigener-sha> <live-sha> && echo "eigene Arbeit ist live"
git log --oneline <eigener-sha>..<live-sha>   # was fuhr sonst mit?
```

**Pull-Deploy (#3289, ADR-0129):** Der Server liefert Prod auch selbst aus. Der Timer
`henemm-infra/scripts/pull-deploy-gregor-prod.sh` prueft alle 5 Minuten `origin/main`; liegt
ein Nachweis vor (Git-Note `refs/notes/e2e-verified`, von `--write-verdict` veroeffentlicht),
deployt er, faehrt den Selbsttest und setzt am Ziel-Commit den Status `deploy/prod`. Auf dem
Server bleibt der direkte Weg oben erlaubt (schneller, `flock`-serialisiert, idempotent).

### Schritt 4 außerhalb des Servers (iMac, Cloud: kein Prod-Checkout)

Nicht selbst deployen und keinen Selbsttest starten — das macht der Server-Timer. Stattdessen
auf den Commit-Status `deploy/prod` am Ziel-Commit (`origin/main` nach dem Merge) warten:

```bash
wf deploy-status running <N>
SHA=$(git rev-parse origin/main)
gh api repos/henemm/gregor_zwanzig/commits/$SHA/status \
  --jq '.statuses[] | select(.context=="deploy/prod") | "\(.state) \(.description)"'
```

Mit Wecker (Hintergrund-`sleep`) alle paar Minuten selbst nachsehen; der Timer laeuft alle
5 Minuten, Deploy und Selbsttest brauchen einige Minuten mehr.

- **kein Status:** der Server wartet noch (Nachweis fehlt oder Lauf steht aus). Pruefen, ob
  der Nachweis als Note auf `origin` liegt (`/e2e-verify` Schritt 5), dann weiter warten.
- **`success`:** Stand ist live **und** der Selbsttest bestand mit Exit 0 (Beschreibung nennt
  die Live-SHA). `wf deploy-status done <N>`, erst jetzt Schritt 5 — Issue schließen
  (`gh issue close <N>`).
- **`failure`:** Deploy oder Selbsttest ist gescheitert; der Server hat bereits einmal Alarm
  gesendet und versucht diese SHA nicht erneut. Befund ans Issue, Ursache beheben (neuer
  Stand auf `main` loest einen neuen Versuch aus); Issue bleibt offen. Ein bewusster
  Wiederholversuch derselben SHA geht nur auf dem Server mit `GZ_FORCE_REDEPLOY=1`.
  `wf deploy-status failed <N> --note "deploy/prod failure: <Beschreibung>"`.

Schritt 4b entfaellt hier (der Timer hat ihn gefahren, `success` ist sein Ergebnis).

## Schritt 4b — Post-Deploy-Selbsttest (hartes Tor)

```bash
python3 .claude/hooks/prod_selftest.py
```

**Nur Exit 0 faehrt weiter.** Danach Exit 0: `wf deploy-status done <N>`. Exit ≠ 0:
`wf deploy-status failed <N> --note "Selftest Exit <code>: <Befund>"`, dann eskalieren.

⚠️ Bekannte Blindstelle: Der Selbsttest misst `HEAD~1..HEAD`. Ist der letzte Commit auf
`origin/main` eine Doku-Aenderung einer parallelen Sitzung, meldet er „docs-only —
uebersprungen" und Exit 0, obwohl Backend ausgeliefert wurde. `--e2e-path`/`--workflow`
ueberstimmen das **nicht**. Bei paralleler Arbeit zusaetzlich von Hand belegen: Code im
Prod-Checkout greppen (`git show HEAD:<datei>`), `systemctl show <unit> -p
ActiveEnterTimestamp`, `/api/health`.

## Schritt 5 — Abschluss

1. `deploy-status done`/`failed` ist gesetzt (4b bzw. Commit-Status), erst danach der
   Abschluss: `ship-status done <N>` hat Log und Archiv bereits erledigt (`ARCHIVED=…`),
   dann entfallen `write-log`/`finish`. Nur ohne `ARCHIVED=`: `wf write-log success`,
   dann `wf finish`
2. Ergebnis-Kommentar ans Issue: was live ist, was nachgewiesen wurde, **was offen blieb**,
   abgeleitete Meldungen
3. `gh issue close <N>` — **nur** wenn 4b Exit 0 lieferte **und** wirklich alles erledigt ist.
   Bei Scheiben-Arbeit (S2 AG1..AGn) bleibt das Issue offen, bis die letzte Scheibe steht.

## Verboten

- Prod-Deploy ohne bestandenen, frischen Nachweis fuer den Zielstand
- Einen eigenen Freigabe-Halt einbauen (Tech-Lead-Brief + `go` abwarten o.ae.) — die Kette
  laeuft autonom durch, ausser ein echtes Hard Gate scheitert
- Die Nachweis-Datei von Hand schreiben oder ihren Inhalt selbst formulieren, ohne gemessen
  zu haben
- Den lokalen Live-Server stoppen/neu starten · in laufende Systemd-Prozesse eingreifen
- „E2E bestanden" sagen ohne Staging-Verifikation
- Deploy aufschieben, „bis der Ordner sauber ist" — das Skript ist `flock`-serialisiert,
  diese Pattsituation existiert nicht

## Rollback

`docs/reference/operations_playbook.md` — dort stehen Rollback, Verdict-Ableitung
PASS/PARTIAL/FAIL/SKIP und der Detailablauf.
