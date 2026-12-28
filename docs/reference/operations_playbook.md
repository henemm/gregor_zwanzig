# Operations-Playbook — ausgelagerte Mechanik

Diese Datei bündelt die **detaillierte Mechanik** von Abläufen, deren *Prinzip* in
`CLAUDE.md` steht. `CLAUDE.md` bleibt schlank (Prinzip + Verweis), die Schritt-für-Schritt-
Details stehen hier — bei Bedarf gezielt nachlesen.

---

## Tote trips-Ablage archivieren und löschen (#1708 Scheibe C)

`users/<id>/trips/` bzw. `users/<id>/trips.TOT-legacy-1250-nicht-lesen/` ist seit #1250
Scheibe 7a (2026-07-15) durch `briefings/` abgelöst und seit #1708 Scheibe A/B
produktivcodeseitig ohne Leser/Schreiber. `scripts/cleanup_1708c_dead_trips.py` sichert
(tar.gz) und löscht diesen Alt-Bestand je Wurzel — Dry-Run per Default, `--execute` schreibt
zuerst ein Backup, danach erst die Löschung:

```bash
python3 scripts/cleanup_1708c_dead_trips.py --root <users_root>              # Dry-Run
python3 scripts/cleanup_1708c_dead_trips.py --root <users_root> --execute    # Backup + Löschung
```

`prod_selftest.py` prüft in Phase 5 (`check_dead_trips_guard`), ob unter
`/var/lib/gregor/users/*/` noch ein `trips`- oder `trips.TOT-legacy-…`-Ordner existiert, und
läuft bei **jedem** Prod-Deploy. Daraus folgt eine verbindliche Reihenfolge — die Prod-Löschung
ist ein **manueller** Schritt, der vor dem ersten Deploy mit scharfer Phase 5 liegen muss,
sonst schlägt der erste Selftest-Lauf nach dem Merge fehl:

1. **lokal** bereinigen — `data/users/*/trips/` im eigenen Worktree-Checkout
   (`--root data/users --execute`), unabhängig von Prod/Staging.
2. **Staging** validieren — Cleanup-Lauf gegen `/var/lib/gregor-staging/users` ausführen und
   Ergebnis (0 verbleibende Ordner) verifizieren.
3. **Prod-Cleanup** (manuell, **vor** dem eigentlichen Deploy-Schritt): `sudo -n python3
   scripts/cleanup_1708c_dead_trips.py --root /var/lib/gregor/users --execute` ausführen,
   Ergebnis verifizieren.
4. Erst danach `deploy-gregor-prod.sh` ausführen — der darin laufende Selftest trifft mit
   scharfer Phase 5 auf bereits bereinigten Bestand und meldet PASS.

**Rollback:** Jeder `--execute`-Lauf schreibt vor der Löschung ein `tar.gz`-Backup nach
`backup_dir / cleanup-1708c-<timestamp>.tar.gz` (Default `backup_dir`:
`users_root.parent / .backups`). Wiederherstellen mit `tar xzf <backup_path> -C <ziel>`.

Details (Muster-Liste statt Positivliste, Konten-Check vs. informative Zeit-Warnung,
Idempotenz): Spec `docs/specs/modules/fix_1708_c_tote_ablage_loeschen.md`.

---

## E2E-Verifikation (`/e2e-verify`) — Detailablauf

Die echte "funktioniert es wirklich"-Verifikation läuft **nach** dem Push gegen die
Staging-Umgebung (`https://staging.gregor20.henemm.com`) — **nie** durch einen lokalen
Neustart des Live-Servers (auf dieser Maschine = Produktion). Siehe Issue #339.

**Gesamtablauf:** Branch pushen → PR mit grüner CI-Ampel mergen (PO-go 2026-08-05,
s. „Liefer-Workflow" unten) → ~5 Min Staging-Auto-Deploy abwarten →
`/e2e-verify` (gegen Staging) → `deploy-gregor-prod.sh` → Post-Deploy-Selftest (Issue #564) → Issue close.

**Schritte in `/e2e-verify`:**

1. Smoke gegen Staging (`/` + `/api/health`)
2. Scope bestimmen (frontend-only vs. backend/full-stack)
3. frontend-only → `staging-validator` Agent prüft alle ACs aus der Spec via Playwright; schreibt den Nachweis mit `verified_commit` + `staging_verdict`
4. backend/full-stack → Test-Trip auf Staging, Mail nur ins Test-Postfach `gregor-test@henemm.com` (über die Plus-Adresse `gregor-test+<tag>@henemm.com` eines Wegwerf-Nutzers, die nackte Adresse scheitert an `email_taken`; Werkzeug `staging_mail_pruefen.py`), IMAP-Prüfung
5. Nachweis in `.claude/e2e_verified/<sha>.json` — **eine Datei je Stand** (commit-benannt), mit `verified_commit`, `staging_verdict` und strukturierten Findings pro AC

Basis-URL für Browser-Checks via `GZ_SVELTE_BASE` (Default Staging):
```bash
GZ_SVELTE_BASE=https://staging.gregor20.henemm.com \
  uv run python3 .claude/hooks/e2e_browser_test.py browser --check "Feature" --url "/"
```

`deploy-gregor-prod.sh` liest den Nachweis für den Zielstand (`.claude/e2e_verified/<sha>.json`)
und blockiert den Prod-Deploy als Hard Gate, wenn keiner vorliegt, `verified_commit` nicht passt
oder `staging_verdict` nicht mit `VERIFIED` beginnt (Issue #521).

**Seit Fix #1382 (2026-07-26):**

- Gesucht wird **ausschließlich** die commit-benannte Datei — es gibt keinen Rückfall mehr auf eine
  einzelne Sammeldatei. Fehlt der Nachweis für den Zielstand, sagt das Gate genau das, statt einen
  fremden alten Stand zu nennen.
- Fünf unterscheidbare Meldungen: kein Nachweis · nicht bestanden · zu alt · **Zielstand von einer
  Parallelsitzung weitergeschoben** (nennt die dazwischen geänderten Dateien und zwei Auswege) ·
  Datei passt nicht zu ihrem Namen.
- Der Zielstand darf als volle Kennung, Kurzform oder `origin/main` übergeben werden — alle drei
  ergeben denselben Nachweis-Pfad.
- Wird ein Pfad **ausdrücklich** übergeben (`--e2e-path`), ist er maßgeblich; es wird dann kein
  Vorgänger-Stand gesucht.
- Trifft die Vorgänger-Suche auf einen Nachweis, der **nicht bestanden** ist, blockiert sie —
  sie läuft nicht mehr daran vorbei zu einer älteren bestandenen Basis.

---

## Frontend-Browser-Gate (Issue #1558) — Detailablauf

Berührt der committete Scope `frontend-only` oder `full-stack`, ruft `staging_gate.py
--write-verdict` selbst `.claude/hooks/e2e_frontend_browser_gate.py` auf (Modul-Pfad
`staging_gate.FRONTEND_GATE_PATH`) — nach der Scope-Berechnung, aber **bevor** die Attestation
geschrieben wird. Ohne diesen bestandenen Lauf entsteht keine Datei in `.claude/e2e_verified/`.

**Was passiert:** die sechs Kernseiten `/`, `/trips`, `/trips/new`, `/compare`, `/compare/new`,
`/locations` werden in einem echten Chromium (Playwright, headless) gegen die übergebene
Basis-URL (`GZ_VALIDATION_URL`, Default Staging) geladen. Gesammelt werden ausschließlich
`console(type == "error")` und `pageerror` — Warnungen zählen nicht. Eine erreichte
Anmeldemaske gilt NICHT als bestandene Kernseite (`unauthenticated_reason()`, Fix #1307).

**Bei Fehlschlag:** keine Attestation, `write_verdict()` endet mit Exit 1 — kein Prod-Deploy
für diesen Stand.

**Fail-Grenze** — bewusst zwei verschiedene Ausgänge:
- Gate-Modul selbst nicht ladbar (Import-/Syntaxfehler) → Warnung, der Aufruf läuft durch — ein
  kaputter Wächter darf nie die Ursache sein, dass niemand mehr ausliefern kann.
- Nachweis nicht erbringbar (Playwright fehlt, Staging nicht erreichbar, Anmeldung scheitert,
  Zugangsdaten `GZ_VALIDATOR_USER`/`GZ_VALIDATOR_PASS`/`GZ_AUTH_USER`/`GZ_AUTH_PASS` fehlen,
  Konsolenfehler auf einer Kernseite) → blockiert.

**Attestation:** bei bestandenem Lauf trägt `.claude/e2e_verified/<sha>.json` zusätzlich das
Feld `frontend_pages_checked` mit den geprüften Pfaden.

**Notausgang: `GZ_SKIP_FRONTEND_BROWSER_GATE=1`** (exakt `1`, sonst greift er nicht).

Zwei Gates, zwei Schalter — das ist Absicht, keine Redundanz:

| Variable | wirkt auf | Folge |
|---|---|---|
| `GZ_SKIP_E2E_GATE=1` | `gate_check()` (Mode B, **Deploy**-Check) | flüchtig: ein Deploy geht durch |
| `GZ_SKIP_FRONTEND_BROWSER_GATE=1` | `write_verdict()` (Mode A, **Browserlauf**) | dauerhaft: es entsteht eine Attestation |

`GZ_SKIP_E2E_GATE` wirkt auf den Browserlauf **nicht**. Bis 2026-08-08 stand hier das Gegenteil —
eine aus Plausibilität abgeleitete, nie nachgemessene Annahme. Aufgefallen ist sie, als der
Wächter defekt war und jede Frontend-Auslieferung blockierte, also im schlechtesten Moment.

Wer den Browserlauf überspringt, erzeugt ein **dauerhaftes** Artefakt. Damit es keinen Nachweis
behauptet, den es nie gab, trägt die Attestation dann statt `frontend_pages_checked` das Feld:

```json
"frontend_browser_gate": "UEBERSPRUNGEN via GZ_SKIP_FRONTEND_BROWSER_GATE=1"
```

Dasselbe Feld markiert den Fall „Gate-Modul nicht ladbar" (`NICHT GELAUFEN`). Eine Attestation
ohne beide Felder und ohne `frontend_pages_checked` stammt aus der Zeit vor dem Gate.

Die Blockade-Meldung des Gates nennt die Variable selbst — im Notfall muss die Antwort dort
stehen, wo man sie sucht, nicht in diesem Dokument.

### Zugangsdaten: DREI Quellen, nicht zwei (2026-08-08)

**Bei einer Blockade zuerst hier nachsehen — nicht in der `.env` des Arbeitsordners.**
Die Staging-Instanz hat **eigene** Anmeldedaten der Anwendung: gleicher Benutzername,
anderes Passwort. Gemessen gegen `POST /api/auth/login`: die `.env` des Arbeitsordners
liefert **401** `invalid credentials`, die Staging-`.env` **200** mit `gz_session`-Cookie.
Genau daran blockierte das Gate am 2026-08-08 **jede** Frontend-Auslieferung.

| Ebene | Variablen | Quelle |
|---|---|---|
| vorgeschaltete nginx-Schranke | `GZ_VALIDATOR_*` | `.claude/validator.env` |
| Anmeldung der Anwendung, Ziel **Staging** | `GZ_AUTH_*` | `/home/hem/gregor_zwanzig_staging/.env` |
| Anmeldung der Anwendung, sonst | `GZ_AUTH_*` | lokale `.env` |

**`GZ_USER_ID` ist davon unabhängig und hat seit #2151 Scheibe B keine Voreinstellung mehr**
(vorher automatisch `"default"`). Ohne gesetzte `GZ_USER_ID` legt der Go-Server beim Start kein
Seed-Konto an — bereits existierende Nutzerordner unter `data/users/` bleiben davon unberührt.
Gesetzt wird sie aktuell nur in `frontend/e2e/ci-stack.sh` (Wert `admin`, aus `ci.yml`).

**`.env.tpl` (#2163, 2026-11-01):** listet alle 21 Secret-Namen als Kommentarzeilen („1Password-Eintrag noch anzulegen"). Wer ein neues Secret in Code oder Deploy einführt, trägt den Namen dort ein; die Drift-Ratsche `tests/unit/test_env_tpl_secret_drift.py` schlägt sonst an.

Der Staging-Pfad steht als Modul-Attribut `e2e_frontend_browser_gate.STAGING_ENV_PATH`
und ist per Umgebungsvariable **`GZ_STAGING_ENV_PATH`** überschreibbar. Rangfolge:
bereits gesetzte Umgebungsvariable > Staging-`.env` (nur bei Staging-Ziel) >
`.claude/validator.env`/lokale `.env`. Dieselbe Quelle nennen die Playwright-Staging-Specs
(`frontend/e2e/issue-1093-compare-layout-crash.spec.ts:21-22`).

**Playwright gegen Staging (#2961, seit 2026-11-12):** Specs, Setups und Configs mit Ziel Staging
lesen Zugangsdaten nur noch über `ausUmgebung()` aus `frontend/e2e/stagingZugang.ts` — es gibt
**keinen** Rückfallwert mehr. Fehlt eine Variable, bricht der Lauf mit ihrem Namen ab. Benötigt
werden je nach Spec: `GZ_VALIDATOR_USER`/`GZ_VALIDATOR_PASS` (nginx-Schranke, Alternative
`E2E_USER`/`E2E_PASS`), `GZ_AUTH_USER`/`GZ_AUTH_PASS` (App-Anmeldung), sowie für die fest
angelegten Staging-Testkonten `GZ_E2E_BUNDLE_I_PASS`, `GZ_E2E_675_PASS`, `GZ_E2E_774_PASS` und
`GZ_MOBILE_AUDIT_PASS`. Wegwerf-Konten, die ein Test selbst anlegt und löscht, bekommen ein
zufälliges Passwort. Der isolierte CI-Stack (`frontend/e2e/ci-stack.sh`) arbeitet unverändert mit
festen Testwerten.

### Blockade lesen: die Meldung sagt, wo das Problem liegt

Vier unterscheidbare Ausgänge. **„Anmeldung abgelehnt" ist etwas anderes als
„zurückgeleitet auf die Anmeldemaske"** — wer beides gleichsetzt, hält einen generell
kaputten Anmeldeweg für den Beleg, dass ein falsches Passwort erkannt wurde (dieser
Fehlschluss ist am 2026-08-08 passiert):

| Meldung | Wo suchen |
|---|---|
| „Zugangsdaten fehlen (…)" | Variablen nicht gesetzt — `.claude/validator.env` bzw. Staging-`.env` |
| „Anmeldung nicht durchführbar — …" | technisch: Staging langsam/unerreichbar, Anmeldemaske umgebaut |
| „Anmeldung abgelehnt — … (HTTP 401 auf /login)" | **falsches Passwort**: Staging-`.env` gegen die Anwendung abgleichen |
| „keine angemeldete Kernseite — … Anmeldemaske" | Sitzung greift nicht durch (Cookie, Weiterleitung) |

Die Ablehnung kommt im Browser als `POST 401` auf die Route **`/login`**
(SvelteKit-Form-Action), **nicht** auf `/api/auth/login` — Letzteres ist der Weg der
Go-API und blieb als fest verdrahteter Wächter still. Erkannt wird deshalb allgemein
jede fehlgeschlagene POST-Antwort während der Anmeldung.

**Was die Tests NICHT bewachen:** sie belegen die *Quelle* der Anmeldedaten, nicht ihre
*Gültigkeit*. Wird das Staging-Passwort gedreht, ohne die Datei nachzuziehen, bleibt die
Kern-Suite grün und das Gate blockiert trotzdem — sichtbar nur an „Anmeldung abgelehnt".

Details, Acceptance Criteria, Grenzen: Spec `docs/specs/modules/feat_1558_frontend_browser_gate.md`.

---

## Post-Deploy-Selftest (Issue #564) — Detailablauf

Nach jedem Prod-Deploy erfolgt eine automatische Nachverifikation gegen Produktion — ohne
Playwright (kein Risiko für echte Sessions), stattdessen via Commit-Attestation, Health-Check
und parallele HTTP-Probes auf alle aus der Staging-Verifikation bekannten AC-Pfade.

**Ablauf (integriert in `/7-deploy`):**

1. Commit-Attestation: für `git HEAD` muss ein bestandener Nachweis vorliegen — entweder exakt (`.claude/e2e_verified/<HEAD>.json`) oder über einen Vorgänger-Stand, der bestanden **und** frisch ist **und** dessen Zuwachs bis HEAD reine Dokumentation ist (seit #1382 dieselbe Bedingung wie im Deploy-Gate). Fehlt beides bei ausgeliefertem Programmcode, blockiert der Selbsttest (löst #564 AC-5 teilweise ab)
2. Health-Check: `https://gregor20.henemm.com/api/health` muss HTTP 200 + `status=ok` antworten. Seit #3854 (2026-12-13) liefert `/api/health` `commit` und `webauthn_rpid` nur mit Header `X-GZ-Status-Token`; der Selbsttest braucht daher `GZ_STATUS_TOKEN` (Umgebung oder `.env`) und bricht ohne ihn mit FAIL ab. Ohne Token gibt es nur den Kurzstatus, der für die Prüfung nicht reicht.
3. AC-Attestation: pro Staging-Finding (max 5 parallel) HTTP GET auf entsprechende Prod-URL (erwartet 200 oder 302; ein 302 auf `/login` gilt seit Fix #1353 NICHT mehr als inhaltlicher Nachweis, s.u.)
4. Bericht: Markdown-Tabelle in `docs/artifacts/<workflow>/prod-selftest.md` mit pro-AC-Status
5. Exit-Code: 0 = alle ACs bestätigt (PASS), alle ACs übersprungen (docs-only), alle Probes auf den Login-Redirect gelaufen (`SKIPPED_AUTH_REDIRECT`) oder auf die Anmelde-Schranke gelaufen (`SKIPPED_AUTH`); 1 = Mismatch/Fehler
6. Bot-Menü-Check (#3219, Phase 4): `getMyCommands` gegen `BOT_COMMANDS` geprüft, eigenes Zeitlimit 12 s, bis zu 3 Versuche (Pausen 2 s und 4 s). Wiederholt wird nur bei Zeitüberschreitung, Netzfehler, HTTP 429 oder 5xx. Schlimmster Fall: ca. 42 s Laufzeit. Ein falsches Menü, HTTP 401/404, unlesbare Antwort oder `ok:false` ist FAIL ohne Wiederholung.

**Verdict-Ableitung:**

- **PASS:** alle PASS-Findings bestätigen sich in Produktion
- **PARTIAL:** mind. ein PASS-Finding fehlt oder ist unerreichbar in Produktion
- **FAIL:** Commit-Mismatch oder Health unreachable
- **SKIPPED_ALL:** reiner Doku-Deploy (Scope `docs-only`) — dann wird ohne Nachweis übersprungen. Bei ausgeliefertem Programmcode **ohne** Nachweis wird seit #1382 blockiert statt übersprungen
- **UNREACHABLE** (#3219, nur Bot-Menü-Check): Telegram ist nach 3 Versuchen stumm. Das Bot-Menü ist dann weder bestätigt noch widerlegt — nie PASS, nicht blockierend (Exit 0). Fazit-Zeile: „Telegram nicht erreichbar (nach 3 Versuchen) – Bot-Menü nicht belegt, keine Regression belegt“. Das ist kein Beweis für eine Regression; bei Bedarf Telegram-Erreichbarkeit separat prüfen.
- **SKIPPED_AUTH** (Sammelstatus, #1367): Mischung aus Redirects und direkten Abweisungen durch die Anmelde-Schranke (je Probe `SKIPPED_AUTH_REQUIRED`). Wie `SKIPPED_AUTH_REDIRECT` zählt er zur Exit-0-Menge und ist kein inhaltlicher Prod-Nachweis.
- **SKIPPED_AUTH_REDIRECT** (Fix #1353): ALLE geprobten Findings landeten unauthentifiziert auf `302 → /login`. Der Selbsttest läuft ohne Login — ein Auth-Redirect ist strukturell nicht per unauth-GET beweisbar, kein Defekt. Zählt zur Exit-0-Menge, blockiert den Deploy also nicht, ist aber **kein Ersatz für die Staging-Verifikation**: Es wurde in Prod kein einziger AC inhaltlich bestätigt, nur die Anmelde-Schranke gesehen.

**Schutzwirkung:** Issue-Close erfolgt nur bei Exit 0. Bei PARTIAL/FAIL wird der Bericht
untersucht und ggf. Rollback eingeleitet, bevor das Issue geschlossen wird. Verhindert, dass
Issues geschlossen werden, obwohl der Deploy still fehlschlug oder der falsche Code-Stand
deployed wurde. Bei `SKIPPED_AUTH_REDIRECT` gilt „Issue-Close nur bei Exit 0" unverändert,
aber der eigentliche AC-Beweis für geschützte Endpoints bleibt Aufgabe von `/e2e-verify`
gegen Staging (Schritt 3 oben) — der Selbsttest bestätigt hier nur „Prod lebt und leitet
korrekt auf Login um", nicht „Feature funktioniert". Siehe Spec Issue #564 und #1353 für
technische Details.

**Kein Prod-Deploy aus der CI (seit #3394, henemm-infra#522):** Der CI-Job `deploy` wartet nur noch,
bis Staging den Merge-Stand hat, und macht den Staging-Smoke-Test. SSH-Zugang, Prod-Gate, Deploy,
Selbsttest und Telegram-Meldungen sind aus der CI entfernt; Produktion liefert allein der Server
per Pull-Deploy (unten) aus, der danach `prod_selftest.py` ausführt. Das Deploy-Skript ist
idempotent: Steht `deployed_commit` schon auf `origin/main`, meldet es „bereits ausgeliefert"
und startet nichts neu (Notausgang `GZ_FORCE_REDEPLOY=1`). Timer und `/70-deploy` können denselben
Stand also gefahrlos beide ausliefern (`flock` im Deploy-Skript).

---

## Liefer-Workflow — Detailablauf (PR statt Direkt-Push, PO-go 2026-08-05)

**Direkt-Push auf `main` ist abgeschafft** — `main` ändert sich nur per Pull Request,
dessen CI-Ampel (alle 6 Checks) auf dem letzten Stand grün ist. Danach in dieser Reihenfolge:

| Schritt | Was | Wie |
|---|---|---|
| 1 | Branch + PR + Merge | `git push -u origin <branch>` → `gh pr create --fill` → Ampel grün → `gh pr merge --merge --delete-branch` |
| 2 | Auto-Deploy auf Staging abwarten (~5 Min) | Cron `*/5` ruft `auto-deploy-gregor-staging.sh` |
| 3 | Staging-Validierung | siehe Definition unten |
| 4 | Prod-Deploy | `bash /home/hem/henemm-infra/scripts/deploy-gregor-prod.sh` |
| 4b | Post-Deploy-Selftest | `python3 .claude/hooks/prod_selftest.py` (Commit/Health/AC-Attestation) — nur Exit 0 fährt weiter |
| 4c | Live-Dialog SMS-Eingang (nur wenn die Spec ihn fordert) | Pflichtschritt gegen **Produktion**, weil Staging keinen SMS-Eingangsweg hat: Premium-SMS `tests/tdd/test_premium_sms_empfang_live.py` (`GZ_PREMIUM_SMS_LIVE_DIALOG=1`, #2417 AC-27), normale SMS `tests/e2e/test_3652_sms_eingang_live.py` (`GZ_SMS_LIVE_DIALOG=1`, #3652 AC-1). Beide nutzen die zweite seven.io-Nummer — **nie parallel**: der SMS-Test macht sie für seine Dauer zur bestätigten Handynummer des Prüfkontos (schlägt die Garmin-Zuordnung, AC-4) und trägt sie im `finally` wieder aus |
| 5 | Issue schließen | `gh issue close <N>` — nur wenn 4b Exit 0 (und 4c bestanden, falls gefordert) |

**Pflichtprüfung „Was ist neu“ (#4149, Epic #4120, PWA-27):** Ändert ein PR Sichtbares für Nutzer (`frontend/src/` außer Tests, Renderer und Kanal-Texte unter `src/output/` und `src/i18n/messages/*/{mail,sms,telegram}.json`), braucht er einen **neuen** Eintrag im Katalog `frontend/src/lib/i18n/messages/{de,en}/neuigkeiten.json` (nächste freie Nummer, lückenlos, DE und EN, `.satz`, `.datum`, `.kanaele`, optional `.punkt.<k>`; Alltagssprache) **oder** im PR-Text eine Zeile `Neuigkeit: keine – <Grund>`. Prüfung: `scripts/neuigkeit_pflicht.py` als Schritt im CI-Job `lint` (kein siebter Check). Bis 2027-01-04 nur Hinweis, danach roter Schritt. Zwei parallele PRs mit derselben Nummer ergeben bewusst einen Merge-Konflikt in der Katalogdatei; der zweite nimmt die nächste Nummer. `scripts/ship.py` setzt `Closes` auf die Workflow-Nummer: Vermerk und `Closes #<Issue>` im PR-Text prüfen.

Ausführlich (aus `CLAUDE.md` ausgelagert, #2640):

| Schritt | Was |
|---|---|
| 1 | Arbeitsbranch pushen: `git push -u origin <branch>` (nie direkt `main`) |
| 1b | PR eröffnen (`gh pr create --fill`), CI-Ampel abwarten — **alle 6 Checks grün** auf dem letzten Stand |
| 1c | Mergen (`gh pr merge --merge --delete-branch`) — erst damit ist `main` aktualisiert. `--delete-branch` räumt den Arbeitsbranch lokal **und** auf GitHub weg; ohne ihn wächst der Branch-Haufen wieder (20.09.: 312 lokale Branches, 278 davon Karteileichen, #1199) |
| 2 | Auto-Deploy auf Staging abwarten (~5 Min, Cron `*/5`) |
| 3 | Staging-Validierung |
| 4 | Prod-Deploy: `bash /home/hem/henemm-infra/scripts/deploy-gregor-prod.sh` |
| 4b | Post-Deploy-Selftest: `python3 .claude/hooks/prod_selftest.py` — nur Exit 0 fährt weiter |
| 5 | `gh issue close <N>` — nur wenn 4b Exit 0 |

**Ein Merge ist kein Prod-Deploy:** Produktion bekommt einen Stand erst mit `/e2e-verify`-Nachweis (`scripts/ci_prod_gate.sh` → `PROD_GATE=open`). Dann liefert der Server-Timer aus, sobald der Nachweis als Git-Note vorliegt (Pull-Deploy, unten), oder Schritt 4 (`/70-deploy`) direkt vom Server (#2047 S2, #3289). Die CI liefert seit #3394 nicht mehr aus.

**Seitenleiste (#2873, 2026-11-27):** Die Plan-Ansicht des Plugins zeigt den Liefer-Stand aus zwei Feldern, die `/70-deploy` setzt: `ship-status` (Push/PR/Merge, Schritt 1) und `deploy-status` (Prod, Schritte 2 bis 4b; bei reiner Doku-/Werkzeug-Änderung `done` mit Notiz). Werte `running`, `done`, `failed`; jeder Aufruf trägt die Issue-Nummer. Die Projekt-Einstellung `deploy:` in `openspec.yaml` (Deploy-Skript, Selftest, Rollback-Verweis, `autonomous: true`) sagt der Leiste, dass Claude selbst deployt; ohne sie zeigt sie den Deploy als „nicht eingerichtet“. Ablauf und Befehle: `.claude/commands/70-deploy.md`.

### Pull-Deploy: Server liefert Prod selbst aus (#3289, ADR-0129)

Damit ein Ticket auch von einer Sitzung außerhalb des Servers (iMac, Cloud) bis live läuft,
liefert der Server Prod selbst aus, sobald `origin/main` einen gültigen Nachweis trägt.

**Nachweis-Transport.** `staging_gate.py --write-verdict` schreibt den Nachweis wie bisher
nach `.claude/e2e_verified/<sha>.json` und hängt ihn danach byte-gleich als Git-Note
`refs/notes/e2e-verified` an den Commit; die Notes-Ref wird ohne Force nach `origin`
gepusht (bei abgelehntem Push bis zu 3 Versuche mit frischem Fetch, fremde Notes bleiben).
Scheitert das, Exit ≠ 0 („Nachweis … NICHT veröffentlicht“): der Nachweis gilt als nicht
erbracht. `GZ_E2E_PUBLISH=0` schaltet nur das Veröffentlichen ab und ist für Tests bestimmt
(`tests/conftest.py` setzt es für jeden Test; Tests pushen nie nach GitHub).

**Holen auf dem Server.** `scripts/ci_prod_gate.sh` ruft vor dem Gate
`scripts/e2e_nachweis_holen.py <repo>` auf: Notes-Ref holen, für `origin/main` und seine
letzten 40 Vorfahren die Note als `.claude/e2e_verified/<sha>.json` ablegen, nur wenn
`verified_commit` der Note zum Commit passt (fail-closed, inhaltsgleiche Datei bleibt
unberührt). Gate, Vorfahren-Regel (#1382) und Selbsttest sind unverändert. Timer und
`/70-deploy` sehen damit denselben Nachweis.

**Timer.** `henemm-infra/scripts/pull-deploy-gregor-prod.sh`, Cron `*/5`, eigenes `flock`,
Log `/home/hem/backups/pull-deploy-gregor-prod.log`:

| Lage | Verhalten | Heartbeat |
|------|-----------|-----------|
| `origin/main` == `deployed_commit` (`.claude/last_prod_deploy.json`) | nichts | ja |
| Gate `closed` (Nachweis fehlt) | Logzeile „wartet auf Nachweis für <sha>“, beim nächsten Lauf neu prüfen | ja |
| Gate `open` | `deploy-gregor-prod.sh`, danach `prod_selftest.py` | — |
| Deploy und Selbsttest bestanden | Commit-Status `deploy/prod` = `success` (Beschreibung mit Live-SHA) | ja |
| Deploy oder Selbsttest gescheitert | Status `failure`, **ein** Claude-MQ-Alarm `high` je SHA (`infra` → `gregor`), Exit ≠ 0, kein erneuter Versuch für diese SHA | nein |
| SHA ist schon gescheitert (Statusdatei) | nichts, kein neuer Alarm | nein |

Heartbeat nur bei fachlich sauberem Lauf (Readiness-Regel); solange eine SHA gescheitert ist,
bleibt er aus und BetterStack meldet den Ausfall zusätzlich. Ein neuer Stand auf `main` hebt
die Sperre auf.

**Notausgänge.** `GZ_FORCE_REDEPLOY=1 bash /home/hem/henemm-infra/scripts/pull-deploy-gregor-prod.sh`
versucht eine gescheiterte SHA bewusst erneut. Der direkte Weg vom Server
(`deploy-gregor-prod.sh` + `prod_selftest.py`) bleibt erlaubt; Doppel-Deploy mit dem Timer ist
unschädlich (`flock`, idempotent über `last_prod_deploy.json`). `GZ_SKIP_E2E_GATE`
öffnet den Timer nicht.

**Rückmeldung an die Sitzung.** Außerhalb des Servers deployt `/70-deploy` nicht selbst,
sondern fragt `gh api repos/henemm/gregor_zwanzig/commits/<sha>/status` nach `deploy/prod`:
`success` = live und Selbsttest Exit 0 → Issue schließen; `failure` → Befund ans Issue, der
Alarm kam bereits vom Server. `/e2e-verify` läuft dort über den festen Prüfzugang
`ssh henemm-pruefen` (henemm-infra#487) im Staging-Checkout `~/gregor_zwanzig_staging`.

Wird ein Push nach `main` abgewiesen, ist das die Branch-Protection, kein Fehler. Ein PR ersetzt NICHT die Staging-Validierung — die Ampel bewacht Code-Gesundheit, Staging bewacht Verhalten.

**Wer liefert aus (PO-Vorgabe 2026-10-30):** PR, Merge und Deploy liegen bei Claude — nie „Du: mergen" an den PO. Die Vorlage von `/60-validate` aus dem Plugin agent-os-openspec sagt „Merge, PR bleiben beim PO"; das ist für dieses Projekt **bewusst überstimmt**. Die Plugin-Vorlage liegt außerhalb des Repos und bleibt unverändert, hier gilt die Projekt-Doku.

**Verboten bei E2E/Deploy:** lokalen Live-Server stoppen/neustarten · Sammel-Versand über alle Trips (nur Test-Trip) · „E2E bestanden" ohne Staging-Verifikation sagen. **Issue-Close nur bei Selftest-Exit 0.**

### CI-Ampel & Merge-Regel

Die 6 GitHub-Actions-Checks (`test` · `lint` · `go-test` · `svelte-check` · `frontend-test` · `e2e`) sind die **CI-Ampel**.

- **Merge-Regel (PFLICHT):** Ein PR wird nur gemerged, wenn alle 6 Checks auf seinem letzten Stand grün sind. Fremde Rote auf der Basis: erst die Basis grün ziehen oder den Befund belegt (Commit-/Log-Nachweis) einer anderen Session zuordnen und in #1196 buchen — nie stillschweigend „auf Rot obendrauf" mergen.
- **Wird `main` trotzdem rot:** Drive-to-green hat Vorrang vor neuer Feature-Arbeit.
- **Branch-Protection ist aktiv (seit 2026-11-08, #2858):** `main` verlangt die 6 Checks (`test` · `lint` · `go-test` · `svelte-check` · `frontend-test` · `e2e`), gilt auch für Admins, kein Force-Push, kein Löschen; keine Reviews (Ein-Personen-Projekt). Ein Direkt-Push wird von GitHub abgewiesen. Den Schalter verwaltet Claude (`gh api repos/henemm/gregor_zwanzig/branches/main/protection`), nie der PO.

Ratschen-Pflege (`ci_tdd_excludes.txt`, `ci_e2e_specs.txt`, Aufnahmefilter): `docs/reference/gates_und_ratschen.md`.

**Seit #2142 zusätzliche Pflicht-Voraussetzung vor Schritt 4:** `GZ_CORE_SHARED_SECRET`
(≥32 Zeichen, identischer Wert in beiden Prozessen) muss von Hand in der `.env` **beider**
Umgebungen (Staging **und** Produktion) eingetragen sein, **bevor** der neue Stand live geht.
Fehlt die Variable, beendet sich die Go-API beim Start (Fail-Fast), und der Python-Core
weist ohne gesetztes Geheimnis jede Anfrage außer `/health` mit `503` ab. Siehe
`docs/adr/0062-python-core-authentifiziert-gegenueber-go.md`.

**Seit #2961** nimmt der Python-Core nur Anfragen mit erwartetem Host-Header an
(`localhost`, `127.0.0.1`, `::1`, in Tests `testserver`), sonst `400`. Trägt
`GZ_PYTHON_CORE_URL` einen anderen Hostnamen, muss er in `GZ_CORE_ALLOWED_HOSTS`
(kommagetrennt) stehen.

**Seit #2961** prüfen Postausgang (STARTTLS) und Posteingang (IMAPS) das
Zertifikat samt Hostnamen. Ausnahme ohne Schalter: Steht als `GZ_SMTP_HOST`/
`GZ_IMAP_HOST` wörtlich `localhost` oder eine Loopback-IP, wird nicht geprüft
(Info-Logzeile „Mail-TLS zu Loopback-Ziel …"). Jeder andere Name braucht ein
gültiges, passendes Zertifikat — sonst scheitern Versand bzw. Befehlseingang.

**Seit #2159** gilt dasselbe Geheimnis auch für die internen Go-Endpunkte
(`/api/internal/premium-sms-learn`, `/api/internal/telegram-connect`): Der Python-Core
sendet es als `X-GZ-Core-Auth`; ohne Geheimnis auf Go-Seite antworten sie `503`, bei
fehlendem/falschem Header `401`. Der SMS-Leser hält bei 401/403/503 seinen Lesezeiger.
Die Go-Basis-URL liest Python aus `GZ_GO_API_URL` (Default `http://localhost:8090`, im
Python-`/health` als `go_api_url` sichtbar). Prod braucht keinen Eintrag; Staging muss
`GZ_GO_API_URL=http://localhost:8091` in `/home/hem/gregor_zwanzig_staging/.env` setzen
(sonst adressiert Staging-Python die Produktions-Go-API auf 8090).

**Seit #2272 zusätzliche Pflicht-Voraussetzung vor Schritt 4:** `GZ_PUBLIC_HOST` muss vor
dem Prod-Deploy dieses Fixes zusätzlich in `/home/hem/gregor_zwanzig/.env`
(`https://gregor20.henemm.com`) und in `/home/hem/gregor_zwanzig_staging/.env`
(`https://staging.gregor20.henemm.com`) eingetragen sein — dieselbe Variable, die die
Go-API bereits seit #2200/#2130 liest, jetzt zusätzlich vom Python-Core (`GZ_PUBLIC_HOST`,
`env_prefix="GZ_"`, `src/app/config.py`) konsumiert. Anders als Go (Prod-Default) reagiert
der Python-Core fail-closed: Fehlt die Variable, lässt er in Trip-Report-Mails und
Telegram-Antworten den Host-/Link-Anteil ersatzlos weg, statt auf die Produktionsadresse
zurückzufallen. Siehe `docs/specs/modules/public_host.md`.

`systemctl restart` allein **reicht nie** — `deploy-gregor-prod.sh` macht `flock-Lock → hart
auf origin/main syncen (Daten unberührt, WIP gesichert) → Go-Binary bauen → Frontend bauen →
alle 3 Services restarten → Smoke-Test`. Ohne diesen vollen Lauf entsteht Code-Drift, den
`check-gregor20.sh` als BetterStack-Alert meldet (siehe Issue #113). Das Script ist
**parallel-session-sicher**: es blockiert nicht mehr bei „dirty" Arbeitsbaum und serialisiert
gleichzeitige Deploys über `flock`. Schritt 4 darf daher aus jeder Session jederzeit laufen.

### Deploy-Geheimnisse an main binden (#2961, Stand #3394)

`ci.yml` gibt dem `GITHUB_TOKEN` nur Leserechte (`permissions: contents: read`), alle Actions
sind auf Commit-SHAs gepinnt, Geheimnisse gehen per `env:` in die Schritte (nie per `${{ }}`
in den Shell-Text).

**Seit #3394 (henemm-infra#522) braucht die CI keinen Zugang zum Server mehr.** Der SSH-Deploy
aus der CI ist entfernt, Produktion liefert allein der Pull-Deploy auf dem Server. Damit
entfallen die vier Secrets `DEPLOY_SSH_KEY`, `DEPLOY_USER`, `DEPLOY_HOST`, `DEPLOY_KNOWN_HOSTS`
(Environment `production`) und die Telegram-Secrets `HENEMM_DEPLOY_BOT_TOKEN`/`HENEMM_DEPLOY_CHAT_ID`
(Repository); sie werden nach dem Merge gelöscht. Auf dem Server entfallen der Schlüssel
`ci-deploy-gz-2026-11` in `~hem/.ssh/authorized_keys` und `ci-ssh-dispatch.sh` (henemm-infra#522).

**Was bleibt:** Environment `production` mit Deployment-Branch-Regel „nur `main`"; der Job
`deploy` trägt `environment: production`, weil dort `STAGING_BASIC_AUTH` für den Staging-Smoke-Test
liegt (ein Workflow auf einem anderen Branch kommt nicht heran). `STAGING_BASIC_AUTH` =
`GZ_STAGING_VALIDATOR_USER:…PASS` aus `/etc/henemm/secrets.env`; nach einer Rotation dort auch
dieses Secret neu setzen (`gh secret set STAGING_BASIC_AUTH --env production < datei`).

**Seit #3854** liest der CI-Warteschritt den Staging-Commit aus `/api/health` nur mit dem Secret
`GZ_STATUS_TOKEN` (Header `X-GZ-Status-Token`). Fehlt es, bleibt `commit` leer und der Schritt
scheitert sichtbar.

**Geheimnis-Suche:** Der Job `lint` prüft den ausgecheckten Stand mit gitleaks in fester
Version (`.gitleaks.toml`, eigene Regel für Hex-Passwörter). Ein Platzhalter-Geheimnis in
einem neuen Test braucht einen eigenen, pfad- und wertgenauen Ausnahme-Eintrag dort.

### Was zählt als „Staging-validiert"?

Mindestens diese Checks gegen `https://staging.gregor20.henemm.com`:
- HTTP-Smoke: `/` antwortet `200` oder `302`, `/api/health` antwortet `200`
- Eine geänderte Funktion manuell durchgeklickt (oder via Playwright für UI-Features)
- Bei Mail-Änderungen: Test-Mail aus dem Scheduler triggern und IMAP-Verifikation
- Bei Scheduler-Änderungen: `last_run`-Status im Endpoint geprüft

### Ausnahme: Reine Doku-/Tooling-Änderungen

Wenn der Push **ausschließlich** `.md`-Dateien, `docs/`, `.claude/`-Inhalte (Hooks/Agents/
Commands), `.gitignore` o. ä. verändert hat — **keinen Code in `src/`, `api/`, `internal/`,
`frontend/`, `cmd/`** — dann:
- Schritt 3 (Staging-Validierung) entfällt
- Schritt 4 (Prod-Deploy) entfällt, **wenn** der Code-Drift-Monitor (`check-gregor20.sh`)
  noch keinen Alert auslöst (Drift-Schwelle > 1h gegenüber `mtime(gregor-api)`)

Im Zweifel: trotzdem deployen, dann ist der Drift-Monitor auf jeden Fall ruhig.

---

## Parallele Sessions — Detailablauf

Für Parallelarbeit eine isolierte Arbeitskopie anlegen:

```bash
bash .claude/tools/gz-workspace new <name>   # isolierter Klon unter $GZ_WS_ROOT (Default /home/hem/gz-workspaces) auf Branch ws/<name>
bash .claude/tools/gz-workspace list         # alle Workspaces mit Branch + uncommitted-Zähler
bash .claude/tools/gz-workspace clean <name> # entfernen (nur wenn sauber; --force erzwingt)
```

Danach `cd` in den Workspace und dort eine NEUE Claude-Session starten. Für Frontend-Arbeit
dort `cd frontend && npm ci`. Jeder Workspace ist voll isoliert (eigenes `.git`/Index, eigene
Dateien, eigener Workflow-State); die Klon-Objekte sind gehardlinkt (platzsparend). Hauptrepo
und andere Workspaces bleiben unberührt.

**Selbst-Isolierung (automatisch):** Erkennt der Session-Wächter eine zweite Sitzung im selben
Ordner, ruft Claude unaufgefordert `EnterWorktree` auf und arbeitet in der isolierten Kopie
weiter — kein Beenden oder Neustart nötig, der Nutzer muss nichts tun.

**Ein Projektordner = höchstens eine Claude-Session gleichzeitig.** Jede Session liefert
**unabhängig** aus, Integrationspunkt ist `origin/main` — erreicht ausschließlich per PR mit
grüner Ampel. **Verboten:** Deploy aufschieben „bis der Ordner sauber ist".

### Token-Budget (aus `CLAUDE.md` ausgelagert, #2640)

**Kontext ist die teuerste Ressource (gemessen 2026-08-15).** 67 % des Token-Verbrauchs sind
Wieder-Einlesen von Kontext, nicht erzeugter Text; Anfragen jenseits 200k Kontext machten 41 %
der Anfragen und **66 % des Verbrauchs** aus. Daraus folgt, **unabhängig von der Auslastung**:

- **Nach jedem abgeschlossenen Ticket `/clear`** — nicht erst, wenn es eng wird. Bei neuem Thema selbst vorschlagen.
- **Bash-Aufrufe bündeln.** Jeder Aufruf ist ein voller Durchlauf mit dem gesamten bisherigen Kontext; drei zusammengehörige Kommandos in einem Aufruf kosten ein Drittel.
- **Breit suchen heißt delegieren.** Fan-out-Suchen an einen Explore-Agenten geben — dessen gelesene Dateien landen nicht im Hauptkontext.
- **Gezielt lesen** (`limit`/`offset`), nicht ganze Dateien „zur Sicherheit". Eine einmal gelesene Datei wird bei **jedem** folgenden Schritt erneut bezahlt.

`context_budget_guard.py` (UserPromptSubmit-Hook) macht das sichtbar: ab 180k Kontext erscheint
bei jeder Nutzereingabe eine `⚑`-Zeile mit Kontextgröße und bisherigen Sitzungskosten, ab 260k
mit der Aufforderung, `/clear` **selbst** vorzuschlagen. Darunter schweigt er. Er blockiert nie.

**Arbeitsumgebung (Stand 27.11.2026, #3460).** Sitzungen laufen in herdr, auf dem Server und
auf dem iMac (Quelle: `henemm-infra`, `herdr/README.md`); Cloud-Sitzungen kommen hinzu. Ein
`/clear` löst nur der Mensch bzw. die Sitzung selbst aus: der Guard oben schlägt es vor, die
Übergabe an eine frische Sitzung geht über `workflow.py handoff` (`80-workflow.md`). Ein
automatisches `/clear` nach der Fußzeile (`herdr.auto_clear` in `openspec.yaml`, #467) ist
**nicht** als Ist-Zustand belegt (Befehl `workflow.py autoclear` liegt nicht im Repo, sondern
im Plugin `agent-os-openspec`); nicht darauf verlassen, `/clear` nach Ticketende selbst
vorschlagen.

### Abschluss einer parallelen Session — NIE „ich warte auf die andere Session"

Jede Session liefert **unabhängig** aus. Kein Warten aufeinander, keine Koordination über den
geteilten Baum. Der Integrationspunkt ist `origin/main`, nicht der lokale Ordner:

1. **Isoliert arbeiten** (Workspace/Worktree) — erzwingt der Session-Wächter ohnehin.
2. **Grün?** Im eigenen Branch committen, dann `git fetch origin && git rebase origin/main`,
   dann nach `main` pushen. Git serialisiert gleichzeitige Pushes selbst; bei Ablehnung erneut
   rebasen und pushen.
3. **Staging** aktualisiert sich automatisch (~5 Min, eigener Klon) → gegen Staging validieren.
4. **Production ausliefern:** `bash /home/hem/henemm-infra/scripts/deploy-gregor-prod.sh` —
   **aus jeder Session jederzeit gefahrlos.** Ein `flock` serialisiert gleichzeitige Deploys
   (zweiter Aufruf wartet kurz und liefert dann den aktuellen `origin/main`-Stand). Das Script
   hängt **nicht mehr** am Zustand des geteilten Arbeitsbaums.

**Die eine Regel, die das sicher macht:** Nach `main` wird nur Grünes (staging-validiert)
gepusht — `main` ist immer auslieferbar. Dann darf ein Deploy auch frisch gepushte Arbeit einer
anderen Session mitnehmen.

**Verboten:** Ein Deploy aufschieben, „bis der gemeinsame Ordner sauber ist" oder „bis die
andere Session fertig ist". Diese Pattsituation existiert nicht mehr — der Deploy bringt den
Code hart auf `origin/main` (untracked Live-Daten unberührt, echte uncommittete WIP wird vorher
als stash-Commit + `deploy-safety/*`-Tag gesichert).

### WIP-Sicherung: zwei Stellen, ein Muster (#2047)

Der Haupt-Checkout `/home/hem/gregor_zwanzig` wird nur noch vom Prod-Deploy hart auf
`origin/main` zurückgesetzt. Er sichert uncommittete getrackte Arbeit vorher ab:

| Wo | Skript | Tag-Präfix |
|---|---|---|
| Prod-Deploy | `henemm-infra/scripts/deploy-gregor-prod.sh:149-161` | `deploy-safety/<UTC-Zeitstempel>` |

Bis #2047 resettete zusätzlich der CI-Schritt „Staging-Verdict schreiben (CI smoke)" bei
jedem Merge nach `main`. Seit Scheibe 2 (2026-10-06) gibt es diesen Schritt nicht mehr: der
CI-Job `deploy` schreibt kein Verdict und führt kein `git reset` aus. Stattdessen läuft
`scripts/ci_prod_gate.sh` auf dem Server-Checkout: `git fetch`, dann
`staging_gate.py --check --expected-commit origin/main`, Ausgabe `PROD_GATE=open|closed`.
Seit #3394 ruft nicht mehr die CI dieses Skript auf, sondern der Pull-Deploy
(`henemm-infra/scripts/pull-deploy-gregor-prod.sh`) und `/70-deploy`; bei `closed` wartet der
Timer auf den Nachweis. `scripts/wip_safety.sh` bleibt als eigenständiges Skript erhalten.

**Wiederherstellen:**

```bash
git -C /home/hem/gregor_zwanzig tag --list 'deploy-safety/*'   # Sicherungspunkte auflisten
git -C /home/hem/gregor_zwanzig stash apply <TAG>              # zurückholen
```

Die Meldung des Deploy-Laufs nennt den fertigen Befehl bereits.

**Drei Eigenheiten, die man kennen muss:**

- `git stash create`, **nicht** `stash push` — der Arbeitsbaum wird mit anderen Sessions
  geteilt und darf sich durch die Sicherung nicht bewegen. Der Tag verankert das Objekt,
  sonst sammelt die GC es ein.
- **Untrackte Dateien sind nicht abgedeckt** — beabsichtigt: `git reset --hard` fasst sie
  ebenfalls nicht an, die Abdeckung ist deckungsgleich mit dem Schaden.
- **Schlägt die Sicherung fehl, bricht der Deploy ab, bevor der Reset läuft.** Ein roter
  Deploy kann also bedeuten: „hier lag ungesicherte Arbeit". Zeigt ein
  gleichnamiger Tag auf *dasselbe* Objekt, gilt die Arbeit als gesichert und der Lauf geht
  weiter — nur bei abweichendem Objekt wird abgebrochen.

`scripts/wip_safety.sh` ist eigenständig aufrufbar (`bash scripts/wip_safety.sh <repo-dir>`)
und durch `tests/test_wip_safety.py` gegen echte Wegwerf-Repos abgesichert.

---

## Betrieb: Monitoring, Pre-Test-Validierung, Session-Artefakte (aus `CLAUDE.md` ausgelagert, #2640)

- **Production:** https://gregor20.henemm.com — Systemd (`gregor-python.service`, `gregor-api`, `gregor-frontend`)
- **Staging:** https://staging.gregor20.henemm.com — Systemd (`gregor-python-staging`, `gregor-api-staging`, `gregor-frontend-staging`)
- **Infrastruktur-Repo:** `henemm/henemm-infra`. Server-Infos und Monitoring: `~/.claude/CLAUDE.md`.

**Monitoring:** extern über `henemm-infra/check-gregor20.sh`. Status-Endpoint `/api/scheduler/status` (Port 8090) — pro Job `next_run`/`last_run`, seit #2155 S2 nur noch mit Header `X-GZ-Status-Token` (Env `GZ_STATUS_TOKEN`) erreichbar. **PFLICHT bei neuen Services/Schedulern:** `last_run`-Tracking im Status-Endpoint — kein Job ohne Observability.

**Pre-Test-Validierung:** Vor jeder Testaufforderung an den User `python3 .claude/validate.py` (Syntax + Import geänderter Python-Dateien + Server-Startup); danach `--clear`. **NIEMALS „teste es" ohne vorherige Validierung.**

**Session-Artefakte mit Tokens NIE weltlesbar nach /tmp** (Security #199): Cookiejars, `storageState`, Auth-Responses enthalten Session-Tokens. Verboten: `curl -c /tmp/xyz.txt` mit Default-Rechten. Stattdessen ins Session-Scratchpad (privat) schreiben ODER vorher `install -m 600 /dev/null <pfad>` bzw. `umask 077`. Playwright-`storageState` gehört nach `frontend/e2e/playwright/.auth/` (gitignored). Durchgesetzt für Bash-Schreibziele (`>`, `>>`, `tee`, `--output`) durch `.claude/hooks/tmp_redirect_gate.py` (#1688): Ziel in `/tmp`/`/var/tmp`/`/dev/shm` außerhalb `/tmp/claude-<uid>/` wird blockiert; Testausgaben gehören ins Scratchpad.

---

## Betriebs-Backup der Nutzerdaten und Restore (#2145)

Nicht zu verwechseln mit den Snapshots des Pre-Edit-Hooks `data_schema_backup.py` (weiter
oben) — die greifen nur am Entwicklerrechner vor Schema-Edits. Der folgende Abschnitt
beschreibt die **Betriebs**-Sicherung der Produktivdaten fremder Nutzer.

### Was gesichert wird

| | |
|---|---|
| Quelle | `/var/lib/gregor` (Prod) und `/var/lib/gregor-staging` — beide Datenwurzeln seit #1595 |
| Wann | **täglich 3:00**, Cron des Users `hem`, `henemm-infra/scripts/backup.sh` |
| Lokal | `/home/hem/backups/gregor-data_<datum>.tar`, nur die jüngste Nacht (henemm-infra#467); Stände bis Ende 12.2026 enden auf `.tar.gz` (henemm-infra#228) |
| Off-site | restic, verschlüsselt, auf den Heimserver über Tailscale (`100.109.86.22:8010`, seit henemm-infra#516/#517; WireGuard abgebaut), **append-only** |
| Mitgesichert | Server-Config und alle `.env`-Dateien der Projekte |
| Überwachung | BetterStack-Heartbeat 451531 „Backup (täglich)", Periode 24 h + 2 h Toleranz |

Der Heartbeat wird **nur** gepingt, wenn lokales *und* Off-site-Backup durchliefen — und
sonntags zusätzlich der Restore-Test. „Backup ok" heißt hier also *wiederherstellbar*, nicht
bloß *geschrieben*. Bleibt der Ping aus, alarmiert BetterStack.

### RPO und RTO

- **RPO (maximaler Datenverlust): 24 Stunden.** Ein Ausfall um 2:59 verliert einen Tag
  Nutzerarbeit — Trips, Orte, Empfänger, Kontoänderungen. Bis 2026-09-08 waren es 7 Tage.
- **RTO Datenrückholung: unter 2 Minuten**, gemessen im Restore-Test (27 MB über VPN,
  entschlüsseln und entpacken).
- **RTO Gesamtwiederherstellung: geschätzt 15–30 Minuten** — Dienste stoppen, Baum ersetzen,
  Rechte richten, Dienste starten. **Nicht durchgespielt**; nur die Datenrückholung ist
  nachgewiesen. Wer das belastbar braucht, muss es einmal auf Staging fahren.

### Wiederherstellen (Ernstfall)

Der Restore-Test unten macht die Schritte 1–3 bereits nachweislich; für den Ernstfall
kommen nur Dienststopp und das Ersetzen des Baums dazu.

**Prod-Neustart-Sperre (#3998):** Aus einer Claude-Sitzung blockt der Hook `prod_restart_gate.py`
jedes `systemctl stop/restart/kill/…` auf `gregor-api`, `gregor-python`, `gregor-frontend`. Für einen
gewollten Eingriff (Restore, Rollback) dem Befehl `PROD_NEUSTART=ja ` voranstellen, wie in Schritt 4.
Die reguläre Auslieferung über `deploy-gregor-prod.sh` ist nicht betroffen.

```bash
# 1. Snapshot suchen (als root, restic-Zugangsdaten liegen in /etc/henemm/restic.env)
sudo bash -c 'set -a; . /etc/henemm/restic.env; set +a; restic snapshots --tag offsite'

# 2. Zurückholen — NIE direkt über den Live-Baum, immer erst daneben
sudo bash -c 'set -a; . /etc/henemm/restic.env; set +a; \
  restic restore <snapshot-id> --target /var/tmp/restore'

# 3. Archiv entpacken und ansehen, BEVOR irgendetwas ersetzt wird
#    Endung .tar, bei Ständen bis Ende 12.2026 .tar.gz; `tar xf` (ohne z) kann beides
sudo tar xf /var/tmp/restore/home/hem/backups/gregor-data_<datum>.tar -C /var/tmp/restore
sudo ls /var/tmp/restore/var/lib/gregor/users     # sind alle Nutzer da?

# 4. Erst jetzt Dienste stoppen und den Baum ersetzen
PROD_NEUSTART=ja sudo systemctl stop gregor-python gregor-api gregor-frontend
sudo mv /var/lib/gregor /var/lib/gregor.kaputt-$(date -u +%FT%TZ)
sudo mv /var/tmp/restore/var/lib/gregor /var/lib/gregor
sudo systemctl start gregor-python gregor-api gregor-frontend
```

**Den defekten Baum verschieben, nicht löschen.** Er ist der einzige Träger dessen, was seit
dem letzten Backup entstanden ist, und die einzige Grundlage für die Frage, was überhaupt
kaputtging.

### Ablage entfernter unbestätigter Anmeldungen (#2961, ADR-0115)

Neben `users/` liegt in jeder Datenwurzel (`/var/lib/gregor`, `/var/lib/gregor-staging`) das
Verzeichnis **`.entfernt-unbestaetigt/`**. Dorthin verschiebt die Go-API (per Rename, Rechte
bleiben) den Kontoordner einer unbestätigten Anmeldung, wenn eine neue Registrierung dieselbe
Adresse übernimmt oder der Reaper sie räumt (Token seit mehr als 24 h abgelaufen). Behandelt
werden nur Ordner ohne Nutzinhalte (Positivliste: `user.json`, `sessions.json`,
`email_verification.json`, `password_reset.json`, leere `locations/`, `gpx/`,
`weather_snapshots/`); jeder andere Ordner bleibt stehen, das Journal zeigt dann
`reaper: WARNUNG unbestaetigte Anmeldung <kennung gekürzt>*** hat Nutzinhalte — bleibt stehen`.

- **Name:** `<kennung>-<UTC-Zeitstempel>`, z. B. `u-1a2b3c4d-20261113T020000Z`.
- **Aufbewahrung:** 30 Tage, danach entfernt der Reaper den Eintrag endgültig. Die Ablage liegt
  in der Datenwurzel und wird damit vom täglichen Backup oben mitgesichert.
- **Unsichtbar:** kein Loader (Go-Nutzerliste, Adress-Eindeutigkeit, Scheduler, Python-Core)
  liest außerhalb von `users/`.

**Zurückholen** (als `claude-gregor`, Dienst darf laufen; nur wenn unter der Kennung kein neues
Konto existiert):

```bash
ls /var/lib/gregor/.entfernt-unbestaetigt/
test ! -e /var/lib/gregor/users/<kennung> && \
  mv /var/lib/gregor/.entfernt-unbestaetigt/<kennung>-<zeitstempel> /var/lib/gregor/users/<kennung>
```

Das Konto ist danach unverändert wieder da (unbestätigt). Bestätigt der Inhaber seine Adresse
nicht, räumt der Reaper es nach Ablauf erneut; ggf. vorher per Resend einen neuen Link schicken.
Hält inzwischen ein neues Konto dieselbe Adresse, entsteht ein Bestandsduplikat — dann den Ordner
in der Ablage lassen und den Fall einzeln klären.

### Restore-Test

`sudo bash /home/hem/henemm-infra/scripts/restore-test-gregor.sh` — läuft sonntags automatisch
aus `backup.sh`, jederzeit auch von Hand. Er holt den jüngsten Off-site-Snapshot zurück,
entschlüsselt und entpackt ihn in ein temporäres Verzeichnis (das in jedem Ausgang wieder
verschwindet) und prüft:

1. Ist der Snapshot jünger als 48 h?
2. Lässt er sich entschlüsseln und entpacken?
3. Ist **jedes** Nutzerverzeichnis des Live-Baums enthalten, mit mindestens 80 % seiner
   Dateien? Der Prozentsatz lässt Zuwachs seit dem Backup zu, nicht Verlust.
4. Sind alle wiederhergestellten JSON-Dateien parsebar?

Punkt 3 ist der eigentliche Zweck. Ein Archiv, das ein Nutzerverzeichnis verloren hat, bleibt
groß und besteht jede Größenschwelle — genau der Fehler aus henemm-infra#184. **Überschreibt
nichts**, Staging bleibt unberührt.

Stand 2026-09-08: bestanden, 4 Nutzer, 320 JSON-Dateien. Die Fangkraft ist gegengeprüft — mit
einem gelöschten Nutzerverzeichnis und einer beschädigten JSON-Datei wird der Test rot.

---

## Daten-Schema-Reworks — Anti-Pattern-Codebeispiele

Prinzip (steht in `CLAUDE.md`): **Read-Modify-Write mit Merge — bestehendes Objekt laden, nur
explizit veränderte Felder überschreiben, Rest erhalten.** Niemals Replace (Client-unbekannte
Felder gehen sonst verloren). Seit #3092 gilt das auch im Go-Store für Trip und Ortsvergleich: `SaveTrip` und `SaveComparePreset` übernehmen dem Modell unbekannte Top-Level-Felder aus der Datei (`internal/store/raw_merge.go`). Hintergrund: BUG-DATALOSS-GR221 (#102), 3 von 4 Stages verloren.

**Schema-relevante Dateien** (aus `CLAUDE.md` ausgelagert, #2640): `src/app/models.py`,
`src/app/trip.py`, `src/app/loader.py`, `internal/model/*.go`, `internal/store/store.go` — Edits
lösen automatisch den Pre-Snapshot-Hook `data_schema_backup.py` aus (tar.gz nach `.backups/`,
Retention 20). Jede Persistenz-Änderung braucht Migration + Roundtrip-Test.

**Anti-Pattern (verboten):**

```python
# Edit-Handler baut neues Objekt aus UI-State und ueberschreibt Persistenz
updated = Trip(id=tid, name=name_input.value, stages=ui_stages)
save_trip(updated)  # Felder die UI nicht kennt sind weg!
```

```go
// Backend Replace statt Merge
var trip model.Trip
json.Decode(r.Body, &trip)
store.SaveTrip(trip)  // existing.aggregation, .display_config etc. weg!
```

Hintergrund: BUG-DATALOSS-GR221 (Issue #102). Bei einem früheren Refactor gingen 3 von 4
Stages des GR221-Trips verloren — das Recovery war nur möglich, weil GPX-Dateien zufällig in
einem Stash überlebt haben.

**Pflicht-Workflow im Detail:**

1. **Pre-Snapshot:** Hook `data_schema_backup.py` erstellt automatisch ein tar.gz von
   `data/users/` nach `.backups/data-pre-rework-<ts>.tar.gz` bevor eine Schema-Datei editiert
   wird (Retention: 20 Stück). **Achtung (Audit 2026-10-21):** in `.claude/settings.json` ist der
   Hook nicht eingetragen — „automatisch" gilt nur, falls das Plugin ihn verdrahtet. Manueller
   Aufruf und Hintergrund: `docs/reference/gates_und_ratschen.md` → „Aktive Hooks".
2. **Migration mit Test:** Bei Feldumbenennung/-removal: Migration-Skript schreiben +
   Roundtrip-Test (load alt → migrate → load neu → assert keine Daten-Diff)
3. **Post-Verifikation:** Nach Deploy alle Trips/Locations/Subscriptions im Frontend laden,
   Stage-/Waypoint-Counts gegen Pre-Snapshot vergleichen
4. **Bei Datenverlust:** Sofortiges Rollback aus `.backups/`, Root-Cause in
   `docs/project/known_issues.md` dokumentieren

---

## Sperrdateien `briefings/*.json.lock` (#2158, ADR-0083)

Neben jeder Trip-/Compare-Preset-Datei liegt eine Sperrdatei `<id>.json.lock`, die Go und
Python per `flock` teilen. Sie ist **keine Nutzerdatei**: Listen filtern nur `*.json`, Export
und `scripts/cleanup_1708c_dead_trips.py` überspringen `*.lock`. Beim Sichten von
`briefings/` also nicht als Datenrest werten. (Der ADR trifft keine Aussage zum Löschen von
Hand — nicht ohne Not anfassen; `flock` gilt nur auf lokalem Dateisystem.) Dauert eine
Sperre über ~5 s, antwortet die API mit 503 + `Retry-After`. Seit #2961 räumt Go beim
Freigeben eine Sperrdatei ab, neben der keine `<id>.json` steht (unbekannte Kennung, Löschung),
mit denselben Schutzregeln wie #2237 (nur wenn der `flock` sofort frei ist); eine Sperrdatei
ohne `.json` ist danach nur noch ein Rest aus Python-Zugriffen oder älteren Ständen.

## Mengenbremsen je Nutzer (#2961, ADR-0114)

Testnachricht, Sofort-Versand, Ortsauflösung, GPX-Upload, Wettervergleich, Etappenwetter und
Vorschauen sind je Nutzer gebremst (429 mit `Retry-After`, Grenzen in `api_contract.md`
Abschnitt 0.6). Admins und `GZ_QUOTA_EXEMPT_USER_IDS` sind ausgenommen, im Fixture-Modus (CI-Stack)
sind die Bremsen aus, auf Staging (`GZ_ENV=staging`) gelten die zehnfachen Grenzen — E2E-Läufe und
Validator-Werkzeuge brauchen dort keinen Ausnahme-Eintrag. Der Zustand liegt im Arbeitsspeicher;
ein Neustart setzt ihn zurück.

## Abruf-Kontingent: Verbrauch und Drosselung diagnostizieren (#2961, ADR-0117)

Das Open-Meteo-Tageskontingent (9000 Einheiten, UTC-Tag) teilt sich in drei Klassen:
Zeitplan-Versand und Alarm-Prüfungen (ADR-0075), **interaktive** Abrufe (Sofortvergleich,
Etappenwetter, Vorschauen, `/api/forecast`; global bis 70 % = 6300, je Nutzer 1500) und
**manuelle** (Handversand und Antwort-Befehle aller Kanäle, `user_manual`; global bis 90 % = 8100,
je Nutzer 1500). Ein manueller Versand bucht seine Obergrenze vorab und bekommt den Rest
zurück; passt sie nicht mehr, wird nichts abgerufen und nichts zugestellt (Web 429
`kontingent_erschoepft`, Befehl: kurze Kontingent-Antwort).

1. **Gesamtbild:** `GET /api/scheduler/status` (Maschinen-Token) → `forecast_budget`:
   `calls_today`, `interactive_calls_today`, `interactive_budget`, `interactive_throttled`,
   `manual_calls_today`, `manual_budget`, `manual_throttled`, `max_user_calls`,
   `users_over_fair_share`. `manual_throttled: true` heißt: heute keine Handversände und
   Antwort-Befehle mit neuem Abruf mehr; Zeitplan-Briefings und Alarme laufen weiter. `interactive_throttled: true` heißt: niemand bekommt
   heute mehr neue interaktive Abrufe, nur Cache-Daten; Briefings und Alarme laufen weiter.
2. **Wer verbraucht:** Admin-Oberfläche bzw. `GET /api/admin/users` →
   `open_meteo_calls_today`, `open_meteo_interactive_calls_today` und
   `open_meteo_manual_calls_today` je Konto. Im Python-Log
   (`journalctl -u gregor-python`) steht einmal je Tag und Konto
   `Nutzer <xy***hash> stellt n von m interaktiven Abrufen heute (mehr als 50 %)`; die maskierte
   Kennung ist zwei Zeichen plus die ersten acht Stellen von SHA-256 der Kennung (zum Abgleich
   lokal nachrechnen, nie die Kennung ins Ticket schreiben).
3. **Rohdaten:** `data/diagnostics/forecast_budget.json` (`calls`, `interactive_calls`,
   `manual_calls`, `active_users`) und `data/users/<id>/diagnostics/forecast_budget.json`
   (`calls`, `interactive`, `manual`, `interactive_warned`). Nur lesen; der Zähler gehört allein dem Python-Core
   (ADR-0076).
4. **Nutzer meldet „Kontingent aufgebraucht":** das ist die 429/der Hinweis aus ADR-0117. Er löst
   sich um Mitternacht UTC. Eine Ausnahme für einzelne Konten gibt es bewusst nicht; wird die
   Grenze im Normalbetrieb erreicht, Sockel bzw. Schwelle per ADR anpassen, nicht im Code
   umgehen.

## Beschädigte `briefing_slots.json` / `briefing_log.json` (#2231)

Ist die Versand-Vermerk-Datei (`briefing_slots.json`) oder das Versandprotokoll
(`briefing_log.json`) eines Nutzers unlesbar, repariert der nächste Sammellauf das selbst:
die kaputte Datei wird byte-identisch als `<datei>.corrupt-<UTC-Zeitstempel>` im selben
Nutzerverzeichnis beiseitegelegt, eine neue gültige Datei (Vermerke mit Marker
`rebuilt_from_log_at`) entsteht, und eine ERROR-Logzeile nennt beide Pfade. Das Versandprotokoll
dient dabei als Zeuge gegen Doppelversand. Die `.corrupt-*`-Dateien bleiben zur Ursachenanalyse
liegen und werden nicht automatisch gelöscht; sie sind keine Nutzerdaten-Reste. Manuelles
Reparieren ist nicht nötig. Lock-freie Leser reparieren nie (sie antworten weiter fail-closed).
Spec: `docs/specs/modules/fix_2231_slot_reparatur.md`.

Der Ortsvergleich führt seinen Vermerk getrennt in `briefing_slots_compare.json` (#1777; Teil des
Datenexports, wird beim Löschen des Nutzers erfasst). Ein Speicherfehler dort lässt nur den
betroffenen Vergleich als fehlgeschlagen zählen, nicht den ganzen Lauf.

---

## Testdaten-Cleanup (`data/users`) — Detailablauf (#1133)

Einmaliges Ops-Script gegen Test-Residuen, die vor dem Fix in #1133
(`get_data_dir()` respektierte `_DATA_ROOT`/`GZ_DATA_DIR` nicht) in den echten
`data/users/`-Baum geschrieben wurden. Läuft **pro Host** (Prod, Staging),
als User `claude-gregor`:

```bash
uv run python3 scripts/cleanup_1133_testdata.py            # Dry-Run (Default): nur Löschplan
uv run python3 scripts/cleanup_1133_testdata.py --execute   # führt Backup + Löschung aus
```

**Immer zuerst den Dry-Run lesen**, bevor `--execute` läuft. Das Script ist
idempotent (bereits gelöschte Pfade werden übersprungen, kein Fehler bei
wiederholtem Lauf).

**Positivliste (bleibt unangetastet):**
- Prod: `admin`, `default`, `henning`, `steffi`
- Staging: `default`

**Backup:** tar.gz des kompletten Vor-Zustands unter `.backups/` vor jeder
Löschung, ohne Retention-Limit (dauerhaft aufbewahrt).

Details (In-User-Musterbereinigung, Root-Cause-Fix, Adversary-Verlauf):
Spec `docs/specs/_archive/modules/issue_1133_testdata_cleanup.md`, Root-Cause-Eintrag
`docs/project/known_issues.md` → `BUG-1133-TESTDATA`.

---

## Null-Listenfelder in Trip-/Compare-Preset-Dateien heilen (#1244)

Bestandsdateien, die vor dem Fix in Issue #1244 angelegt wurden, können für `corridors`,
`stages`, `stage[].waypoints` bzw. `corridors`, `location_ids`, `empfaenger` noch `null` statt
`[]` auf der Platte tragen (der Loader heilt das seit dem Fix zwar fail-soft beim Lesen, die
Datei selbst bleibt aber kaputt, bis sie einmal neu geschrieben wird). Läuft **pro Host** (Prod,
Staging), als User `claude-gregor`, gegen `data/users`:

```bash
uv run python3 scripts/migrate_1244_null_lists.py --root data/users              # Dry-Run (Default)
uv run python3 scripts/migrate_1244_null_lists.py --root data/users --execute    # Backup + Schreiben
```

**Immer zuerst den Dry-Run lesen.** Das Script ist idempotent — ein zweiter Lauf über bereits
migrierte Daten erzeugt einen leeren Plan und schreibt nichts. Backup: tar.gz nach
`.backups/migrate-1244-<timestamp>.tar.gz` vor jedem `--execute`-Lauf.

**Exit-Codes:**

| Code | Bedeutung |
|------|-----------|
| 0 | Erfolg — inkl. leerem Plan beim idempotenten Wiederholungslauf |
| 1 | `--root` existiert nicht/kein Verzeichnis, oder Backup fehlgeschlagen |
| 2 | Teilerfolg — mindestens eine Datei nicht lesbar/parsebar und/oder nicht schreibbar (Details in den `ERROR`-Zeilen der Ausgabe) |

Details (Read-Modify-Write-Prinzip, Feldliste, Adversary-Findings): Spec
`docs/specs/_archive/modules/fix_1244_null_list_fields.md`.

---

## Compare-Metrik-Auswahl auf Größe+Auswertung umstellen (#1373 S2 Scheibe B)

Bestandsdateien, die vor dieser Lieferung angelegt wurden, tragen
`display_config.active_metrics` (Compare-Preset, `kind=vergleich`) noch als
Liste von Anzeige-Schlüsseln (`["temp_max_c", "temp_min_c"]`). Ab dieser
Lieferung wird nur noch das neue Format geschrieben
(`[{"metric_id": "temperature", "aggregation": "max"}, ...]`) — das Altformat
bleibt dauerhaft lesbar, aber nicht mehr geschrieben (Begründung, Restrisiken:
`docs/specs/modules/feat_1373_s2b_metrik_speicherformat.md`). Läuft **je Host**
(zuerst Staging, danach Produktion), als User `claude-gregor`, **nach**
erfolgreichem Deploy (`deploy-gregor-prod.sh` bringt Go, Python und Frontend
im selben Lauf auf denselben Commit — es gibt keinen Zwischenzustand
„schreibt neu, liest alt", zu sequenzieren ist nur die Migration selbst):

```bash
uv run python3 scripts/migrate_1373_compare_active_metrics_format.py --root data/users              # Dry-Run (Default)
uv run python3 scripts/migrate_1373_compare_active_metrics_format.py --root data/users --execute    # Backup + Schreiben
```

**Immer zuerst den Dry-Run lesen.** Das Script ist idempotent — ein zweiter
Lauf über bereits migrierte Daten erzeugt einen leeren Plan und schreibt
nichts. Backup: tar.gz nach `.backups/migrate-1373-<timestamp>.tar.gz` vor
jedem `--execute`-Lauf. Read-Modify-Write: nur `display_config.active_metrics`
ändert sich, alle anderen Felder (auch dem Skript unbekannte) bleiben
erhalten. Touren (`kind=route`) und unbekannte Alt-Einträge bleiben
unverändert stehen — die Umstellung ist eine Formatänderung, keine
Bereinigung.

**Warnung — Rollback nach Migrationsstart ist NICHT gefahrlos:** Der alte
(vor dieser Lieferung eingesetzte) Auflöser `resolve_enabled_metrics()` prüft
Mitgliedschaft eines Elements in einem Dict und wirft bei einem
Neuformat-Objekt `TypeError: unhashable type: 'dict'` — der komplette
Vergleichs-Mailversand für das betroffene Preset bricht dann ab, nicht nur
eine einzelne Metrik fällt weg. Sobald die Migration gegen einen Host
gelaufen ist, darf der Code-Commit auf diesem Host nicht mehr ohne Weiteres
zurückgerollt werden.

**Exit-Codes:**

| Code | Bedeutung |
|------|-----------|
| 0 | Erfolg — inkl. leerem Plan beim idempotenten Wiederholungslauf und beim reinen Dry-Run |
| 1 | `--root` existiert nicht/kein Verzeichnis, Backup fehlgeschlagen, oder mindestens ein Preset konnte nicht geschrieben werden (Details in den `Error:`-Zeilen der Ausgabe) |

**Verifikationsanker (gemessen am Produktionsbestand 2026-07-26):** 3
Produktions-Vergleiche mit sowohl Höchst- als auch Tiefsttemperatur in der
Auswahl, 1 mit gefühlter Tiefsttemperatur. Nach der Migration müssen es
weiterhin vier eigenständige, getrennte Einträge sein — keiner darf mit
einem anderen verschmelzen (die Falle: `temp_max_c` und `temp_min_c` teilen
sich dieselbe `metric_id` `"temperature"` und unterscheiden sich nur in der
`aggregation`).

Details (Read-Modify-Write-Prinzip, Restrisiken R1/R2, AC-Zuordnung): Spec
`docs/specs/modules/feat_1373_s2b_metrik_speicherformat.md`.

---

## Eingefrorene Kurzform-Kind-Metriken bereinigen (#2454)

Verbrauchte Einmal-Migration (Bestand in Staging und Produktion bereinigt). Das
Skript `migrate_2454_derived_children.py` ist mit #3277 entfernt: es las die
Kanal-Ebenen der Anzeige-Einstellung, die seit #3277 keine Wirkung mehr haben
(Tabelle „Was steht wo“ ist die einzige Quelle). Fassung und Regeltabelle: Spec
`docs/specs/bugfix/bug_2454_kurzform_gefuehlte_temperatur.md` und Git-Historie.

---

## Profil-Ampel aus Bestandsdaten (#2792 S1b)

Ergänzt je Trip/Vergleich unter `<root>/<uid>/briefings/*.json` `display_config.ampel`
(Vorlage aus `preset_name` bzw. `profil`, grünes Fenster aus `corridors` mit `mark`,
Rückfall `ideal_ranges`), setzt `horizons` auf alle Tage und schaltet bei CAPE-Auswahl
Gewitter an. Nur berichtet, nie verändert: Δ-Bereiche (`notify` ohne `mark`),
`sms_threshold` (seit #4023 beim Speichern verworfen und per Datenlauf `migrate_3277_altfelder.py` entfernt), eigene Vorlagen (`metric_presets.json`); Alarmfelder bleiben unberührt.
Reihenfolge: nach S1a (Lese-Code), vor S1c. **Erst Staging, dann Prod**, je Host zuerst
den Probelauf lesen, dann `--execute`:

```bash
uv run python3 scripts/migrate_2792_profil_ampel.py --root /var/lib/gregor-staging/users            # Staging, Probelauf
uv run python3 scripts/migrate_2792_profil_ampel.py --root /var/lib/gregor-staging/users --execute  # Staging, Sicherung + Schreiben
uv run python3 scripts/migrate_2792_profil_ampel.py --root /var/lib/gregor/users                    # Prod, Probelauf
uv run python3 scripts/migrate_2792_profil_ampel.py --root /var/lib/gregor/users --execute          # Prod, Sicherung + Schreiben
```

Sicherung `.backups/migrate-2792-<uid>-<timestamp>.tar.gz` (Briefings + `metric_presets.json`).
Geschrieben wird je Datei unter der Sperre `<id>.json.lock` (wie Go und Python-Kern,
ADR-0083), atomar per Temp-Datei + `os.replace`, Dateirechte bleiben. Wurde eine Datei
zwischen Planung und Schreiben geändert, bleibt sie unangetastet (`Error:`-Zeile, Exit 1):
Lauf wiederholen. Wiederholbar: vorhandene Ampel-Teile werden nie überschrieben,
unveränderte Dateien nicht geschrieben. Neu geschriebene Dateien tragen Python-Format:
Go-Escapes wie `<` werden zum Zeichen `<`; Go und Python laden beides als denselben
Wert (JSON-Semantik gleich). Regeln (Klemm-Regel, Metrik-Zuordnung): Spec
`docs/specs/modules/feat_2792_s1_profil_ampel.md` §4.

---

## Vorlagen-Zeithorizonte entfernen (#2794 S3a)

Entfernt aus jedem Metrik-Eintrag jeder eigenen Vorlage (`<root>/<uid>/metric_presets.json`) den Schlüssel `horizons` (fehlend = alle Tage); alle anderen Felder bleiben unverändert. **Nur bei gestoppter `gregor-api` ausführen** (Prod und Staging je Dienst), erst Probelauf lesen, dann `--execute`:

```bash
uv run python3 scripts/migrate_2794_preset_horizons.py --root /var/lib/gregor-staging/users            # Staging, Probelauf
uv run python3 scripts/migrate_2794_preset_horizons.py --root /var/lib/gregor-staging/users --execute  # Staging, Sicherung + Schreiben
uv run python3 scripts/migrate_2794_preset_horizons.py --root /var/lib/gregor/users                    # Prod, Probelauf
uv run python3 scripts/migrate_2794_preset_horizons.py --root /var/lib/gregor/users --execute          # Prod, Sicherung + Schreiben
```

Sicherung als `tar.gz` je Nutzer; Sperre und atomares Schreiben wie `migrate_2792_profil_ampel.py`; wiederholbar (idempotent). Exit 1 = offene Dateien, Lauf wiederholen.

**Deploy-Hinweis Teil 3 von #2794:** Die Migration muss auf Staging und Produktion gelaufen sein, **bevor** der neue Vorlagen-Dialog ohne Zeithorizonte live geht. Reihenfolge je Umgebung: `gregor-api-staging` bzw. `gregor-api` stoppen, Probelauf ohne `--execute` lesen, mit `--execute` ausführen (legt vorher die Sicherung je Nutzer an), Dienst wieder starten, erst dann den Teil-3-Stand ausliefern.

---

## Altfelder entfernen (#3351)

Entfernt die zehn seit #3277 wirkungslosen Altfelder (`ALTFELDER` in `src/app/loader.py`) aus allen Abos (`<root>/<uid>/briefings/*.json`, Trip und Vergleich) auf oberster Ebene, in `display_config` und `report_config`, sowie je Eintrag aus der toten Altdatei `compare_presets.json` (wird nicht gelöscht); seit #4023 zusätzlich `sms_threshold` (`METRIK_ALTFELDER`) aus jedem Eintrag von `display_config.metrics` (Fund-Ebene `display_config.metrics`; dieses Feld allein blockiert nicht, die placements-Prüfung gilt nur für die zehn Altfelder). Alles andere bleibt unverändert (Read-Modify-Write mit Merge, ADR-0101). **Fail-closed:** ein Abo mit Altfeldern, aber ohne `display_config.placements.rows` oder `.outlook_reports` (oder unlesbar), ist BLOCKIERT; ohne `--blockierte-auslassen` endet der Lauf mit Exit 2 vor jeder Sicherung und jedem Schreiben. Lauf als Dienstnutzer, Reihenfolge **erst Staging, dann Prod**, je Umgebung Probelauf, Ausführen, Nachzählung:

```bash
# Staging (blockiertes Test-Abo bleibt bewusst unverändert)
sudo -n -u claude-gregor uv run python3 scripts/migrate_3277_altfelder.py --root /var/lib/gregor-staging/users --blockierte-auslassen               # Probelauf
sudo -n -u claude-gregor uv run python3 scripts/migrate_3277_altfelder.py --root /var/lib/gregor-staging/users --ausfuehren --blockierte-auslassen  # Sicherung + Schreiben
sudo -n -u claude-gregor uv run python3 scripts/migrate_3277_altfelder.py --root /var/lib/gregor-staging/users --nachzaehlen                       # 0 außer ausgelassenen
# Prod (fail-closed, ohne Auslassen)
sudo -n -u claude-gregor uv run python3 scripts/migrate_3277_altfelder.py --root /var/lib/gregor/users                # Probelauf
sudo -n -u claude-gregor uv run python3 scripts/migrate_3277_altfelder.py --root /var/lib/gregor/users --ausfuehren   # Sicherung + Schreiben
sudo -n -u claude-gregor uv run python3 scripts/migrate_3277_altfelder.py --root /var/lib/gregor/users --nachzaehlen  # muss Exit 0 sein
```

Sicherung je Nutzer unter `.backups/migrate-3277-<uid>-<timestamp>.tar.gz` (Standard `--backup-dir`: `<root>/../.backups`; Briefings + `compare_presets.json`), immer vor dem ersten Schreiben; scheitert sie, wird nichts geschrieben. Sperre und atomares Schreiben wie `migrate_2792_profil_ampel.py`; wiederholbar (zweiter Lauf: „Nichts zu tun“). Exit 0 fertig, 1 offene Dateien (seit der Planung geändert, Lauf wiederholen) bzw. bei `--nachzaehlen` Altfeld übrig (blockierte Abos werden getrennt ausgewiesen), 2 blockiert. Neu geschriebene Dateien tragen Python-Format (semantisch gleich). **Berichte nennen Abo-IDs und gehören nicht in Issues oder PRs**; dort nur aggregierte Zahlen. Die Nachzählung wird nach einigen Tagen Betrieb wiederholt (Abnahme #3009). Spec: `docs/specs/modules/feat_3351_altfelder_datenlauf.md`.

---

## Trip-Tempo: Fortbewegung und Grundtempo nachtragen (#3196)

Ergänzt je Trip unter `<root>/<uid>/briefings/*.json` (nur Trips, nicht Ortsvergleiche) das Feld `tempo` aus dem Altfeld `activity` (`fahrrad_15/20/25` → Rad 15/20/25 km/h, alles andere → zu Fuß 4 km/h; nie MTB oder Ski). Die Arrival-Zeiten (`arrival_calculated`) werden mit der neuen DAV-Gehzeit neu berechnet, damit die bewerteten Stunden je Wegpunkt dazu passen. `activity` und alle anderen Felder bleiben unverändert. Wiederholbar (zweiter Lauf schreibt nichts). Ausführung **nach** dem Prod-Deploy, je Umgebung erst Probelauf, dann `--execute`:

```bash
uv run python3 scripts/migrate_3196_trip_tempo.py --root /var/lib/gregor-staging/users            # Staging, Probelauf
uv run python3 scripts/migrate_3196_trip_tempo.py --root /var/lib/gregor-staging/users --execute  # Staging, Sicherung + Schreiben
uv run python3 scripts/migrate_3196_trip_tempo.py --root /var/lib/gregor/users                    # Prod, Probelauf
uv run python3 scripts/migrate_3196_trip_tempo.py --root /var/lib/gregor/users --execute          # Prod, Sicherung + Schreiben
```

Sicherung als `tar.gz` je Nutzer unter `.backups/migrate-3196-<uid>-<timestamp>.tar.gz` (Standard `--backup-dir`: `<root>/../.backups`). Sicherung kommt vor dem Schreiben; schlägt sie fehl, wird nichts geschrieben. Exit 1 = offene Dateien (zwischen Planung und Schreiben geändert), Lauf wiederholen. Die Gehzeiten aller Bestandstrips ändern sich einmalig (PO-Entscheidung 2026-11-20). Spec: `docs/specs/modules/feat_3196_trip_tempo_etappen.md`, ADR-0108.

---

## Was steht wo: Bestands-Abos ins Tabellenformat `placements` (#3157, erledigt)

Die einmalige Migration lief am 21.11.2026 auf Staging und Produktion (alle 21 Prod-Abos tragen `display_config.placements.rows`). Das Skript `scripts/migrate_3157_placements.py` und die Umrechnung `placements_from_legacy` sind mit #3237 entfernt; ein Abo ohne Tabelle liest seither die Tabelle aus seiner Grundauswahl (`services.placements.placements_aus_grundauswahl`), neue Abos bekommen sie schon bei der Anlage. Spec: `docs/specs/modules/feat_3157_migration_placements.md`, `docs/specs/modules/feat_3237_altpfad_entfernen.md`, ADR-0124.

---

## E-Mail-Bestätigung rückwirkend nachtragen (#2304, S1 aus #2271/#2146)

Einmaliger Nachtrag-Lauf, der Bestandskonten ohne `email_verified_at` (angelegt, bevor der
Self-Service-Bestätigungsflow existierte) als bestätigt markiert — Vorbereitung der künftigen
Login-Pflicht (#2271), damit niemand durch sie ausgesperrt wird. Strukturelles Vorbild:
`scripts/migrate_1219_email_verified.py`, anders als dort aber **keine** feste Positivliste,
sondern alle Konten unter `--root` ohne gesetztes Feld. Läuft **je einmal** gegen **beide**
Datenwurzeln:

```bash
uv run python3 scripts/backfill_2271_email_verified.py --root /var/lib/gregor/users            # Prod, Dry-Run (Default)
uv run python3 scripts/backfill_2271_email_verified.py --root /var/lib/gregor/users --execute   # Prod, Backup + Schreiben
uv run python3 scripts/backfill_2271_email_verified.py --root /var/lib/gregor-staging/users            # Staging, Dry-Run (Default)
uv run python3 scripts/backfill_2271_email_verified.py --root /var/lib/gregor-staging/users --execute   # Staging, Backup + Schreiben
```

**Immer zuerst den Dry-Run lesen.** Das Script ist idempotent — ein zweiter Lauf über bereits
migrierte Daten erzeugt einen leeren Plan und schreibt nichts. Backup: tar.gz des gesamten
Baums unter `--root` nach `.backups/` entsteht automatisch vor jedem `--execute`-Lauf, der
tatsächlich Konten ändert. Read-Modify-Write: nur `email_verified_at` wird ergänzt, alle
anderen Felder (Trips, Empfänger, Passwort-Hash, Passkeys etc.) bleiben unangetastet.

Details (Selbstheilung bei Magic-Link/OAuth, neue Resend-/Staging-Testweg-Endpunkte,
Acceptance Criteria): Spec `docs/specs/modules/email_verify_vorbereitung_2304.md`.

---

## „Versand gemeldet, Postfach leer" — zuerst den Empfänger nachsehen (#1847)

Diese Falle hat sich **viermal** wiederholt (#1351, #1403, #1782, #1847) und jedes Mal
Stunden gekostet, weil die Suche beim Versandcode statt beim Empfänger begann. **Die Mail
war jedes Mal zugestellt — nur in einem anderen Postfach.**

Es gibt **drei** Postfächer: `gregor-test@` (Test-/Gate-Mails), `gregor-staging@`
(`GZ_IMAP_USER` auf Staging, Eingang) und `gregor_zwanzig` (`GZ_IMAP_USER` lokal).

**Reihenfolge, die in einer Minute entscheidet:**

1. **Protokoll lesen — der Empfänger steht seit #1847 wörtlich drin:**
   ```bash
   sudo -n journalctl -u gregor-python-staging | grep "Trip report sent" | tail -3
   # Trip report sent: <Trip> (evening) via email to gregor-test@henemm.com
   ```
   Für den Ortsvergleich seit jeher analog: `grep "sent to"` →
   `Compare preset <id> sent to ['…']`.
   Nachträglich steht derselbe Wert im `briefing_log.json`-Eintrag als `mail_to`.

2. **Im genannten Postfach nachsehen**, nicht im vermuteten — und in **allen Ordnern**,
   nicht nur INBOX.

3. **Erst wenn der Empfänger stimmt und trotzdem nichts ankam**, den Versandweg untersuchen.

🔴 **Wo die Nutzerdaten wirklich liegen:** Die Staging-Datenwurzel ist
`/var/lib/gregor-staging` (systemd-Drop-in `1595-datenwurzel.conf`), **nicht**
`/home/hem/gregor_zwanzig_staging/data/` — der Ordner dort ist stillgelegter Altbestand.
Der pro Nutzer abweichende Empfänger steht in
`/var/lib/gregor-staging/users/<uid>/user.json` als `mail_to` und **überschreibt** das
globale `GZ_MAIL_TO` aus der `.env`. **Fehlt `mail_to`/`telegram_chat_id`/`sms_to` im
Profil, gibt es seit Issue #2144 KEINEN Fallback mehr auf das globale `GZ_MAIL_TO`/
`GZ_TELEGRAM_CHAT_ID`/`GZ_SMS_TO`:** der betroffene Kanal wird für diesen Nutzer sauber
übersprungen (`ChannelBlockedError` mit `reason_code` `email_no_recipient` /
`telegram_no_chat_id` / `sms_no_recipient`, protokolliert statt an eine fremde Adresse
zugestellt).

```bash
systemctl cat gregor-python-staging | grep GZ_DATA_DIR      # Wurzel feststellen
sudo -n cat /var/lib/gregor-staging/users/<uid>/user.json    # Empfänger nachsehen
```

⚠️ Ein von Hand nachgestelltes `Settings().with_user_profile(<uid>)` **ohne** gesetztes
`GZ_DATA_DIR` liest die stillgelegte Wurzel und liefert ein plausibles, reproduzierbares,
**falsches** Ergebnis. Genau daran ist die Nachmessung in #1847 zunächst gescheitert.

---

## Prod-Mail-Pfad-Nachweis: nur passiv (#1147)

**VERBOT: synthetische Sends oder Kunst-User auf Prod zur Pfad-Verifikation.**
Genau das war der 11. Vorfall (Issue #1147) — ein Kunst-User + interner
Prod-Port hat eine Test-Mail über den echten Resend-Produktivpfad an ein
Test-Postfach ausgelöst. Kunst-User wandern zudem in den Prod-Scheduler-
Fan-out und erzeugen dort Folgeschäden (Reports, Statistiken, Alert-Läufe).
Der Resend- vs. Stalwart-Pfad auf Prod darf **ausschließlich passiv**
nachgewiesen werden, nie durch einen zusätzlichen, eigens dafür ausgelösten
Versand.

**Passives Prüfrezept — drei Bausteine, alle ohne eigenen Send:**

1. **Header-Forensik an einer echten, ohnehin versendeten User-Mail:**
   Eine Mail, die durch normalen Produktivbetrieb entstanden ist (Trip-
   Briefing, Alert, Report), im Postfach des Empfängers öffnen und die
   Header prüfen:
   - `Authentication-Results: ... DKIM dkim=pass header.d=henemm.com header.s=resend`
   - `Received: from ... amazonses.com ...`

   Beide zusammen belegen zweifelsfrei die Resend-Route (Resend liefert
   über AWS SES aus). Fehlen sie, lief die Mail über Stalwart.

2. **Unit-Env-Attestation (ohne Send):**
   ```bash
   systemctl cat gregor-python gregor-api | grep GZ_RESEND_ALLOWED
   ```
   Zeigt `GZ_RESEND_ALLOWED=1` in den Prod-Units. Ergänzend die
   Settings-Auflösung prüfen (welcher `smtp_host` tatsächlich konfiguriert
   ist) — ohne einen Send auszulösen.

3. **Guard-Log-Grep:**
   ```bash
   journalctl -u gregor-python | grep "Resend Default-Deny"
   ```
   Kein Treffer im relevanten Zeitfenster bestätigt, dass der #1122-Guard
   nicht eingegriffen hat (bzw. ein Treffer zeigt einen geblockten Versuch).

Diese drei Bausteine zusammen liefern denselben Erkenntnisgewinn wie ein
synthetischer Testversand — ohne dessen Risiko (Kunst-User im Scheduler,
Test-Postfach über Resend, Kontingent-Verbrauch).

## Diagnose-Journale: Rotation (#2224, #2883)

Die drei Diagnose-Journale in `<Datenwurzel>/diagnostics/` (`openmeteo_calls.jsonl`,
`enrichment_calls.jsonl`, `warn_service_calls.jsonl`) rotieren ab **8 MiB** nach `<Name>.1`
(genau eine Vorgänger-Generation, unter `flock`, fail-soft). Gemeinsame Helfer:
`src/utils/journal_rotation.py` (Python) und `internal/scheduler/journal_rotation.go` (Go, liest
beide Generationen, dedupliziert per `os.SameFile`). Auswertungen (`briefing_health`,
`enrichment_health`, `scripts/analyze_openmeteo_calls.py`) lesen `.1` plus aktuelle Datei;
ein unlesbares `.1` meldet `enrichment_health` als `journal_read_error`, `briefing_health`
bleibt fail-soft. Eigene Auswertungen müssen ebenfalls beide Generationen lesen.

## Vorhersage-Mitschnitt auslesen und abschalten (#2030)

Seit #2030 schreibt der Python-Kern an der Verbrauchsstelle jedes Segment-Aggregats
(`SegmentWeatherService._aggregate_for_segment`) mit, **was das System zu diesem Zeitpunkt für
diesen Ort und dieses Zeitfenster erwartete**. Zweck ist die Nachbereitung eines Vorfalls wie
#2020 („wann sprang die Vorhersage von 7,4 auf 29,4 mm?") — es gibt bewusst keinen Leser, kein
Auswerte-Skript und keine UI dazu.

**Ablage:** `<Datenwurzel>/diagnostics/forecast_capture_YYYY-MM-DD.jsonl` — Prod
`/var/lib/gregor`, Staging `/var/lib/gregor-staging`. Eine Datei je Kalendertag, JSONL,
angehängt. Aufbewahrung **30 Tage**; ältere Tagesdateien räumt der Writer selbst weg, ausgelöst
beim ersten Schreibvorgang nach einem Datumswechsel. Nachbardateien im selben Ordner
(`openmeteo_calls.jsonl`, `enrichment_calls.jsonl`) sind davon nicht betroffen (sie rotieren separat ab 8 MiB, siehe „Diagnose-Journale: Rotation“).

**Volumen:** rund 1 MB/Tag. Geschrieben wird nur, wenn sich ein alarmrelevanter Wert gegenüber
dem letzten Stand desselben Orts und Zeitfensters geändert hat (`grund: "aenderung"`) oder der
letzte Eintrag über 60 Minuten zurückliegt (`grund: "takt"`). Der erzwungene Takt ist die
Grundlage der Auswertung: **eine fehlende Zeile bedeutet Fehler oder nicht abgerufener Ort**,
nicht „unverändert".

**Auswerten** — Verlauf einer Koordinate über einen Tag, Zeitpunkt gegen Regenmenge:

```bash
jq -r 'select(.lat==46.6 and .lon==12.9)
       | [.written_at, .grund, .werte.precip_sum_mm, .werte.thunder_level_max] | @tsv' \
   /var/lib/gregor/diagnostics/forecast_capture_2026-08-23.jsonl
```

`written_at` ist der Verbrauchszeitpunkt, `fetched_at` der tatsächliche Abrufzeitpunkt des Werts
(bei `cache_hit: true` der ursprüngliche, nicht der Verbrauchszeitpunkt) — der Abstand beider
zeigt, wie alt die Vorhersage war, auf der eine Entscheidung beruhte. Die Zeile trägt **keine
Trip-Kennung**; die Zuordnung läuft über Koordinate und Fensterzeiten.

**Abschalten ohne Deploy:** `GZ_FORECAST_CAPTURE=0` in der Unit setzen und den Dienst neu
starten. Damit entfallen Dateizugriff und Health-Eintrag vollständig; ohne die Variable ist der
Mitschnitt **an**. Das ist die Rückzugsoption, wenn der Mitschnitt in Produktion auffällt.

**Ausfall sehen:** `/api/scheduler/status.enrichment_health` führt den Pfad `forecast_capture`
(höchstens eine Meldung je 15 Minuten). Der Endpunkt ist seit #2155 S2 nur noch mit
Header `X-GZ-Status-Token` (Env `GZ_STATUS_TOKEN`) abrufbar — `check-gregor20.sh` muss
ihn mitsenden (Rollout-Reihenfolge: ADR-0079). Wächst der Abstand `now − last_success_at`, während
Briefings weiterlaufen, schreibt der Mitschnitt nicht mehr — die Wetterausgabe ist davon
unberührt, der Mitschnitt ist durchgehend fail-soft.

## Scheduler-Läufe: Zeitlimit-Abbrüche und Laufdauer diagnostizieren (#1539 S0/S1a)

- **Zuständigkeit:** Go löst aus (`internal/scheduler/scheduler.go`, einzige Zeitsteuerung, Status
  in `gregor-api`), Python führt aus (`POST /api/scheduler/*`, Logs in `gregor-python`, kein eigener
  Timer). Ein Job, der nicht *startet*, ist ein Go-Befund; einer, der startet und scheitert, meist
  ein Python-Befund. Jobtabelle: `docs/features/architecture.md` → „Scheduler-Zuständigkeit“.
- **Status:** `/api/scheduler/status` (Token-Header wie oben) zeigt je Job `last_run.duration_s` und
  bei Fan-out-Jobs den Block `deadline_aborts` (`total`, `last_at`, `last_skipped`, `counting_since`).
  Der Zähler liegt im Speicher und steht nach jedem Deploy/Neustart auf 0 (`counting_since`
  nennt den Start). `check-gregor20.sh` (henemm-infra) warnt, sobald `deadline_aborts.total` wächst.
- **Log (Python-Kern):** je Route die Zeile „`<dienst>: Lauf beendet nach Xs fuer user_id=…`"; der
  Trip-Alarm loggt zusätzlich die Dauer je Trip/Etappe. So lässt sich ein langsamer Nutzer finden.
- **Alarm-Protokoll:** Zustandsdateien (alert_log, alert_state, Wetter-Snapshots, Open-Meteo-
  Verfügbarkeits-Cache) werden atomar geschrieben. Gelingt die Sperre für `alert_log` nicht
  rechtzeitig, steht im ERROR-Log der **vollständige Eintrag**, und der Zähler
  `alert_log_lost_entries` steigt — der Eintrag lässt sich aus dem Log nachtragen.
- **Radar-Lauf parallel (#1539 S4, 2026-10-30):** Die Radar-Abrufe der Zonenpunkte und Orte laufen
  nebeneinander. Ein übersprungener Abruf (`skipped`, Grund „deadline“ oder „timeout“) steht als eigene
  Zeile im Log und zählt als gescheitert. Ein Grenzabbruch im Ortsvergleich erzeugt bewusst **keine**
  Ausfall-Spur; die Laufzeit steht in `duration_s` des Radar-Laufs. Wirkung nur im Prod-Journal messbar
  (auf Staging nicht messbar).

## Antwortzeit der Befehle diagnostizieren (#2439)

- **Journal:** Jeder Befehl (E-Mail, Telegram, Premium-SMS — normale SMS hat keinen Befehlseingang)
  schreibt eine Zeile
  `befehl=… kanal=… trip=… dauer_ms=…` (ohne personenbezogene Inhalte). Auslesen:
  `journalctl -u gregor-python | grep "dauer_ms="` (Staging: `gregor-python-staging`, mit `sudo -n`).
  Der Briefing-Bau loggt zusätzlich Phasenzeiten, so lässt sich ein langsamer Schritt finden.
- **Beschleunigung:** DWD-Gewitter-Tagesfenster (Zieltag/Nacht/+1/+2) werden vor dem Hauptabruf mit
  höchstens 2 gleichzeitig vorgewärmt (Fehler nur im Log); die Segmentschleife in `_fetch_weather`
  läuft parallel über `services/parallel_fetch.fetch_ordered`. Der DWD-Punkt-Fenster-Cache hält
  2048 statt 512 URLs (~28 MB Speicher).
- **Monitoring:** `check-gregor20.sh` (henemm-infra) schlägt Alarm, wenn `push.missed_total` eines
  Befehls-Eingangs steigt (siehe `docs/runbooks/inbound-webhooks.md`).

### Staging-Mail zustellen und prüfen (`staging_mail_pruefen.py`, #2774)

Stellt auf **Staging** eine Trip- und/oder Compare-Mail wirklich zu und lässt den pfadrichtigen,
unveränderten Validator gegen genau diese Mail laufen (Schritt 3b in `/e2e-verify`). Spec:
`docs/specs/modules/fix_2774_staging_mailweg.md`.

- **Aufruf:** `python3 .claude/tools/staging_mail_pruefen.py --typ trip|compare|beide`
  (optional `--report-type morning|evening`, `--format full|compact` — `compact` nur lokal gegen
  das Ersatz-Staging belegt, live nicht —, `--timeout 300`,
  `--ohne-cleanup` nur zur Fehlersuche). Zugangsdaten (`GZ_CORE_SHARED_SECRET`, `GZ_AUTH_USER`/
  `GZ_AUTH_PASS`, `GZ_TEST_IMAP_*`) aus `/home/hem/gregor_zwanzig_staging/.env` plus `GZ_*`-Umgebung;
  nichts davon wird ausgegeben.
- **Englisch (#2830):** `python3 .claude/tools/staging_mail_pruefen.py --typ trip|compare|beide --lang en`
  meldet den festen Nutzer `en` an (`GZ_E2E_EN_USER`/`GZ_E2E_EN_PASS`, kein Helfer-Konto), prüft mit
  `--lang en --to-contains "+en@"`; der Nutzer `en` wird nie gelöscht, nur die eigenen Objekte.
  `staging_gate.py --write-verdict` verlangt `--langs de,en`, daher je Sprache ein eigener Aufruf.
- **Abweichungs-Alarm (#3626):** nicht über `--typ trip|compare|beide`, sondern `--typ deviation`
  (oder `deviation-trip` / `deviation-compare`, je `--lang de|en`). Ablauf und Exit-Codes stehen in
  `.claude/commands/e2e-verify.md` („Abweichungs-Alarm“) und `docs/reference/mail_validators.md` (Abschnitt 6).
- **Ablauf:** Wegwerf-Nutzer `gregor-test+<tag>@henemm.com` (bestätigt über das Helfer-Konto) →
  Trip `GZM <tag>` bzw. drei Orte + Preset `GZM <tag> Vergleich` (`schedule: manual`) →
  Einzelversand am Kern (Port 8001, Header `X-GZ-Core-Auth`, Zeitlimit 300 s) → warten, bis die Mail
  mit dem Tag im Betreff im Test-Postfach liegt → `briefing_mail_validator.py` bzw.
  `email_spec_validator.py` mit `--mail-type` und `--subject-contains <Tag-Betreff>` → Aufräumen
  (Preset, Orte, Trip, Nutzer) im `finally`.
- **Exit-Codes:** `0` alle Pfade bestanden · `1` Mail nicht zugestellt, Versand abgelehnt
  (`smtp_not_configured`, `send_failed`) oder Validator-Befund · `2` Umgebungsfehler (Zugangsdaten
  fehlen, Kern 401, Registrierung abgelehnt/429 — 5 Versuche je IP und Stunde, #117 —, Aufräumen
  gescheitert, Nutzer-Kennung steht in der Meldung).
- **Nicht** `gregor-test@henemm.com` als Trip-Empfänger eintragen: Go lehnt die Adresse als
  `email_taken` ab.
- **Grenze:** „Ausblick ohne Winddaten" (#1670 AC-5) ist auf Staging nicht herstellbar und bleibt
  lokal per Render-Test belegt; kein Eingriff in Wetterdaten.

### Außen-Probe des MCP-Konnektors auf Staging (`staging_mcp_pruefen.py`, #3286)

Prüft von außen den MCP-Konnektor „Gregor Wetter" auf Staging: Metadaten-Pfade, Registrierung,
Zustimmungsseite mit zwei Konten, Token-Tausch, Werkzeugliste und ein Wetteraufruf. Spec:
`docs/specs/modules/infra_3286_mcp_server_einrichtung.md`. Läuft nur außerhalb des Servers
(auf dem Server Abbruch mit Exit 2).

- **Aufruf:** `python3 .claude/tools/staging_mcp_pruefen.py` (erwartet: `GZ_AUTH_*` ist in
  `GZ_MCP_USER_IDS` freigegeben, `GZ_STAGING_ADMIN_*` nicht) bzw. mit `--vor-freigabe` (erwartet:
  beide Konten erhalten 403).
- **Zugangsdaten:** `GZ_VALIDATOR_USER`/`GZ_VALIDATOR_PASS`, `GZ_AUTH_USER`/`GZ_AUTH_PASS`,
  `GZ_STAGING_ADMIN_USER`/`GZ_STAGING_ADMIN_PASS` aus der Umgebung; nichts davon wird ausgegeben.
- **Registrierung:** genau eine je Lauf (Kontingent 20/h je IP, `api_contract.md` Abschnitt 27).
- **Exit-Codes:** `0` bestanden · `1` mindestens ein Soll verfehlt (je Befund eine Zeile mit Pfad) ·
  `2` Umgebungsfehler (Variablen fehlen, Anmeldung abgelehnt, Registrierung mit 429 erschöpft).
- **Grenze:** Die nginx-Freigabe für Staging liegt in henemm-infra (eigener PR) und nicht in diesem
  Repo. Ein Lauf ist eine Messung zum Laufzeitpunkt, keine Abnahme.

### Staging-Messlauf auslösen (`staging_messlauf.py`, #2439)

Der Treiber löst auf **Staging** seriell alle Befehlsserien aus, die
`tests/e2e/test_push_eingang_befehle_staging.py` danach aus dem Journal auswertet. Er wertet selbst
nichts aus (keine Schwellen, kein Urteil). Spec: `docs/specs/modules/feat_2439_staging_messtreiber.md`.

- **Zuerst der Probelauf** (ca. 15–20 min): `python3 .claude/tools/staging_messlauf.py --nur-probelauf`
  löst nur die drei Probeläufe aus (Korsika HEUTE, DE HEUTE, Ortswechsel, DE MORGEN), räumt
  Trips und Wegwerf-Nutzer auf und schreibt bei Exit 0 **nichts** auf stdout (keine Env-Zeilen).
  Exit 0 heißt: die Kälte ist auf Staging belegbar, der volle Lauf lohnt sich.
- **Aufruf** (Laufzeit ca. 2–2,5 h, Fortschritt auf stderr):
  ```bash
  eval "$(python3 .claude/tools/staging_messlauf.py)"   # setzt die drei Env-Werte nur bei Exit 0
  GZ_STAGING_E2E=1 uv run pytest tests/e2e/test_push_eingang_befehle_staging.py
  ```
  stdout enthält bei Exit 0 genau `GZ_STAGING_MESSLAUF_SEIT=<ISO-UTC>`, `GZ_STAGING_TRIP_DE=<id>`,
  `GZ_STAGING_TRIP_KORSIKA=<id>` (passen zu `trip=` der Dauerzeilen). Zugangsdaten kommen aus
  `/home/hem/gregor_zwanzig_staging/.env` plus `GZ_*`-Umgebung; nichts davon wird ausgegeben.
- **Exit-Codes:** `0` vollständig ausgelöst · `1` Befund (Probelauf warm, „Telegram nicht
  verknüpfbar", Abbruch, Aufräumen gescheitert — Nutzer-Kennung steht in der Meldung) · `2`
  Umgebungsfehler/Sperre (fehlende Env, Staging nicht erreichbar, Zeitfenster 23:45–00:15 Wien bzw.
  Laufzeit über Mitternacht, Nicht-Staging-Adresse).
- **Ablauf:** Wegwerf-Nutzer (Name `gzp-<tag>` gesendet, Konto-Kennung ist die vom Server vergebene
  `u-<8hex>`-ID, #2757) + genau 2 Trips (DE, Korsika) → Telegram-Verknüpfung
  (`/start TOKEN` als Webhook-Update, bestätigt per `telegram-status`) → Probelauf (Korsika HEUTE,
  DE HEUTE, dann Ortswechsel per Read-Modify-Write, dann DE MORGEN — ohne Wechsel läse MORGEN den
  von HEUTE gewärmten Cache; jeder Lauf wird sofort geprüft, DE ohne `downloads>0` im Journal ⇒
  Exit 1, keine Serie) → E-Mail- und
  Telegram-Kurzbefehle je 5× → DE 5×HEUTE+5×MORGEN, vor jedem Lauf neuer Ort per Read-Modify-Write
  → Korsika 3×HEUTE+3×MORGEN mit >600 s Abstand → HEUTE-dann-HELP-Paar per E-Mail. Aufräumen
  (Trips, Antwortmails, Nutzer) läuft immer, auch bei Abbruch.
- **Korsika auf Staging nur über die Ersatzquelle `eu_direct`:** `egress_guard` sperrt Météo-France
  auf Staging, `fr_direct` ist dort nie kalt messbar. Gegen `https://staging.gregor20.henemm.com`
  verlangt der Treiber für Korsika deshalb nur eine Antwort (Dauerzeile), keinen `fr_direct`-Kaltlauf,
  und weist die Ersatzquelle auf stderr offen aus. Die Kaltmessung `fr_direct` < 60 s ist
  Prod-Aufgabe (`feat_2439_befehle_antwortzeit` AC-5). Hinweis: über die lokale Basis
  `http://127.0.0.1:8091` verlangt der Treiber weiter `fr_direct` und meldet Korsika dort als Befund.
- **Messvorbehalt Telegram:** gemessen wird nur die Verarbeitung (Webhook-Eingang bis Dauerzeile)
  und der schnelle Sendefehler an die erkennbar ungültige `chat_id` `gzp-ungueltig-<tag>` — keine
  echte Zustellung. Telegram HEUTE/MORGEN wird auf Staging nicht ausgelöst (NOT_MEASURABLE).
- **Basis-Adresse:** Standard ist `https://staging.gregor20.henemm.com` — das Sitzungs-Cookie ist
  `Secure` und kommt über `http://127.0.0.1:8091` nie zurück. Abweichend nur per
  `GZ_STAGING_BASE_URL`.
- **Niemals Produktion:** nur `127.0.0.1:8091`/`staging.gregor20.henemm.com` (Go) und
  `127.0.0.1:8001` (Kern) sind erlaubt; Port 8090/8000 und `gregor20.henemm.com` werden vor jeder
  Anfrage mit Exit 2 abgelehnt. Kein Sammelversand, nur die eigenen zwei Trips.
