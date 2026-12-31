# Gates & Ratschen — Detailmechanik

Ausgelagert aus `CLAUDE.md` (2026-08-15), damit die Detailmechanik nicht in **jeder** Modell-Anfrage
mitgeladen wird. In `CLAUDE.md` steht je Gate nur noch der Merksatz und der Verweis hierher.
**Hier nachsehen, wenn ein Gate blockiert und die Meldung nicht selbsterklärend ist.**

## CI-Prod-Gate `ci_prod_gate.sh` (#2047 S2, seit 2026-10-06)

**Stand #3394 (henemm-infra#522):** Die CI liefert nicht mehr nach Produktion aus. Der Job `deploy`
wartet nur auf Staging und macht den Smoke-Test; SSH, Gate-Aufruf, Selbsttest, `concurrency` und
Telegram sind dort entfernt. `ci_prod_gate.sh` nutzt jetzt der Pull-Deploy auf dem Server
(`henemm-infra/scripts/pull-deploy-gregor-prod.sh`). Der folgende Text beschreibt die Gate-Logik;
Aussagen zum CI-Job gelten nur noch historisch.

Der CI-Job `deploy` (needs: alle sechs Ampel-Checks) schreibt **kein** Staging-Verdict mehr und
führt **kein** `git reset` aus. `scripts/ci_prod_gate.sh` läuft auf dem Server-Checkout: `git fetch`,
dann `staging_gate.py --check --expected-commit origin/main` (dieselbe Prüfung wie der Preflight von
`deploy-gregor-prod.sh`), Ausgabe `PROD_GATE=open|closed`. Es schreibt nie in `.claude/e2e_verified/`.
Prod-Deploy und Erfolgs-Telegram nur bei `open`; bei `closed` bleibt der Job grün, der Deploy-Schritt
übersprungen, die Job-Summary verweist auf `/70-deploy` Schritt 4. `git fetch` scheitert oder fehlt
der `PROD_GATE`-Satz ⇒ Job rot.

**Ergänzung S2b (ADR-0085):** `deploy-gregor-prod.sh` hat einen Idempotenz-Kurzschluss. Ist
`deployed_commit` gleich `origin/main`, gibt es „bereits ausgeliefert" und Exit 0, ohne Neustart.
**Notausgang:** `GZ_FORCE_REDEPLOY=1 bash …/deploy-gregor-prod.sh` liefert trotzdem aus und
protokolliert das in `.claude/deploy-overrides.log`. Nach dem Deploy läuft im CI-Pfad
`prod_selftest.py` (Exit ≠ 0 ⇒ Job rot). Job `deploy` hat `concurrency: prod-deploy` ohne Abbruch.
**Telegram-Ausschluss:** je Lauf höchstens eine Meldung, entweder „deployed", „bereits
ausgeliefert" oder „FEHLGESCHLAGEN" (nur bei `failure()`). Bei `closed` gibt es keine Meldung.

## Frontend-Browser-Gate (#1558, seit 2026-08-08)

Berührt der committete Scope `frontend-only` oder `full-stack`, lädt `staging_gate.py --write-verdict`
**selbst** sechs Kernseiten (`/`, `/trips`, `/trips/new`, `/compare`, `/compare/new`, `/locations`) in
einem echten Chromium gegen Staging und sammelt `console(type=error)` sowie `pageerror` — Warnungen
zählen nicht. Schlägt das fehl, entsteht **keine** Attestation, der Prod-Deploy bleibt blockiert.

**Fail-Grenze:** Lässt sich das Gate-Modul selbst nicht laden (Import-/Syntaxfehler), läuft der Aufruf
mit Warnung durch — ein kaputter Wächter darf nie die Ursache sein, dass niemand mehr ausliefert.
Fehlt dagegen Playwright, ist Staging nicht erreichbar, scheitert die Anmeldung oder fehlen
Zugangsdaten, wird **blockiert** — das ist „Nachweis nicht erbringbar", nicht „Gate kaputt".

**Notausgang: `GZ_SKIP_FRONTEND_BROWSER_GATE=1`** (exakt `1`, laut auf stderr).
**`GZ_SKIP_E2E_GATE` wirkt hier NICHT** — das sitzt in `gate_check()` (Deploy-Check, Mode B), der
Browserlauf hängt in `write_verdict()` (Mode A). Zwei Schalter mit Absicht: der Deploy-Skip ist
flüchtig, der Browserlauf-Skip erzeugt ein **dauerhaftes** Artefakt. Bei bestandenem Lauf trägt die
Attestation `frontend_pages_checked`; wurde übersprungen oder war das Gate-Modul nicht ladbar, trägt
sie stattdessen `frontend_browser_gate: "UEBERSPRUNGEN via …"` bzw. `"NICHT GELAUFEN …"` — das
Artefakt darf keinen Nachweis behaupten, den es nie gab.

*Regel-Budget: Prüfdatum 2026-11-05. Fang-Beleg: #1552 (Kernseite auf Staging unbedienbar bei 5837
grünen Tests, Adversary VERIFIED, alle CI-Checks grün). (`ui_screenshot_gate.py`, früher hier zur
Mitbewertung genannt, war nie verdrahtet und ist mit dem Gate-Rückbau Stufe 1 entfernt, #1197.)*

**Scope-Diff-Basis (#1640, repariert):** `_scope_diff_base()` nimmt Preflight-Basis bzw. Marker-SHA nur noch,
wenn sie **Vorfahre von HEAD** ist (`git merge-base --is-ancestor`), sonst `HEAD~1`. Vorher diffte ein Marker auf
einem Nachfahren (Parallel-Merge mitten im Lauf) rückwärts und lieferte einen falschen Scope. Test:
`tests/tdd/test_staging_gate_scope_basis.py`. *Regel-Budget: Prüfdatum 2027-02-25.*

## Warnquellen-Probe-Gate (#3852, seit 2026-12-13)

Berührt der Änderungssatz `src/services/official_alerts/` (Datei-Diff `_e2e_paths._git_diff_names` gegen
dieselbe Basis wie die Scope-Erkennung, `_scope_diff_base()`; fehlgeschlagener Diff gilt konservativ als
berührt), ruft `staging_gate.py --write-verdict` das Untergate `_warnquellen_probe_gate` auf. Es lädt
`.claude/tools/warnquellen_probe.py` (`WARNQUELLEN_PROBE_PATH`) und holt den Gesamtfeed jeder Warnquelle,
deren Host in `src/app/egress_guard.INVENTORY` als `TEST_ACCESS` steht (heute nur `dwd_cap` /
`opendata.dwd.de`); gesperrte Warn-Hosts werden nie angesprochen. Ausgewertet wird mit
`dwd_cap.unknown_cells` — derselben Funktion, die der Drift-Wächter im Betrieb nutzt.

- **Unbekannte Zelle:** Verdict verweigert (Exit 1, kein Artefakt), die Zellen stehen in der Meldung.
- **Netz-/Abruffehler:** laute Warnung „Zonenprüfung NICHT ERBRACHT", kein Block.
- **Aufrufendes Python ohne Projekt-Pakete** (System-`python3` ohne `httpx`, so ruft `/e2e-verify`
  `--write-verdict` auf): Ein `ImportError` beim Laden führt nicht ins fail-soft, sondern startet die Probe
  als Unterprozess mit dem Projekt-Interpreter (`uv run --no-sync --project <repo> python …`, Rückfall
  `<repo>/.venv/bin/python`, Ausgabe `--json`). Befund blockt also auch dort. Test:
  `tests/tdd/test_staging_gate_warnquellen_interpreter.py` (Interpreter mit `-S`, ohne site-packages).
- **Probe-Modul nicht ladbar** (Datei fehlt, Syntaxfehler, oder auch der Unterprozess liefert keinen
  Befund): fail-soft mit Warnung (Grundsatz #1558 AC-8).
- **Kern-Testlauf:** `tests/conftest.py` setzt `GZ_SKIP_WARNQUELLEN_PROBE=1` für jeden Test und dessen
  Unterprozesse (wie `GZ_E2E_PUBLISH=0`); Helfer mit eigener Umgebung (`_clean_env`, `_run_gate*`) setzen
  ihn selbst. Die Probe-Tests nehmen ihn gezielt wieder heraus und laufen ohne Netz.

**Notausgang: `GZ_SKIP_WARNQUELLEN_PROBE=1`** (exakt `1`, laut auf stderr als „ungeprüft"); jeder andere
Wert ist wirkungslos.

**Abgrenzung zu `check-gregor20.sh` Abschnitt 2d (henemm-infra):** 2d ist der Prod-Wächter und liest das
Prod-Warn-Journal (Zonen-Drift, Frische). Die Probe prüft vor dem Live-Gang den aktuellen Feed gegen die
eingecheckte Zonenkarte; sie kopiert die 2d-Logik nicht und ersetzt sie nicht — eine später neu auftretende
Zelle fängt weiter 2d. Das Staging-Warn-Journal wird bewusst nicht ausgewertet: der Egress-Guard sperrt dort
alle echten Warn-Hosts außer `opendata.dwd.de`, Zonen-Drift wäre strukturell 0. Offline-Gegenstück:
`tests/tdd/test_warnquellen_zonenabdeckung.py` (Aufzeichnung + Meta-Test „jede Drift-Quelle abgedeckt").
Tests des Untergates: `tests/tdd/test_staging_gate_warnquellen_probe.py`. *Regel-Budget: Prüfdatum
2027-03-13. Fang-Beleg: #3848 (DWD-Binnensee-Zellen als Zonen-Drift, Kern-Heartbeat aus).*

## Zugangsdaten: DREI Quellen, nicht zwei (2026-08-08)

Bei einer Blockade **zuerst hier** nachsehen, nicht in der `.env` des Arbeitsordners.

| Zweck | Variablen | Quelle |
|---|---|---|
| nginx-Schranke | `GZ_VALIDATOR_*` | `.claude/validator.env` |
| App-Anmeldung (Staging-Ziel) | `GZ_AUTH_*` | `/home/hem/gregor_zwanzig_staging/.env` |
| App-Anmeldung (lokal) | `GZ_AUTH_*` | lokale `.env` |
| zweiter Staging-Nutzer (en) | `GZ_E2E_EN_*` | Staging-`.env` (`scripts/staging_e2e_user_en.py`, #2681) |

Die Staging-Instanz hat **eigene** Anmeldedaten — gleicher Benutzername, **anderes Passwort**;
gemessen an `POST /api/auth/login`: Arbeitsordner-`.env` → **401**, Staging-`.env` → **200**. Genau
daran blockierte das frisch ausgelieferte Gate jede Frontend-Auslieferung. Modul-Attribut
`STAGING_ENV_PATH`, überschreibbar per `GZ_STAGING_ENV_PATH`.

**„Anmeldung abgelehnt" ≠ „zurückgeleitet auf die Anmeldemaske"** — wer beides gleichsetzt, hält
einen generell kaputten Anmeldeweg für den Beleg, dass ein falsches Passwort erkannt wurde. Die
Ablehnung kommt als `POST 401` auf **`/login`** (SvelteKit-Form-Action), nicht auf
`/api/auth/login`. Die Tests bewachen die **Quelle** der Anmeldedaten, nicht ihre **Gültigkeit** —
ein gedrehtes Staging-Passwort lässt die Kern-Suite grün und blockiert trotzdem.
Meldungs-Tabelle: `docs/reference/operations_playbook.md`.

## E2E-Nachweis-Ablage (seit #1382)

**Eine Datei je Stand** unter `.claude/e2e_verified/<sha>.json` — geschrieben und gelesen über
dieselbe Auflösung. Die frühere einzelne Sammeldatei wird **nicht mehr gelesen**; fehlt der Nachweis
für den Zielstand, blockiert das Gate und sagt genau das, statt einen fremden Stand zu nennen.
Dieselbe Bedingung gilt für Deploy-Gate und Post-Deploy-Selftest: exakter Treffer ODER ein Vorgänger,
der bestanden **und** frisch ist **und** dessen Zuwachs reine Doku ist. Ein ausdrücklich übergebener
`--e2e-path` ist maßgeblich (keine Vorgänger-Suche).

**Verdict je Workflow (seit #2424):** Schreiben mehrere Workflows für denselben Stand, führt die
Datei unter `verdicts` je Workflow einen eigenen Eintrag; das Top-Level leitet sich daraus ab
(schwächstes Verdict gewinnt: ein `AMBIGUOUS` blockt mit Nennung des Workflows, breitester Scope,
`langs` als Vereinigung). Ein erneuter Lauf desselben Workflows ersetzt nur dessen Eintrag; einen
Override-Schalter gibt es bewusst nicht, ein neuer Commit startet frisch.

Meldet ein Lauf `verified_commit (<fremder Stand>) != expected-commit`, ist das der **alte** Wortlaut
— dann läuft dort noch Code vor #1382.

**Feld `langs` (seit #2681):** jeder Nachweis außer Scope `docs-only` muss
`"langs": ["de","en"]` tragen — `/e2e-verify` lief mit beiden Staging-Nutzern. `--write-verdict`
ohne `--langs de,en` schreibt kein Artefakt (Exit 1); `--check` blockt einen exakten Treffer und
einen Vorgänger-Nachweis ohne das Feld („Nachweis ohne zweisprachigen Lauf"). Ältere Nachweise
haben das Feld nicht und blocken bis zum nächsten `/e2e-verify`. `prod_selftest.py` bleibt deutsch
und braucht keine `GZ_E2E_EN_*`.

### Telegram-Live-Nachweis-Gate `e2e_telegram_live` (seit #2541)

Berührt der committete Scope (HEAD~1..HEAD) Telegram, verlangt `staging_gate.py --write-verdict`
über `e2e_telegram_live.gate()` einen **Nachweis** für genau den verifizierten Commit:
`<Repo>/.claude/e2e_telegram_live/<sha>.json` mit `commit` = sha, `skipped`/`failures`/`errors` = 0,
allen Soll-Live-Tests in `tests` und `finished_at`. Ein Nachweis für einen anderen Commit, mit
skipped/failures/errors > 0 oder mit fehlendem Soll-Test genügt nicht; die bloße Anwesenheit von
`GZ_TELEGRAM_TEST_CHAT_ID` im Environment auch nicht mehr (vor #2541 reichte sie). Ohne
Telegram-Scope bleibt das Gate unverändert offen.

Den Nachweis schreibt allein `python3 .claude/tools/staging_telegram_live.py` (Schritt 3c von
`/e2e-verify`) bei Exit 0. Das Werkzeug läuft im Staging-Checkout, liest die Zugangsdaten selbst
aus der Staging-`.env` (der Agent braucht keinen Lesezugriff), entfernt `GZ_TELEGRAM_*` des
Aufrufers, gibt keine pytest-Rohausgabe weiter, maskiert bekannte Geheimnisse und das
Telegram-Token-Muster und prüft per Fingerabdruck, dass ein zweiter Test-Nutzer unverändert
bleibt. Exit 0 = bestanden, 1 = Befund, 2 = Umgebungsfehler. Läuft auf demselben Staging-Checkout schon ein anderer Lauf, endet ein zweiter sofort mit Exit 2 („anderer Telegram-Live-Lauf aktiv", exklusive Sperre, #3647). Der Ordner liegt bewusst neben
`e2e_verified/`, damit `prune_old_attestations` ihn nicht aufräumt, und ist wie dieser in `.gitignore`.

**Restrisiko:** die Nachweis-Datei ist wie jede Attestation handschreibbar; das Gate prüft
Commit-Bindung, Zähler und Testnamen, nicht die Herkunft (keine HMAC-Härtung, bewusst außerhalb
des Scopes von #2541). Der Staging-Checkout muss auf dem zu prüfenden Commit stehen.

## Renderer-Commit-Gate (#811)

`renderer_mail_gate.py` blockiert jeden Commit, der eine Mail-Inhalts-Datei staged
(`src/output/renderers/email/*.py`, `src/output/renderers/{trip_report,sms_trip,compact_summary}.py`,
`src/output/renderers/alert/*.py`, `src/output/channels/email.py`), bis im aktiven Workflow **beide**
frisch vorliegen: (1) `tests/tdd/test_issue_811_mode_matrix.py` grün, (2) erfolgreicher
`briefing_mail_validator.py`-Lauf. Abhilfe bei Blockade: den Test ausführen, dann Validator grün
bekommen.

*Alarm-Renderer (#830/#1197, Abweichung seit #3627):* ist eine Datei unter `src/output/renderers/alert/`
außer `official_alerts.py` gestaged, verlangt das Gate **zwei** frische, bestandene Nachweise des aktiven
Workflows: `*_radar_alert_validation.yaml` **und** `*_deviation_alert_validation.yaml` (dieselben Renderer
erzeugen Radar- und Abweichungs-Alarm; Frische gegen die gestagten Alarm-Dateien). Abhilfe für den
Abweichungs-Nachweis: `uv run python3 scripts/send_gate_test_mails.py --only deviation`, dann
`uv run python3 .claude/hooks/deviation_alert_mail_validator.py --konfig … --kontext … --subject-contains …`.
`official_alerts.py` allein verlangt nur den Warn-Nachweis (`*_official_alert_validation.yaml`).
*Einstellungs-Abgleich (#3628):* Radar- und Warn-Nachweis zählen nur, wenn der jüngste Lauf
`einstellung_geprueft: true` trägt, also mit `--konfig` und `--kontext trip|vergleich` gelaufen ist.
Ein Lauf ohne `--konfig` (nur Strukturprüfung) besteht das Gate nicht. Details:
`docs/reference/mail_validators.md` (Abschnitte 3, 4 und 5).

Seit #3260 (S1e2) prüft die Modus-Matrix auch den Orte-Renderer in Roh und Einfach (Übersicht, Stundenverlauf, 3-Tages-Ausblick, DE und EN), und ein roter Matrix-Test sperrt den Matrix-Nachweis; reine `compare_html.py`-Commits verlangen weiterhin keinen Matrix-Nachweis (Grenze, siehe Known Limitations in `docs/specs/modules/feat_3260_s1e2_orte_modus_matrix.md`).

*Compare-Mail-Nachweis (#1282, Herkunft und lokaler Weg seit #3503):* ist `compare_html.py` oder ein
geteilter Helfer (`helpers`, `design_tokens`, `profile_signature`) gestaged, verlangt das Gate einen
von **zwei** Nachweisen:

- **Server mit Test-Postfach:** frischer `email_spec_validator.py`-Lauf gegen die echt zugestellte
  Compare-Mail. Das Log trägt `quelle: imap` (IMAP-Abruf) bzw. `quelle: eml` (`--eml`, Datei/Fixture).
  Das Gate zählt nur `quelle: imap`; Logs mit anderer oder fehlender Herkunft werden übersprungen, ein
  imap-Lauf mit `passed: false` blockt weiter, die Frische-Prüfung bleibt.
- **Ohne Test-Postfach (z. B. iMac):** nach dem Stagen
  `uv run python3 .claude/hooks/renderer_mail_gate.py record-compare-lokal`. Rendert die Gate-Fixture
  `build_compare_mail` (aus `scripts/send_gate_test_mails.py`) für `de` und `en` mit dem aktuellen Code,
  baut die Mail über `build_mime_message` und prüft sie mit `email_spec_validator.validate_message`.
  Nur wenn beide Sprachen bestehen, schreibt es `gates.renderer_mail.compare_lokal`
  (`passed`, `langs`, `mail_files_hash` wie `record-matrix`) in den Workflow-Zustand, sonst Exit 1 mit
  Fehlerliste; ohne aktiven Workflow Exit 2; nichts nach `_log`. Das Gate akzeptiert den Eintrag nur,
  solange der Hash zum gestagten Stand passt.

*Restrisiko:* `compare_lokal` ist wie der Matrix-Nachweis von Hand in den Zustand schreibbar (Absicht,
kein Versehen). `_staged_mail_hash` liest die Dateien aus dem Arbeitsverzeichnis, nicht aus dem Index:
ein ungestagter Fix kann deshalb einen gestagten, kaputten Stand durchlassen (dasselbe Restrisiko wie bei
`record-matrix`). Der lokale Weg prüft den Renderer mit Fixture-Daten, nicht den Transport; Zustellung
und Live-Daten prüft `/e2e-verify` (`mail-pruefen compare de|en`) nach dem Deploy. Briefing-, Radar- und
Official-Validator haben dieselbe `--eml`-Lücke noch (Folge-Issue).

*Mail-Frische (#2035):* die drei Hook-Validatoren (Radar, Amtliche Warnung, Briefing) lehnen Mails über 60 Minuten Server-Alter ab (Details `docs/reference/mail_validators.md`); Prüfdatum 2027-02-25.

**„Un-überspringbar" gilt erst seit #1431 (2026-08-04) wirklich.** Davor entschied dieses Gate — wie
vier weitere — per Teilstring `"git commit"`, ob es überhaupt prüft; `git -C /pfad commit`,
`git -c k=v commit` und `git --no-pager commit` umgingen es **still**. Seit #1431 entscheidet
`hook_utils.is_git_subcommand` tokenbasiert (agent-os-openspec ≥ 3.10.0) mit umgedrehter Frage: nicht
„erkenne ich einen Aufruf?", sondern „bin ich sicher, dass hier keiner drinsteckt?".
**Merksatz für jede solche Zusicherung: nachmessen, nicht glauben.**

## Pendant-Sperre (#1481 B, seit 2026-08-04)

**Grundsatz (Volltext, aus `CLAUDE.md` „Trip/Ortsvergleich-Code-Teilung" ausgelagert, #2640; PO-Vorgabe, mehrfach bekräftigt):**
Möglichst viel Code zwischen Trip und Ortsvergleich teilen; der Compare-Editor funktioniert wie der Trip-Editor. Als prüfbare Invariante:

- **Geteilt (EIN Code, Parameter `context="route"|"vergleich"`):** Editor-Rahmen (Progressive Tabs, Lock-Engine, Speichern/Verwerfen), Reiter Wetter (Tabelle „Was steht wo“, ADR-0124) und Zustellung (Rahmen und Logik unter `frontend/src/lib/components/shared/`: Reiterliste `subscriptionTabs.ts`, `WetterTab.svelte` mit `wetter-tab/`, `zustellung-tab/ZustellungTab.svelte`; Oberfläche des Reiters Wetter unter `frontend/src/lib/components/organisms/wetter-tab/`, u. a. `WetterTabInhalt.svelte` und `WasStehtWoKarte.svelte`; die früheren Tabs Wertebereiche, Layout und Versand sind entfallen, #2794), Muster Liste → Detail-Hub → Anlegen, Datenmodell-Konvergenz (Epic #2345, Etappe P7 — vormals #1230).
- **Anlegen folgt dem Trip-Muster:** `/trips/new` = Progressive-Tab-Anlege-Seite aus geteilten Bausteinen (`TripNewEditor`, #622); der alte 5-Schritt-Wizard ist dort abgeschafft. `/compare/new` bekommt dieselbe Bauart; `CompareEditor.svelte` + Compare-Wizard sind Alt-Bestand und fallen ersatzlos. **Es gibt keine offene Designfrage dazu — nicht erneut vorlegen.**
- **Compare-eigen dürfen NUR sein:** Orte-Tab (statt Etappen), transponierte Übersicht (Orte = Spalten), Compare-Mail-Template.
- **Default-Fehler:** Eine neue Compare-Komponente, zu der ein Trip-Pendant existiert (oder umgekehrt), ist ein Verstoß — Ausnahme nur mit dokumentierter Begründung in der Spec. Anti-Pattern: #1170.
- **Prüfung:** Bei jeder Editor-/Detail-Arbeit ist „hätte das ein geteilter Baustein sein müssen?" expliziter Adversary-/Review-Punkt. Die Pendant-Sperre (unten) setzt das für Neuanlagen am Commit durch.

> **Hinweis (2026-11-17, ADR-0124, Issue #3122):** ADR-0124 bestätigt die Teilung (ADR-0097) und wendet sie auf den Reiter Wetter an: die Tabelle „Was steht wo“ ist für Trip und Orte dieselbe Oberfläche, mit einem Datenmodell, einem Speicherweg und einem Resolver. Der Stundenverlauf (nur Orte) wird dort eine Spalte; `WeatherMetricsTab` mit seinen getrennten Trip-/Orte-Zweigen entfällt mit dem Bau (ADR-0124, Folgepflichten). Ob die compare-eigene Steuerung `compare/CompareHourlyLayoutControls.svelte` daneben bestehen bleibt, legt die Spec zu #3122 fest. Der Bereich heißt dann einheitlich „Orte“ (ADR-0124 Nr. 10); „Ortsvergleich“ und „Compare“ in diesem Dokument benennen den heutigen Stand und die Code-Namen. Die Liste „Compare-eigen dürfen NUR sein“ bleibt unverändert.

**Mechanik:**

`pendant_gate.py` blockiert jeden Commit, der eine **neu angelegte** Datei in einem einseitigen
Bereich enthält — `frontend/src/lib/components/{compare,compare-new,trip-detail,trip-new}/**` und
`src/output/renderers/**/{compare_*,trip_*}.py` (rekursiv).

Zwei Auswege, beide ohne Rückfrage: die Datei unter `frontend/src/lib/components/shared/**` bzw. als
Renderer **ohne** `compare_`/`trip_`-Präfix ablegen — **oder** eine Kopfzeile
`gz-eigenstaendig: <fachlicher Grund>` in die ersten 20 Zeilen setzen (mind. 15 sinnvolle Zeichen).
**Der Ausweg verhindert nichts — er macht die Entscheidung im Änderungssatz zitierbar.**

**Namens-Erkennung (Spec #2346 S1, seit 2026-10-23):** Daneben prüft `_namenspendant()` Neuanlagen
(`A`, Umbenennung unter 95 % Ähnlichkeit) unter `frontend/src/lib/components/**`,
`frontend/src/routes/**`, `src/services/**` und `internal/handler/**` (Endungen `.svelte`, `.ts`,
`.py`, `.go`). Steht `compare`/`trip` am Anfang oder Ende des Dateinamens (CamelCase, lowerCamel,
snake_case), ist der Rest der Kernname; existiert im Repo (inkl. laufendem Änderungssatz) eine Datei
gleicher Endung mit dem Gegen-Präfix/-Suffix oder neutral mit dem Kernnamen, blockiert der Commit und
die Meldung nennt den Partner. Ein neues **neutrales** `Foo` neben `CompareFoo`/`TripFoo` ist
Konvergenz und löst nichts aus. Gleiche Auswege wie oben (nach `shared/` bzw. neutral benennen
**oder** `gz-eigenstaendig:`). Eine Störung der Namens-Erkennung lässt durch und meldet sich, ohne
die Ordner-Erkennung mitzureißen.

**Ausnahmeliste `BEKANNTE_PAARE`:** die Bestandspaare bei Einführung, fest im Hook. Sie darf nur
schrumpfen (Schrumpf-Test `tests/tdd/test_pendant_gate_bekannte_paare.py`); S2 streicht die
HomeHero*- und Kachel-Paare mit dem Löschen der Dateien. S3 hat nichts mehr zu streichen: es
ersetzt die Inline-Heros durch das neutrale `routes/_home/HomeHero.svelte`, benennt
`shared/CompareOutlookLayoutControls` neutral in `shared/OutlookLayoutControls` um und verschiebt
die compare-eigene Stundenverlauf-Steuerung nach `compare/CompareHourlyLayoutControls.svelte`
(mit `gz-eigenstaendig:`-Kopfzeile; seit #3276 gelöscht) — `shared/` enthält keine `Compare*`-Komponente mehr.

**Beleg:** 8 Paare außerhalb der alten Reichweite (Aufmaß 2026-10-23, nachgemessen Adversary F003),
die die Ordner-Erkennung nicht fangen konnte.
Das erste Aufmaß hatte 7 Paare außerhalb gezählt; `trip_forecast.py`/`forecast.py` war übersehen.

**Umlaut-Pfade (F007, 2026-10-24):** Der Wächter liest den Vormerk-Stand mit
`core.quotePath=false`. Vorher meldete git Umlaut-Pfade in Anführungszeichen, und **beide**
Erkennungen ließen sie still durch — auch die Ordner-Erkennung ist dadurch strenger geworden
(z. B. `compare/Übersicht.svelte` blockiert jetzt).

**Bewusste Grenzen** (Specs `docs/specs/modules/feat_1481b_pendant_gate.md`,
`docs/specs/modules/feat_2346_cockpit_paritaet.md`): ein neues `CompareFoo` **ohne** vorhandenen
Partner wird nicht erkannt; ähnliche, aber nicht namensgleiche Paare (z. B.
`compare_slot_scheduler.py`/`trip_report_scheduler.py`) bleiben unerkennbar; die Begründung wird auf
Länge geprüft (nicht auf Substanz), und ein Commit in ein **anderes** Verzeichnis wird nicht geprüft.
Eine reine Umbenennung (≥ 95 % Ähnlichkeit) einer neutralen Datei in einen Compare-/Trip-Namen neben
vorhandenem Partner (`Foo.svelte` → `CompareFoo.svelte` neben `TripFoo.svelte`) wird nicht erkannt
(Adversary F008, spec-konform).
Ausgenommen: Testdateien (Namens-Erkennung zusätzlich `*_test.go` und `test_*.py`) und der gesamte
Bestand — nur Neuanlagen greifen.
Prüfdatum 2027-01-21 (verlängert 2026-10-23, PO (Spec #2346); vorher 2026-11-03).

## Commit-Gate „Tests der berührten Dateien" (#1481 A, seit 2026-08-04)

`touched_tests_gate.py` blockiert jeden Commit, der einen Test rot macht, der zu einer der geänderten
Dateien gehört (Python/Go/Frontend). Vorbestehend rote Tests blockieren nicht — der Vorzustand wird an
einem Wegwerf-Abzug des letzten Commits **gemessen**, nicht gepflegt. Geprüft wird nur `tests/unit/`;
was ungeprüft blieb, nennt die Meldung. Abhilfe: den genannten Test reparieren oder löschen — nicht
drumherum arbeiten. Prüfdatum 2026-11-03.

**Neu angelegte rote Tests (#2503):** Ein Test, der im Vorzustand gar nicht lief (neue Funktion, neuer
Subtest, neuer Frontend-Test), blockiert nur dann nicht, wenn der aktive Workflow in Phase
`phase5_tdd_red` steht; die Meldung nennt ihn als „neu angelegt rot (TDD-RED, blockiert nicht)". In jeder
anderen Phase, ohne Workflow oder bei unlesbarem State blockiert er („nur in Phase TDD-RED erlaubt").
Ein vorher grüner Test, der rot wird, blockiert in jeder Phase; bei Go blockiert auch die Elternfunktion,
wenn ein vorbestehender Subtest rot wird. Eigene Störungen lassen weiterhin in jeder Phase durch. Spec:
`docs/specs/modules/fix_2503_red_tests_gate.md`.

## Test-Pfadregel-Ratsche (#1409, ab 2026-07-29)

Ein Test löst seinen **Prüfling** relativ zur eigenen Testdatei auf
(`Path(__file__).resolve().parents[2]`), NIE über den festen Hauptrepo-Pfad — sonst prüft er aus einem
Worktree die unveränderte Hauptrepo-Kopie und meldet **falsches Grün**. Bewusst fest bleibt die
**geteilte Ablage**: HEAD-Ermittlung, Attestation, `docs/artifacts`, `cwd` und Daten, die der Prüfling
über sein `cwd` liest (z. B. Soll-Bilder).

Durchgesetzt via `tests/tdd/test_repo_path_hardcoding_ratchet.py` (AST-Auflösung inkl.
Konstanten-Joins; Fund = Ziel liegt per `git ls-files` als Datei im Repo; Prüfdatum 2026-10-27).
Begründete Ausnahme als Kommentar **an der Zeile**: `# gz-main-path: <Begründung>` (mind. 15 sinnvolle
Zeichen). Grenzen — u. a. tote Pfade und Ketten ab 26 Gliedern — in
`docs/specs/modules/fix_1409b_repo_path_ratchet.md` unter „Known Limitations".

## Test-Politik: Zwei Schichten (aus `CLAUDE.md` ausgelagert, #2640)

Verboten bleibt **Mock-Theater**: `Mock()`/`patch()`/`MagicMock`, die nur die eigene Annahme zurückspiegeln, beweisen nichts. Ebenso verboten sind Dateiinhalt-Checks (`assert 'xyz' in file.read_text()`) als Verhaltensnachweis (Ausnahme: `# doc-compliance-test`).

| Schicht | Was | Wann | Regel bei Rot |
|---|---|---|---|
| **Kern (deterministisch)** | ohne Netz/Live-Dienste/echte Postfächer; echte **aufgezeichnete** API-/Mail-Daten als versionierte Fixtures erwünscht | jeder Testlauf; Commit-Gate | MUSS 100 % grün sein: sofort fixen ODER löschen (wenn er veraltetes Verhalten prüft) — nie als „vorbestehend rot" liegenlassen |
| **Live-E2E** | echte API-Calls, echte Staging-Mails via IMAP, Playwright gegen Staging (Marker `live`/`email`/`staging`) | nur `/e2e-verify` bzw. Deploy | Flake → Retry; erst reproduzierbares Scheitern ist ein Befund (→ #1199 bzw. #1196) |

Bug-Nachweis: mindestens ein Test reproduziert den Bug aus Nutzersicht (rot vor Fix, grün nach Fix) — in der Live-Schicht, wenn er Staging braucht, sonst im Kern.

**Netzfreiheit der Go-Kern-Tests (Netzsperre-Ratsche, #3115, ADR-0094, seit 2026-11-19).** Die Kern-Tests der Pakete `internal/resolver/` und `internal/handler/` laufen ohne Build-Tag im CI-Job `go-test` ohne Netz. Je Paket installiert eine `TestMain`-Sperre (`netzsperre_test.go`, `netzsperre_main_test.go` im Handler-Paket) einen Transport, der nur Loopback (`127.0.0.1`, `::1`, `localhost`) durchlässt. Jeder Abruf an einen fremden Host macht den Lauf rot, auch wenn der aufrufende Code den Fehler verschluckt. Der Höhen-Nachschlag (open-elevation) der Handler-Tests läuft gegen einen lokalen Fixture-Server (`hoehenDienstAuf` in `internal/handler/hoehen_fixture_test.go`, #3158); es gibt keine Ausnahme mehr. Live-Varianten (Dateien `*_live_test.go`, u. a. Komoot und Google-Links) hängen hinter `//go:build integration` und laufen nur mit `go test -tags integration ./internal/resolver/ ./internal/handler/` (Live-Schicht, nicht im Kern). Testhebel wie `KomootAPIAuf` liegen ausschließlich in `export_test.go` (ADR-0114), einen Laufzeitschalter gibt es nicht.

**Mail-Validatoren im Fork-Server (#3331).** `validator_lauf` (`tests/helpers/mail_lang_fixture.py`) startet im Standard einen echten Prozess; `im_server=True` ist opt-in und wird nur von `_lauf` in `tests/tdd/test_einstellung_gleich_mail_validatoren.py` gesetzt (gilt auch für Testdateien, die `_lauf` importieren; spart je Lauf die schweren Importe). Der Server (`tests/helpers/validator_server.py`, abgesichert durch `tests/test_validator_server.py`) lädt `src`-Module vor und kann deshalb einen fehlenden `src`-Pfad im Validator verdecken; darum bleibt dort je Validator ein echter Prozesslauf mit `--konfig` ohne die editierbare Installation (`prozess=True`). Interpreter-Startparameter eines Laufs (`PYTHONIOENCODING`, `PYTHONUTF8`, `PYTHONWARNINGS`, `PYTHONHASHSEED`, Locale) und Nicht-Daemon-Threads wirken im Server nicht; wer sie prüft, nimmt den Prozess.

**Testdateien nach Verhalten benennen** (`test_alert_throttle.py`), NICHT nach Issue-Nummer (Gate: „Testnamens-Gate" unten). **`uv run pytest` ohne benannte Testdateien ist gesperrt** — ein ungemarkerter Test genügt für echten Versand an Produktiv-Empfänger (#1477). Erlaubt: Dateien benennen · `--collect-only` · sicherer Offline-Volllauf (genaue Form unten, #1755) (Gate: „Breiter Testlauf gesperrt" unten). Ein Test löst seinen Prüfling **relativ zur eigenen Testdatei** auf, nie über den festen Hauptrepo-Pfad (sonst falsches Grün aus dem Worktree).

## Testnamens-Gate

Testdateien nach Verhalten benennen (`test_alert_throttle.py`), NICHT nach Issue-Nummer. Durchgesetzt
via `test_naming_gate.py`; Prüfdatum 2027-01-19 (verlängert 2026-10-21, PO). Bestand: 262 issue-nummerierte Dateien, Sanierung
läuft unter #1196.

Das Gate hatte sich am ursprünglichen Prüfdatum 2026-10-09 selbst abgeschaltet; der PO hat es am
2026-10-21 um 90 Tage verlängert (`EXPIRY = date(2027, 1, 19)` in `.claude/hooks/test_naming_gate.py`,
PR `tooling/hooks-pruefdaten`). Entscheidung behalten/entfernen am neuen Prüfdatum im Gate-Audit #1197.

**Kein Big-Bang-Reorg des Bestands (Tech-Lead-Entscheid 2026-08-08):** Testpfade sind hart verdrahtet
in `.github/ci_tdd_excludes.txt`, den Collection-Meta-Tests und den Ratschen — Massen-Umbenennung
bricht diese Wächter. Bestand nur opportunistisch (Datei ohnehin angefasst) oder themenweise mit
eigenem PR konsolidieren, in dem alle Referenzen mitgezogen werden.

## Breiter Testlauf gesperrt (ab 2026-08-03)

`uv run pytest` **ohne konkret benannte Testdateien** ist blockiert — voller Suite-Lauf und
Verzeichnis-Lauf. Grund: eine ungemarkerte Testdatei genügt, um echten Versand auszulösen; am
2026-08-03 gingen so echte Telegram-Nachrichten an den **Produktiv-Chat des PO** (#1477 —
`Settings(...)` fällt bei fehlenden Feldern still auf die Prod-`.env` im Worktree zurück, und ein
`mail_sink` schützt nur Mail). Durchgesetzt via `.claude/hooks/broad_test_run_gate.py`.

**Erlaubt:** Dateien benennen · `--collect-only` · sicherer Offline-Volllauf. `override` wirkt auf
dieses Gate nicht mehr (#2227).

**Sicherer Offline-Volllauf (#1755, parallel #3278)**, genau eine dieser zwei Zeilen, einzeilig und
wörtlich (optional dahinter genau ` > datei 2>&1`). Seriell (`--ignore=tests/red/` darf fehlen):

```bash
uv run pytest --disable-socket --allow-unix-socket --allow-hosts=127.0.0.1,::1,localhost --loopback-own-ports --ignore=tests/red/
```

Parallel mit 2 Workern (nichts darf fehlen, auch nicht `nice -n 10` oder `--ignore=tests/red/`):

```bash
nice -n 10 uv run pytest -n 2 --dist loadgroup --disable-socket --allow-unix-socket --allow-hosts=127.0.0.1,::1,localhost --loopback-own-ports --ignore=tests/red/
```

`--disable-socket` allein ist **keine** Freigabe mehr: es sperrt auch lokale Test-Doubles, und
`--allow-hosts=127.0.0.1` allein ließe jeden Test Prod/Staging auf Loopback erreichen (pytest-socket
filtert nur nach Host). `--loopback-own-ports` (`tests/_loopback_port_guard.py`) erlaubt Loopback nur zu
Ports, die der Testprozess selbst gebunden hat, und sperrt auch `connect_ex`. Das Gate vergleicht den
Rohstring exakt, vor jeder Shell-Zerlegung (Fix-Loop 6: fünf Runden Zerlegung fanden je eine neue
Umgehung). Jede Abweichung blockt: Zusatz-Flags, andere Worker-Zahl oder Verteilung, anderes Präfix (`nohup`, `timeout`, `PYTEST_ADDOPTS=…`),
`| tee`, `; echo`, Mehrzeilenform mit `\`, anderer Leerraum. Grenze: Ausgang aus Kindprozessen (curl, Go, Playwright) ist nicht
erfasst. Am Server gemessen (2026-11-27, Commit cf1a2db0d, neben Prod/Staging, #3323): seriell 35:04 min, parallel 20:48 min; Spitzen-RSS parallel ca. 2,1 GB; Protokoll `docs/artifacts/feat-3323-servermessung/messprotokoll.md`.

**Ein Volllauf zur Zeit (#3884, seit 2026-12-16):** Läuft auf dem Server schon ein Volllauf (auch aus einem anderen Projekt mit derselben Sperre), nennt ein zweiter sofort den Halter (Projekt, Prozessnummer), wartet und startet nach dessen Ende von selbst; nicht abbrechen und nicht in eine eigene kurze Zeitgrenze packen. Das gilt für Ziele, die `tests/tdd` enthalten (Projektwurzel, `tests`, `tests/tdd`). Einzelne Testdateien, `-k`, `--collect-only` und kleinere Ordner warten nie, sonst liefe der Golden-Lauf des Mail-Gates in seine 60-s-Grenze und ließe ungeprüft durch. Stand ansehen: `python3 <plugin>/core/hooks/volllauf_sperre.py status` (`<plugin>` = `installPath` von `agent-os-openspec@…` in `~/.claude/plugins/installed_plugins.json`). Ohne Plugin (CI) und auf macOS läuft alles ohne Sperre. Dieselbe Stelle setzt unter Linux für genau diese Läufe `oom_score_adj` auf 800 (#3984): Bei Speichermangel beendet das System zuerst den Volllauf, nicht die Dienste. Anmeldung: `tests/helpers/volllauf_anmeldung.py`, Spec: `docs/specs/modules/volllauf_sperre_3884.md`.

**Volllauf auf macOS (iMac, #3856, Stand 2026-12-14):** Der Offline-Volllauf läuft dort in einer Sitzung **auf dem iMac selbst**, nicht per `ssh` (das Gate blockt `ssh`-Präfixe). Die beiden Befehle oben gelten unverändert; das Skript `scripts/ci_prod_gate.sh` ist für Bash 3.2 abgesichert. Erwartet grün, bis auf Timeouts unter Last (Folge-Issue #3862).

**Zeitgrenzen plattformabhängig (#3862, Stand 2026-12-14):** Auf macOS gilt für Tests mit Timeout-Marker der Faktor 3 (`tests/helpers/plattform_timeout.py`, eingehängt über `tests/conftest.py`); Linux/CI bleiben unverändert. Neue Zeitgrenzen in Tests nie als feste Zahl gegen die Plattform bauen, sondern über den Marker `@pytest.mark.timeout(N)` setzen, den der Helfer je Plattform skaliert. Die globale Grenze (`timeout = 30` in `pyproject.toml`) wird auf macOS ebenfalls verdreifacht. Spec: `docs/specs/modules/macos_test_zeitgrenzen.md`.

## Test-Riegel Ensemble-Host (#3834, seit 2026-12-12)

`tests/conftest.py::_install_ensemble_riegel` (nach dem Muster des Mail-Riegels) sperrt im Kern-Testlauf `ensemble-api.open-meteo.com` mit einem
Hinweis auf #3834. Ausgenommen sind Tests mit Marker `live` oder `staging`, lokale Ersatzserver und
Tests, die den Host über `ENSEMBLE_BASE_HOST` bzw. `ensemble_base_host` umlenken. Ein autouse-Reset
setzt Ensemble-Cache, Locks und Pause je Test zurück. Der Egress-Wächter (`src/app/egress_guard.py`)
lässt den Host für Staging weiterhin frei (#3348); der Riegel wirkt nur im Test.

## Parallele Kern-Suite in CI (#3209, seit 2026-11-22)

Der CI-Job `test` läuft mit `pytest-xdist` auf 4 Workern: `-n 4 --dist loadgroup` (zusätzlich zu
`--disable-socket --allow-unix-socket --allow-hosts=… --ignore=tests/red/ $TDD_EXCLUDES --tb=short -rfE`).
Vorher ~30 min seriell, längster Pflicht-Check jedes PR. Lokal gibt das Gate
`broad_test_run_gate.py` neben der seriellen genau eine parallele Form mit 2 Workern frei (#3278,
Abschnitt oben); jede andere `-n`-Form ohne benannte Testdatei bleibt gesperrt.

**Regel: Echtbaum-Tests nur mit `real_data_root`** (bzw. `xdist_group("echtdaten")`). Ein Test, der den
ECHTEN `data/users`-Baum des Repos liest oder schreibt (`Path("data/users")`, `Path("data") / "users"`,
`REPO_ROOT / "data" / "users"`, `os.path.join("data", "users", …)`, `rmtree` fester user_ids darunter),
gehört in die serielle Gruppe `echtdaten`:

- `tests/conftest.py` (`pytest_collection_modifyitems`) hängt an jeden `real_data_root`-Test automatisch
  `xdist_group("echtdaten")`; mit `--dist loadgroup` laufen alle Gruppen-Tests nacheinander in EINEM
  Worker. Module, die den echten Baum nur nebenbei berühren, aber isoliert bleiben sollen, tragen
  `pytestmark = pytest.mark.xdist_group("echtdaten")` (Isolation und Per-Test-Wächter bleiben aktiv).
  Eine fremde `xdist_group` an einem `real_data_root`-Test bricht die Sammlung ab.
- Reine Leser der Referenz-Fixtures lesen die committete Quelle `tests/fixtures/data_root/…`, nicht die
  materialisierte Kopie unter `data/users/`.
- pytest 9 + pytest-xdist 3.8: xdist setzt den Gruppen-Suffix `@<gruppe>` über `item._nodeid`, das seit
  pytest 9 wirkungslos ist (jede Gruppe zerfiel still in Einzeltests). `tests/conftest.py`
  (`_XdistGruppenSuffix`) setzt den Suffix deshalb selbst.

**Wächter worker-fest, nicht lockerer („Gruppen-Journal").** Während ein Gruppen-Test läuft (Setup,
Aufruf, Teardown), protokolliert sein Worker jeden Schreibzugriff auf den echten Baum vor der
Ausführung per Python-Audit-Hook in ein Journal des Laufs (`<basetemp>/gz-echtdaten-journal.jsonl`);
innere pytest-Läufe eines Gruppen-Tests erben es über `GZ_ECHTDATEN_JOURNALE`. Der Per-Test-Wächter
eines Tests außerhalb der Gruppe vergleicht den Fingerprint je Datei und zieht nur Pfade ab, die ein
ANDERER Prozess der Gruppe in seinem Zeitfenster journalisiert hat; jede andere Änderung bleibt rot,
auch wenn die Gruppe gleichzeitig schreibt. Kind-Prozesse eines Workers (z. B. ein serieller innerer
pytest-Lauf eines Tests außerhalb der Gruppe) lesen das Journal über `GZ_ECHTDATEN_BEOBACHTUNG` mit;
ein Prozess, der selbst in ein Journal schreibt, darf es nie zur Entschuldigung lesen. Worker-Erkennung
über `config.workerinput`, nicht über das vererbte `PYTEST_XDIST_WORKER`. Den Session-Vergleich macht unter xdist der Controller nach
dem Ende aller Worker (Netto-Vergleich ohne Ausnahme). Die Materialisierung der Referenz-Fixtures läuft
einmal unter Dateisperre (`data/cache/.gz-materialisierung.lock`) mit atomarem Schreiben. Ohne xdist gibt es
kein Journal: jede Änderung ist wie bisher ein Fehler. Grenze: Schreibzugriffe von Kindprozessen, die
`tests/conftest.py` nicht laden (Go, Shell), journalisiert niemand; ein solcher Gruppen-Test erzeugt
schlimmstenfalls einen Fehlalarm bei einem parallelen Test, nie ein falsches Grün.

**Ratsche** `tests/tdd/test_xdist_echtbaum_ratsche.py` (Logik `tests/helpers/echtbaum_ratsche.py`,
`finde_echtbaum_verstoesse`): statische AST-Prüfung über alle `tests/**/test_*.py`; ein Echtbaum-Zugriff
außerhalb der seriellen Gruppe (auch über Hilfsfunktion, Fixture oder Modulkonstante, die ein Test ohne
Gruppe nutzt) macht den Test rot und nennt die Datei. Nachweise der Worker-Sicherheit (Wächter-Mutation
seriell und parallel, Gruppenbildung, Materialisierung, Egress-Sperre je Worker):
`tests/tdd/test_xdist_worker_sicherheit.py` mit Sonden unter `tests/probes_xdist/`.

**Regel: Scanner-Ratschen nur über Bezeichner vorfiltern (#3279, seit 2026-11-24).** Eine Ratsche, die den ganzen `tests/`-Baum parst, darf eine Datei vor dem Parsen nur überspringen, wenn sie den Bezeichner nicht enthält, den die Regel zwingend braucht. Der Helfer `tests/helpers/bezeichner_vorfilter.py` sucht NFKC-normalisiert, weil Python Bezeichner so normalisiert (Fullwidth-Schreibweisen zählen). String-Inhalte (`"%H:%M"`, Pfade) sind als Filter unzulässig, weil Escapes und Verkettung sie zerlegen. Ausnahme seit #3316 Scheibe 2: Regel D des Thunder-Wächters (`tests/tdd/test_thunder_scale_local_copy_guard.py`) überspringt im reinen Regel-D-Lauf Dateien vor dem Parsen, wenn hinter keinem `#` ein einzelnes Filterwort (`1:1`, `wortwört`, `identische` u. a.) steht, nie die ganze Phrase (Zeilenbruch); gefiltert wird dort der Kommentartext, nie ein String-Inhalt, und der Filter ist nur notwendige Bedingung des Musters. Ein Ergebnis-Cache für den echten Baum wirkt nur je Worker-Prozess und trägt deshalb eine eigene `xdist_group` (nicht `echtdaten`). Kaputte `.py`-Dateien werden nicht stillschweigend übersprungen: `tests/tdd/test_bezeichner_vorfilter.py` prüft jede Datei unter `tests/` auf Parsebarkeit. *Regel-Budget: Prüfdatum 2027-02-22.*

Timing-empfindliche Tests, die nur unter Parallelität wackeln, kommen in die Gruppe `echtdaten`;
Zusicherungen werden nicht gelockert, der globale `timeout = 30` bleibt. Anhebungen nur einzeln per
`@pytest.mark.timeout(N)` mit Begründungskommentar am Test. Die Nutzer der einen Voll-Sammlung in
`tests/tdd/test_pytest_collection_and_timeout_safety.py` teilen sich die Gruppe `sammlung` (#3317).

**Einsammel-Wächter für Umgebungsvariablen (#3582).** Das Test-Plugin `tests/_env_sammel_waechter.py`
(registriert in `tests/conftest.py`) setzt `os.environ` nach jedem Modul-Import sofort zurück und wendet
die beim Import gemachten Änderungen nur während der Tests genau dieses Moduls wieder an. Ein Modul, das
beim Import `.env`-Werte lädt, kann so keine fremden Tests mehr verändern (Beleg: Inbound-Golden
`weitere` kippte durch `GZ_PUBLIC_HOST`). Import-zeitliche `skipif`-Bedingungen sehen die Werte weiter.

## CI-Ratschen

### tdd-Ratsche
`.github/ci_tdd_excludes.txt` listet die offline-roten `tests/tdd/`-Dateien. Nur ENTFERNEN erlaubt
(Datei grün gemacht → Zeile raus); neue tdd-Dateien laufen automatisch auf CI. Ergänzen einer Zeile
nur mit Begründung im PR.

### e2e-Ratsche (umgekehrte Richtung)
`.github/ci_e2e_specs.txt` ist eine **Positivliste** und darf nur WACHSEN — eine Ausschlussliste würde
eine grüne Grundmenge voraussetzen, die eine Stichprobenmessung (30,6 % rot) widerlegt hat.
Stand nach #1771 S3 (2026-08-14): 45 Dateien / 224 Testfälle; **Stand 2026-12-25 (#3976) laut `.github/workflows/ci.yml`: `E2E_MIN_SPECS: 89` Dateien (`grep -c '^e2e/' .github/ci_e2e_specs.txt`), `E2E_MIN_EXECUTED_HAUPT: 788` Testfälle** (Vorstand 2026-12-24, #3970: 89 / 787) (Vorstand 2026-12-02, #3672: 88 / 783) (Vorstand 2026-12-01, #2916: 87 / 779) (Vorstand 2026-10-30, #2347 S4: 72 Dateien / 609 Testfälle; die Messung unten gilt für diesen Vorstand: per `npx playwright test --list` über die Positivliste ohne `bug-703` gemessen, `Total: 609 tests in 72 files` inkl. `global.setup`; 599 nach Teil A, +8 Ersatzfälle aus Teil D: AN-13, AN-14, AW-5c, SC-1b je kind, +2 aus Teil E: AN-15 je kind; dort ist jeder Zuwachs einzeln kommentiert).

**Die Haupt-Suite läuft immer seriell (#3137):** `workers: 1` in `frontend/playwright.config.ts` gilt auch lokal ohne `CI`, weil alle Fälle dasselbe Admin-Konto, dieselben Seed-IDs (`e2e-loc-*`) und dieselbe Datenwurzel teilen (parallel verfälscht z. B. ein Sprach-Umschalter die Sprache anderer Fälle); `e2e/global.setup.ts` bricht bei `--workers` > 1 mit Grund und Abhilfe ab.

Aufnahme nur nach **Filter A** (strukturell) + **Filter B** (3× hintereinander grün) + **Filter C**
(die Datei darf beim Laufen keine *versionierte* Datei verändern — 3 Specs schrieben Screenshots ohne
`../` nach `frontend/docs/artifacts/`, das die Ignore-Regel `docs/artifacts/` nicht abdeckt).

🔴 **Filter B MUSS im ZIELVERBUND gemessen werden**, nie im Kandidatenverbund. Genau daran hing #1771
S3: zwei Dateien waren im 51er-Verbund grün und in der echten Positivliste **rot** —
`bug-703-login-ratelimit.spec.ts` feuert absichtlich 32 Anmeldungen gegen das IP-Limit von 30/Stunde
(`internal/router/router.go`) und verbrennt das Kontingent des **ganzen Jobs**; Playwright sortiert
**alphabetisch**, die CLI-Reihenfolge ist wirkungslos. Deshalb läuft die Datei in `ci.yml` als eigener,
nachgelagerter Aufruf. Bestandsdateien merken nichts davon (sie nutzen `storageState`) — es trifft nur
Dateien mit **eigenem** Login, also ausgerechnet Mandantentrennungs-Tests. **Der Split behandelt das
Symptom; beim nächsten Wachstum um Login-Tests neu bewerten.**

**Beide Schwellen exakt nachziehen, kein Puffer** (F006): `E2E_MIN_SPECS` ist mechanisch an die
Listenlänge gebunden (`tests/unit/test_e2e_positivliste_ratschen_bindung.py`, prüft auch Filter C);
`E2E_MIN_EXECUTED_HAUPT`/`_RATELIMIT`/`_PWA` bleiben **Handpflege** — ohne echten Browserlauf nicht
statisch ableitbar, als Known Limitation benannt statt als gelöst behauptet.

**Der rote Restbestand ist veraltet, nicht kaputt:** #1771 S3 hat 200 rote Testfälle diagnostiziert —
**0 echte Produktfehler**, dafür 22 gesuchte Testids, die es im Frontend nicht mehr gibt. Es gibt
**keinen gemeinsamen Hebel** (dreifach belegt, ADR-0054-Nachtrag) ⇒ jede weitere Aufnahme ist
Einzelfallarbeit. **Diese Messung nicht wiederholen.**

Specs: `fix_1771_s2_playwright_ci_ampel.md` (Lane), `fix_1771_s3_e2e_listen_wachstum.md` (Wachstum,
Verfahren, Abbruchgrenze).

### Compare-Paritäts-Wächter (#2347 S1, seit 2026-10-26)

`tests/unit/test_e2e_compare_paritaet_waechter.py` (Kern-Schicht, liest nur `frontend/e2e/*.spec.ts`)
setzt die Trip/Ortsvergleich-Teilung für E2E-Specs durch, die die Pendant-Sperre nicht erfasst:

- **Regel 1:** jede `*compare*.spec.ts` hat eine kind-Schleife (`HUB_KINDS` aus `frontend/e2e/helpers.ts`
  bzw. das Altmuster `for (const … of ['Trip', 'Vergleich'])`) oder in den ersten 30 Zeilen einen Kopf
  `gz-eigenstaendig: <Begründung, mind. 15 Zeichen>` (Themen laut Epic #2345: Orte-Tab, transponierte
  Übersicht, Compare-Mail; andere Gründe zulässig, aber begründet).
- **Regel 2 (gegen Umgehung per Dateiname):** jede andere Spec, die `compare-detail-tab` ansteuert und
  weder `trip-detail-tab` noch `/trips/` noch eine kind-Schleife noch einen Kopf enthält, ist ein Verstoß.
- **Ratschenmodus:** Altbestand steht als explizite Dateinamensliste `ALTLAST` (bei Einführung 48:
  46 × Regel 1, 2 × Regel 2; S2: 41 — 39 × Regel 1, 2 × Regel 2; S3a: 34 — 32 × Regel 1,
  2 × Regel 2; S3b: 30 — 29 × Regel 1, 1 × Regel 2; S3c: 29 — 28 × Regel 1, 1 × Regel 2; S3d: 14 — 14 × Regel 1, 0 × Regel 2),
  `ALTLAST_MAX` = jeweiliger
  Scheibenstand (Literal). Rot bei neuem Verstoß außerhalb der
  Liste, bei totem oder inzwischen konformem Eintrag („Eintrag entfernen") und bei Wachstum über
  `ALTLAST_MAX`. Fällt eine Spec weg (z. B. Löschscheibe #2243), muss ihr Eintrag im selben PR raus.
- **ALTLAST leer (S4, 2026-10-30):** `ALTLAST = frozenset()`, `ALTLAST_MAX = 0`. Acht Altdateien sind
  gelöscht (Zusicherungen in `hub-anlegen-ablauf`, `hub-liste-seitenrahmen` und den erweiterten
  `hub-*`-Specs), fünf tragen einen `gz-eigenstaendig:`-Kopf (`compare-new-vorlage`,
  `issue-1080-compare-new-url`, `compare-layout-tab-dissolution`, `compare-flow-navigation`,
  `compare-editor-fidelity-s8d`; `compare-hub-fidelity-s8c` trug ihn als sechste bis #2682). Jede neue Compare-only-Spec ist ab jetzt
  sofort rot: entweder `HUB_KINDS`-Schleife oder ein Kopf, dessen Begründung **wahr** ist und das
  Trip-Pendant nennt (ein Kopf ist kein Freibrief; er wird bei jeder Änderung der Datei mitgeprüft).
- **Hub-Übersicht geteilt (#2682):** die Übersicht beider Hubs ist EIN Baustein
  (`frontend/src/lib/components/shared/hub-uebersicht/`, `context="route"|"vergleich"`);
  `compare-hub-fidelity-s8c` trägt keinen Kopf mehr und prüft per `HUB_KINDS`-Schleife beide Arten.

Neue Paritäts-Specs nutzen die dünnen Helfer `HubKind`/`HUB_KINDS`/`seedHub`/`openHub`/`hubApiPath`
(`frontend/e2e/helpers.ts`); Selektor-Unterschiede stehen als `HUB_SEL[kind]` im Spec, nicht im Helfer.
Bekannte Grenze: der Wächter erkennt die Schleife am Textmuster, nicht ob sie fachlich beide kinds prüft.

*Regel-Budget: Prüfdatum 2027-01-24, siehe Tabelle unten. Spec:
`docs/specs/modules/feat_2347_s1_paritaets_e2e.md`.*

### Dritter Playwright-Lauf: PWA-Strecke (`--project=pwa`, ab #2128)

Die PWA-Nachweise (`pwa-grundausstattung.spec.ts`, `pwa-update-und-abmelden.spec.ts`,
`pwa-offline-ansicht-mit-stand.spec.ts`, `pwa-offline-sperre-und-mandant.spec.ts`,
`pwa-update-erkennung.spec.ts` — Issue #2316, neu) laufen **nicht** über die Positivliste, sondern
über die feste Projektzuordnung in `frontend/playwright.config.ts`
(`testMatch: /pwa-.*\.spec\.ts/`, `testIgnore` schließt sie im Standardprojekt `tests` aus). Zwei
unabhängige Gründe, beide zwingend:

1. **Filter A schließt sie aus:** Die Dateien enthalten `waitForTimeout` als Nachweis für ein
   *Ausbleiben* (z. B. „die Seite hat NICHT neu geladen", „der wartende Worker hat NICHT
   übernommen") — ein Ausbleiben lässt sich nicht per Warte-Assertion erzwingen, nur abwarten.
   Aufnahme in `.github/ci_e2e_specs.txt` wäre ein Ratschen-Verstoß.
2. **Eigene Projekt-Einstellung nötig:** Alle fünf Dateien brauchen `serviceWorkers: 'allow'`; die
   Bestandsstrecke läuft bewusst mit `'block'` (Spec-AC-16), damit der seit #2128 auf jeder Seite
   registrierte Service Worker ihr Verhalten nicht verändert. Das ist eine Playwright-Projekt-
   Einstellung, keine Datei-Option — daher eigener CI-Schritt statt Aufnahme in eine der
   bestehenden Dateilisten.

Schutz gegen stilles Verschwinden einer Datei hängt hier **nicht** an einer Listenlänge, sondern an
`E2E_MIN_EXECUTED_PWA` (aktuell 61 = 60 Testfälle in 5 Dateien + `global.setup`, Issue #2316 auf den
Stand vom 2026-09-13 gehoben, Issue #2317 um den Fall AC-6 in `pwa-update-erkennung.spec.ts`
ergänzt): fällt eine Datei weg, sinkt `expected` darunter und das Gate wird rot.

**Die Reihenfolge ist kritisch: PWA-Lauf VOR dem bug-703-Ratelimit-Lauf** (gemessen 2026-09-06).
Die frühere Begründung — „unkritisch, weil `global.setup.ts` nur einloggt, wenn
`playwright/.auth/admin.json` fehlt/abgelaufen ist" (seit Issue #2390 auch, wenn der gespeicherte
Anmeldezustand vom laufenden Server abgelehnt wird: Probe `GET /api/auth/profile`, nur 200 gilt) — beschreibt nur `global.setup` und übersieht
den datei-eigenen `test.afterEach` in `pwa-update-und-abmelden.spec.ts`: der Nachweis „AC-11: Auf
allen Geräten abmelden" widerruft absichtlich **alle** Sitzungen inklusive der in `admin.json`, und
der Hook stellt sie mit **einem echten Login** wieder her. Lief bug-703 davor, war das IP-Kontingent
(30/Stunde, `internal/router/router.go:45`) leer, dieser Login lief in 429 und die Ampel wurde rot
(Playwright hängt den Hook-Fehler an das zuletzt gelaufene Ergebnis desselben Workers — gemeldet
wurde ein roter Testfall, der selbst nichts damit zu tun hatte). Innerhalb einer Stunde füllt sich
das Kontingent nicht wieder auf, ein Retry hilft nicht. bug-703 selbst braucht keinen Vorlauf und
läuft deshalb zuletzt. Details und Begründung ausführlich kommentiert in
`.github/workflows/ci.yml` (env-Block + Step „Playwright-Specs ausführen (Zweitlauf, PWA-Strecke
--project=pwa)").

### Vierter Playwright-Lauf: WebKit (`--project=webkit`, ab #4131, PWA-15)

Die iPhone-Technik ist WebKit; bis #4131 lief alles nur in Chromium. Das Projekt `webkit` (Handy-
Nachweise `mobile-bottom-nav-floating`, `mobile-konto-sheet`, `was-ist-neu`, `tastatur-speichern-sichtbar`; Service Worker gesperrt
wie im Projekt `tests`) nutzt das Gerät „iPhone 14“ (390 × 664, Touch) und **existiert nur mit
`GZ_WEBKIT=1`** in `frontend/playwright.config.ts`: Ohne die Bedingung liefe es bei jedem
Dateiaufruf der Chromium-Läufe mit und verdoppelte deren Zählschwellen. Eigener CI-Schritt
„WebKit-Lauf“ mit Schwelle `E2E_MIN_EXECUTED_WEBKIT` (nichts rot, nichts übersprungen, Mindestzahl),
nach dem PWA-Zweitlauf und vor bug-703. Aufnahme weiterer Dateien = Liste `WEBKIT_MOBIL` ergänzen und
Schwelle neu messen (`GZ_WEBKIT=1 npx playwright test --list --project=webkit`). Lokal wird nichts
gestartet (henemm-infra#1019); Nachweis allein über die CI.

**PWA-Nachweise in WebKit (`--project=webkit-pwa`, #4174):** alle `pwa-*.spec.ts` (außer Staging) mit
aktivem Service Worker, eigener CI-Schritt mit Schwelle `E2E_MIN_EXECUTED_WEBKIT_PWA`. Wo die Testtechnik
von Playwright-WebKit abweicht, gleicht `frontend/e2e/pwaFixture.ts` aus (in Chromium unverändert):
Netzausfall, Endpunktstörung und verzögerte Antworten laufen über eine Weiterleitung vor dem
Vorschau-Server, weil `setOffline`/`route` den Worker nicht erreichen. Die Weiterleitung lässt die
ausgelieferte Worker-Datei alle Speicher einmal lesend öffnen: Playwright-WebKit hält CacheStorage nur im
Arbeitsspeicher und leert sonst den Stand der Vorfassung, sobald alle Fenster zu sind (CI-Messung in
#4174). Auf einem echten iPhone ist dieser Punkt **nicht geprüft**.

**Bildschirmtastatur (#4129, PWA-09):** `frontend/src/lib/pwa/tastatur.ts` misst den von der Tastatur
verdeckten Streifen (`visualViewport`, Vorbild Paula `tastaturMessen`) und setzt `--tastatur` an `<html>`;
`EditorStickyFooter` (Trip- und Vergleichs-Anlegen) rückt mit `bottom: var(--tastatur)` darüber.
Playwright kennt keine echte Tastatur: `tastatur-speichern-sichtbar.spec.ts` ersetzt `window.visualViewport`
durch ein Objekt mit den iOS-Werten und prüft am gerenderten Fuß (Chromium und WebKit).

### Textkontrast im Browser-Test (axe color-contrast, #4136, #4176, PWA-26)

`frontend/e2e/axe-hauptansichten.spec.ts` prüft zehn Hauptansichten (Desktop und Handybreite) mit der axe-Regel `color-contrast` (WCAG-AA 4,5:1; PO-Regel „Hoher Kontrast = Lesbarkeit“). Es gibt keine Ausnahmeliste: jede Fundstelle macht den Test rot, die Meldung nennt Selektor, Messwert und das HTML des Elements. Die übrigen axe-Regeln werden bewusst nicht geprüft (PO 2026-12-29, #4177–#4180 not planned). Eine weitere Ansicht = in `ANSICHTEN` ergänzen und die Schwelle `E2E_MIN_EXECUTED_HAUPT` anpassen. Lesetext nie in `--g-ink-4`, Akzent als Text in `--g-accent-deep` (siehe design_system.md).

## Thunder-Scale-Wächter (#1480, seit 2026-08-20)

Zwei Tests blockieren jede **neue** lokale Kopie der Gewitter-Stufenskala (`NONE`/`LOW`/`MED`/
`HIGH`) — egal ob als Dict/Liste/Tupel, als if/elif-Kette, als `match/case` oder als Zahlen-
Schwellenwert-Kette. Hintergrund: #1474 fand **neun** Stellen, die diese Zuordnung selbst
nachgebaut hatten, statt sie aus der kanonischen Quelle (`src/app/thunder_scale.py`) zu lesen —
drei stürzten ab, drei sagten Falsches, eine hatte die Reihenfolge vertauscht.

| Sprachraum | Wächter-Datei | Scanfläche |
|---|---|---|
| Backend | `tests/tdd/test_thunder_scale_local_copy_guard.py` | `src/**/*.py` + `api/**/*.py` (Produktivcode), zusätzlich `tests/**/*.py` (nur Paritäts-Behauptungen) |
| Frontend | `frontend/src/lib/components/shared/weather-metrics-tab/__tests__/thunderScaleLocalCopyGuard.test.ts` | `frontend/src/**/*.{ts,svelte}` (Produktivcode), zusätzlich `frontend/**/*.test.ts` (nur Paritäts-Behauptungen) |

Schlägt einer der beiden Tests fehl, meldet er `Code reference: <Datei>:<Zeile>` — an genau der
Stelle, die eine eigene Kopie der Stufenskala anlegt.

**Was tun bei einem roten Fund:** Der saubere Weg ist fast immer, den Wert **aus der kanonischen
Quelle zu lesen** statt ihn selbst zu benennen (`src/app/thunder_scale.py` im Backend,
`frontend/src/lib/types.ts::ThunderLevel` im Frontend). Erst wenn das aus einem echten fachlichen
Grund nicht geht, kommt eine der drei Duldungsstufen infrage:

| Stufe | Wofür | Wer trägt sie ein |
|---|---|---|
| 1. Whitelist kanonischer Quellen (`ScaleSpec.canonical_symbols` / `CANONICAL_SYMBOLS`) | Ausschließlich für die kanonischen Quell-Dateien selbst (z. B. `thunder_scale.py`), symbolscharf, nicht dateiweit | Bereits gepflegt — im Alltag nicht anzufassen |
| 2. Benannte Altlasten-Basislinie (`ALTLASTEN`, nur Backend) | Ausschließlich die neun bekannten #1474-Fundstellen, symbolgeschlüsselt, darf nur **schrumpfen** | Bereits gepflegt — nie neue Einträge hinzufügen, nur sanieren und entfernen |
| 3. Marker-Kommentar an der Fundstelle | Der **einzig normale Weg für neuen Code**: eine bewusste, begründete Ausnahme | Wer die Zeile schreibt |

**Duldung per Marker-Kommentar** (Stufe 3, der einzige Weg für neue Fundstellen):

```python
# gz-thunder-scale: <mindestens 15 sinnvolle, mindestens 5 verschiedene Zeichen Begründung>
```
bzw. im Frontend `// gz-thunder-scale: <Begründung>`. „Sinnvolle Zeichen" sind Buchstaben und
Ziffern (Umlaute zählen mit), Leerzeichen/Satzzeichen/Unterstriche nicht. Eine zu kurze oder aus
Wiederholungen bestehende Begründung (`...............` oder `aaaaaaaaaaaaaaa`) bleibt rot. Der
frühere Fall `src/output/renderers/narrow.py::_SEV_TO_THUNDER_LEVEL` ist mit #4081 entfallen
(Stufe über `metric_format.tagesfenster_gewitter`).

**Regel D (Paritäts-Behauptung):** In Testdateien greift der Wächter nur, wenn eine Fixture per
Kommentar behauptet, mit der echten Quelle übereinzustimmen („1:1 aus …", „identische Reihenfolge"
u. Ä.) und dabei tatsächlich abweicht — eine bewusst vereinfachte Fixture ohne solche Behauptung
ist erlaubt.

*Regel-Budget: Prüfdatum 2026-11-01, siehe Tabelle unten. Detailmechanik, alle 24 Acceptance
Criteria und bekannte Grenzen: `docs/specs/modules/thunder_scale_guard.md`.*

## Store-Scope-Call-Guard (#2156, seit 2026-09-20)

Zwei Wächter setzen ADR-0003 (Mandantentrennung) strukturell durch, statt sie wie bisher allein
der Review-Disziplin zu überlassen:

| Sprachraum | Wächter-Datei | Scanfläche | Befundtyp |
|---|---|---|---|
| Go | `internal/handler/store_scope_call_guard_test.go` | `internal/handler/*.go` und `internal/store/*.go`, je ohne `_test.go` | Aufruf einer nutzergebundenen `*Store`-Methode **vor** der `WithUser`-Bindung; unklassifizierte oder fehlerhaft markierte Store-Methode |
| Python | `tests/test_router_user_id_required.py` | `api/routers/*.py` | Endpunkt mit `user_id`-Parameter, der einen Default trägt statt Pflichtparameter zu sein |

Die Auslösermenge des Go-Wächters ist **nirgends im Testcode kodiert**: Sie wird zur Testzeit per
`go/ast` aus `internal/store/*.go` abgeleitet (Methoden, deren Körper strukturell
`s.requireUser()` aufruft) und um die im Quelltext markierten Methoden ergänzt. Jede Abweichung
vom Regelfall steht damit begründet dort, wo sie wirkt — nicht als stille Positivliste im
Testcode (PO-Entscheid zur Spec v2.0).

### Marker-Syntax

Alle vier Marker folgen derselben Bauform: Markername, Doppelpunkt, **mindestens 15 sinnvolle
Zeichen** Begründung (Buchstaben und Ziffern zählen, Leer- und Satzzeichen nicht).

| Marker | Wo | Bedeutung |
|---|---|---|
| `// gz-store-scope-exempt: <Begründung>` | Doc-Kommentar der Methode in `internal/store/*.go` | Die Methode braucht **keine** `WithUser`-Bindung — sie nimmt die Kennung als Parameter, sucht kontoübergreifend, oder ist selbst der Bindungsmechanismus (`WithUser`). Heute **23** Stück. |
| `// gz-store-scope-required: <Begründung>` | ebenda | Die Methode ist nutzergebunden, obwohl sie `requireUser()` **nicht** ruft (baut Pfad oder Schlüssel direkt aus `s.UserID`). Heute **1** Stück: `LockBriefing`. |
| `// gz-store-scope-call: <Begründung>` | Kommentarzeile unmittelbar über der Aufrufzeile in `internal/handler/*.go` | Unterdrückt **genau diesen** Fund, wenn ein Handler eine Auslöser-Methode bewusst ohne Bindung ruft (etwa ein `requireLocalOnly`-Endpunkt). Heute **0** Stück. |
| `# gz-user-id-optional: <Begründung>` | Kommentarzeile über der Endpunkt-Funktion in `api/routers/*.py` | Erlaubt dort ausnahmsweise ein optionales `user_id`. Heute **0** Stück. |

**Der Marker muss in der Kommentargruppe stehen, die unmittelbar an die Deklaration grenzt.** Eine
Leerzeile dazwischen macht ihn zum *verwaisten* Marker und den Wächter rot. Trägt die Methode
bereits einen godoc-Kommentar, gehört der Marker als **letzte** Zeile dieser Gruppe direkt über
`func` — als erste Zeile würde er die godoc-Zusammenfassung verdrängen.

**Vier Wege, sich mit einem Marker rot zu machen** (Marker-Hygiene): doppelte Markierung (beide
Store-Marker an derselben Methode), Widerspruch (`exempt` an einer Methode, die `requireUser()`
ruft), Verwaisung (Marker an einem Namen, den es nicht gibt, oder an einer Stelle, die die Regel
ohnehin erfüllt) und eine Begründung unter 15 Zeichen. Auch ein `gz-store-scope-call`-Marker an
einer ohnehin gebundenen Aufrufstelle gilt als verwaist — sonst verrotten Marker zur stillen
Ausnahme, genau der Zustand, den die Marker-Konvention ablösen sollte.

**Marker sind Selbstauskunft, kein Beweis.** Ein falsch begründeter `gz-store-scope-exempt` an
einer tatsächlich nutzergebundenen Methode bleibt für den Wächter unsichtbar; dagegen hilft nur
Review. Die Marker machen die Ausnahme sichtbar und begründungspflichtig, sie belegen sie nicht.

*Regel-Budget: Prüfdatum 2026-12-20, siehe Tabelle unten. Alle acht Acceptance Criteria und die
bekannten Grenzen (kein interprozeduraler Fluss, keine Zweig-Analyse):
`docs/specs/modules/store_scope_call_guard.md`.*

## HERKUNFT-Zweig-Ratsche (#2276 Scheibe S6a, seit 2026-09-20)

**Ursprünglich als befristetes Messwerkzeug angelegt, seit Abschluss von S6h (2026-09-25) Dauer-Gate** für die 14 final akzeptierten HERKUNFT-Einträge (siehe Prüfdatum-Absatz unten). `frontend/src/lib/components/shared/__tests__/context_herkunft_zweige_eingefroren.test.ts`
hält eine **eingefrorene** `Datei:Zeile`-Liste (47 Einträge — unverändert seit S6d, auch nach
S6e; der Spec-Anhang misst noch 69 auf dem Vor-S6a-Stand `73f504c9`, eine davon,
`WeatherMetricsTab.svelte:577`, ist die per S6a AC-1 entfernte tote Bedingung,
`WeatherMetricsTab.svelte:1273` wurde per S6b AC-4/AC-5 **bewusst gestrichen**, nachdem der Guard
dort zeilentreu auf `if (!vergleichSpeicherung) return;` verkürzt war, S6c hat 14 der 18
`AlarmeTab.svelte`-Einträge gestrichen (`:256`, `:514`, `:533`, `:566` bleiben, Zeilennummern nach
dem Umbau), S6d hat 6 der 28 `CorridorEditor.svelte`/`CorridorEditorMobile.svelte`-Einträge
gestrichen (3 Zeilen-Paare; die übrigen 22 auf neue Zeilennummern nachgeführt, in
`BLEIBT_MIT_INHALT` inhaltlich gefesselt), und **S6e (GREEN `9d151ded`) hat 0 der drei
`VersandTab.svelte`-Einträge gestrichen** (alle drei sind Darstellungs-Zweige der
Route/Vergleich-Markup-Weiche, kein `wiz`-Symptom) — die drei wurden von `:284`/`:294`/`:330` auf
die neu gemessenen Zeilen `:348`/`:358`/`:394` nachgeführt und in `BLEIBT_MIT_INHALT` inhaltlich
gefesselt; `versandVergleichSpeicherung.ts:221` blieb dabei unverändert an Position, ohne neue
Fesselung (alter, positionsbasierter Vertrag), und **S6g (GREEN `3042b211`) hat ebenfalls 0 der
fünf `WeatherMetricsTab.svelte`-Einträge gestrichen** — sie wurden von `:545`/`:560`/`:589`/
`:602`/`:1323` auf die neu gemessenen Zeilen `:590`/`:605`/`:634`/`:647`/`:1439` nachgeführt und in
`BLEIBT_MIT_INHALT` inhaltlich gefesselt; `weatherMetricsCompareSave.ts:534` blieb dabei
unverändert an Position, ohne neue Fesselung (alter, positionsbasierter Vertrag, wie bei
`versandVergleichSpeicherung.ts:221` in S6e) (beide Einträge mit #3389 entfernt, zusammen mit
den toten `…SpeicherungAktiv`-Exporten; die Ratsche führte danach 8 Einträge; seit #3969,
Löschung von `AlarmeTab.svelte`, noch 2, `BLEIBT_MIT_INHALT` entfiel dabei als leer; seit #3741, Löschung
der toten Wertebereiche-Speicherung samt Weiche `wertebereicheVergleichSpeicherung.ts:203`, noch 1
(`EINGEFROREN_SOLL_ANZAHL = 1`))) aller produktiven
`context ===`/`context !==`-Verzweigungen unter `shared/` und vergleicht sie zur Testlaufzeit
gegen den eingefrorenen Zählbefehl (`grep -rn 'context ===\|context !=='`, ohne Tests und
Kommentare). Die Liste ist **nicht** aus dem Verzeichnis abgeleitet, sondern als Array im
Testcode hinterlegt — sonst würde ein versehentliches Leeren der Ist-Menge den Test
vakuum-grün statt rot machen (Memory `ratsche_leeren_macht_den_abhaengigen_test_vakuum_gruen`).

**Zweck: Bezugsgröße für S6b–S6h.** Issue #2276s AC-2 verlangt am Ende von S6 keine
HERKUNFT-Verzweigung mehr in `shared/` (nur noch FACHLICH oder DARSTELLEND, siehe
`docs/specs/modules/rework_2276_s6a_totcode_und_ratsche.md`, Abschnitt „Abweichung vom
Ticket-AC-2"). Ohne benannte Soll-Liste ließe sich „entfernt" nicht von „verschoben"
unterscheiden. Jede Folgescheibe (S6b Wetter-Metriken/Layout, S6c Alarme, S6d Wertebereiche,
S6e Versand, S6f Bridge-Abbau, S6g WMT-Wertprops) muss die von ihr beseitigten Zeilen **bewusst**
aus der eingefrorenen Liste streichen — ein automatischer Nachzug beim Ändern von Code unter
`shared/` ist **kein** Bugfix, sondern zerstört die Schutzwirkung, weil er jede Verschiebung
stillschweigend als „gefangen" durchwinkt statt sie erneut zu benennen. 🔴 Stand S6g (Re-Cut
gegenüber dem ursprünglichen Schnitt): S6f hat entgegen der ursprünglichen Planung **nicht** alle
HERKUNFT-Zeilen entfernt — die AC-2-Endbilanz der verbleibenden Einträge (u. a. die fünf
`WeatherMetricsTab.svelte`-Positionen, die S6g nur nachführt, nicht streicht) geht an die
Folgescheibe **S6h**, die #2276 schließt (`rework_2276_s6g_wetter_metriken_wertprops.md`,
Abschnitt „Nicht in dieser Scheibe").

**S6h hat AC-2 nicht durch vollständige Entfernung erfüllt, sondern durch finale
Kategorisierung der 47 Einträge:** 27 FACHLICH, 6 DARSTELLUNG (beide unproblematisch für AC-2)
und 14 HERKUNFT. Anders als ursprünglich geplant werden diese 14 HERKUNFT-Einträge **nicht**
entfernt, sondern vom PO als dauerhafte Abweichung von AC-2 akzeptiert — die Auflösung bräuchte
eine neue Architekturentscheidung, deren Aufwand nicht im Verhältnis zum Nutzen steht
(`docs/specs/modules/rework_2276_s6h_ac2_endbilanz.md`).

**Regel-Budget: Prüfdatum 2026-12-19, Ratsche bleibt nach S6h dauerhaft bestehen.** Kein Ersatz
für eine bestehende Regel — ursprünglich war sie von Anfang an auf Abschaltung nach S6f angelegt;
nach dem Re-Cut in S6g verschob sich das Ende auf S6h. Da S6h 14 HERKUNFT-Einträge dauerhaft
akzeptiert statt sie zu entfernen, entfällt die geplante Abschaltung: Die Ratsche bewacht diese 14
Einträge weiter als Drift-Schutz gegen unbeabsichtigtes Verschieben oder Entfernen und wird **zum
Prüfdatum nicht zurückgebaut** — abweichend von der generischen Regel-Budget-Regel (Fließtext
oben in diesem Abschnitt), weil der Fang (Schutz der PO-freigegebenen Abweichung) mit Abschluss
von S6h dauerhaft feststeht statt weiter offen zu sein. `EINGEFROREN_SOLL_ANZAHL` bleibt
unverändert 47.

## Trip-Schema-Drift-Gate `trip_schema_drift` (#2058, seit 2026-10-05)

Test-Paar `tests/test_trip_schema_drift.py` (Python) + `internal/model/trip_schema_drift_test.go`
(Go) auf der gemeinsamen, voll besetzten Fixture `tests/fixtures/trip_schema_full.json`. Beide
Seiten fahren einen echten Roundtrip (Python `_parse_trip` → `_trip_to_dict`, Go
`json.Unmarshal` → `json.Marshal`) und vergleichen die Schlüsselmengen auf Trip-, Etappen- und
Wegpunkt-Ebene mit der Fixture — in beide Richtungen. Hintergrund: Der Speicher-Merge ersetzt
Listen als Ganzes; ein nur einseitig bekanntes Feld ginge beim Speichern still verloren
(Präzedenzfall `suggestion_reason`). Entscheidung: Gate statt schlüsselbasiertem Listen-Merge.

**Benannte Allowlist** (identisch in beiden Tests): `send_premium_sms` (Trip, nur Go, aus
`report_config.send_premium_sms` abgeleitet) und `trip` (Trip, Python-Legacy-Wrapper, wird nie
geschrieben). Ein Allowlist-Eintrag, der in keinem Modell mehr vorkommt, macht den Test rot.

**Neues Trip-/Etappen-/Wegpunkt-Feld ⇒ in beiden Modellen + Fixture anlegen.** Ein Feld, das in
keinem Modell und nicht in der Fixture steht, fängt das Gate nicht — nur den einseitigen Fall.

*Regel-Budget: trip_schema_drift — Prüfdatum 2027-01-03, siehe Tabelle unten. Spec:
`docs/specs/modules/trip_schema_drift_gate.md`.*

## i18n-Ratschen (Epic #2644)

**Frontend (S4, #2649, seit 2026-10-31).** `frontend/src/lib/i18n/__tests__/keine_hartkodierten_nutzertexte.test.ts`
scannt jede `*.svelte` unter `frontend/src/` (ohne `__tests__/`, `routes/_design*`,
`routes/email-preview-dev`) mit dem Test-Hilfsmodul `__tests__/hardcode_scan.ts`: `<script>`,
`<style>`, Kommentare, `{…}`-Ausdrücke und HTML-Entities entfernen (zeilentreu), dann melden
(a) Textknoten mit ≥ 2 Buchstaben `[A-Za-zÄÖÜäöüß]`, (b) statische Werte von
`title|aria-label|placeholder|alt|label|eyebrow` (gemischte Werte mit `{…}` nicht; `eyebrow` seit #2919, 2026-11-11). Altbestand steht in
`frontend/src/lib/i18n/hardcode_allowlist.json` (Pfade relativ zu `frontend/src/`, Verzeichnis
endet auf `/`, sonst exakte Datei). **Beide Richtungen rot:** Treffer ohne Eintrag (`Datei:Zeile  "Text"`)
und Eintrag ohne Treffer — das F-Paket, das einen Bereich migriert, muss seinen Eintrag streichen
bzw. durch die noch belasteten Unterordner/Dateien ersetzen. Weniger als 150 gescannte Dateien
bricht mit „Messaufbau leer" ab (gegen vakuum-grün). Startstand per `--messen`
(2026-10-31, `4f386528a`): 253 Dateien gescannt, 115 mit Treffern, 1115 Trefferzeilen,
33 Einträge. Nicht erfasst: Texte in `<script>` und sonstige Props (außer `eyebrow="…"`, seit #2919 geprüft). `*.ts` wird seit F11 (#2660) in `lib/utils`, `lib/stores` und `lib/api.ts` gescannt.
Marken-Schriftzüge (`lib/brand/*`, „gregor"/„zwanzig") meldet der Scanner wie jeden Text; F12
(#2661) führt sie als Katalogwerte `bausteine.marke.*` (in beiden Sprachen gleich).
**Seit F12 (#2661, 2026-11-02) ist die Allowlist leer (`[]`)**; `hardcode_allowlist_leer.test.ts`
hält das fest — jeder neue hartkodierte Nutzertext ist sofort ein Treffer ohne Eintrag.
Literale in Markup-Ausdrücken (`{x ? 'a' : 'b'}`, beschriftende Attribute) prüft seit F12
`scanneAusdruecke`; die offene Liste `AUSDRUCK_OFFEN` ist seit F13 (#2764) leer. Sprachneutrale
Literale (Protokoll-Token, Kennung, Eigenname, Dateiformat) tragen am Fundort den Marker
`{/* i18n-neutral: <Begründung, ≥ 8 Zeichen> */ 'TH:H'}`; ein Literal mit Umlaut oder Signalwort
bleibt trotz Marker ein Treffer.

`katalog_schluessel_haben_verwender.test.ts` verlangt für jeden Schlüssel der vereinigten
`de`-Karte einen Verwender in `frontend/src/` (ohne `__tests__/`, `*.test.ts`, `*.spec.ts`):
Schlüssel-Literal (deckt `t`/`$t`/`tr`/`trFor` und Zuordnungstabellen wie `infoboxKeys.ts`),
Plural-Aufruf `tn`/`$tn`/`trn`/`trnFor('k', …)` für `k.one`/`k.other`, oder Kommentar
`// i18n-dynamic: <präfix>`.

*Regel-Budget: i18n-Ratsche Frontend — Prüfdatum 2027-01-28, siehe Tabelle unten. Spec:
`docs/specs/modules/i18n_s4_ratsche_frontend_2649.md`.*

**Go (G5, #2679, seit 2026-10-31).** `internal/i18n/hardcode_guard_test.go` parst (`go/parser`) jede
Nicht-Test-Datei unter `internal/{handler,mail,notify,store,middleware,resolver}` (ohne `testdata/`,
Wurzel relativ zur Testdatei) und meldet String-Literale mit Umlaut/`ß`, Umlaut-Entity (`&uuml;` …)
oder Signalwort (`nicht|fehlt|bitte|hallo|ignoriere|bestaetig*|zurueck*|abgelaufen|fehlgeschlagen`).
Ausgenommen: Argumente von `log.*`/`slog.*`/`fmt.Errorf`/`errors.New`, Struct-Tags, Importpfade,
Zeilen mit `// i18n-log` (und die Zeile darunter), Funktionen mit `i18n-log` im Doc-Kommentar.
Altbestand in `internal/i18n/hardcode_allowlist.json` (Pfade relativ zur Repo-Wurzel, Verzeichnis
endet auf `/`, sonst exakte Datei); **beide Richtungen rot** wie im Frontend. Weniger als 80
gescannte Dateien oder ein leeres Verzeichnis bricht mit „Messaufbau leer" ab. Startstand per
`GZ_I18N_GUARD_PRINT=1` (2026-10-31): 92 Dateien gescannt, 72 Befunde in 16 Dateien, 16 Einträge (nur Einzeldateien, kein Verzeichnis-Präfix).

*Regel-Budget: i18n-Ratsche Go — Prüfdatum 2027-01-28, siehe Tabelle unten. Spec:
`docs/specs/modules/i18n_g5_ratsche_go_2679.md`.*

**Python (P11, #2674, seit 2026-11-02).** `tests/test_i18n_keine_hartkodierten_nutzertexte_python.py`
parst (`ast`) `src/output/**/*.py`, `api/routers/**/*.py`, die `src/services/*.py` mit
`report|alert|notification|command|inbound|preview|comparison` im Namen sowie
`EXTRA_DATEIEN` (`weather_metrics.py`, `trip_selection.py`) und meldet String-Konstanten (auch
f-String-Teile) mit Umlaut/`ß` oder Signalwort (`nicht|bitte|keine|fehlgeschlagen|hinweis`, ganzes
Wort). Ausgenommen: Docstrings, Argumente von `t(...)`/`tn(...)`, reine Katalogschlüssel
(`bereich.gruppe.element`) und Literale in Zeilen mit `# i18n-log` (Log-/Betreiber-Texte) oder
`# i18n-fest: <Grund>` (begründet sprachfest: Eigenname, SMS-Kanal, Bot-Menü nach P7 #2669; Grund
≥ 10 Zeichen, sonst wirkungslos; #2751).
Altbestand in `tests/fixtures/i18n_python_allowlist.json` als JSON-Objekt `{"<repo-pfad>": <Baseline-Fundzahl>}`
(sortiert, nur Einzeldateien). **Zählende Ratsche, beide Richtungen rot:** Fund ohne Eintrag bzw. mehr
Funde als die Baseline (`Datei: N Funde > Baseline M` plus `Datei:Zeile: "Auszug"`), und Baseline über
der Fundzahl (mitsenken, bei 0 streichen) — die Zahl je Datei kann nur sinken. Weniger als
100 gescannte Dateien bricht mit „Messaufbau leer" ab. Messen per `python
tests/test_i18n_keine_hartkodierten_nutzertexte_python.py --messen` (stdout), `--startstand`
schreibt die Allowlist. Startstand (2026-11-02, `2175114cd`): 111 Dateien gescannt, 50 mit Fund,
222 Funde. **Endstand (2026-11-15, #2783 P13):** Allowlist leer (`{}`). Die Restfunde unter dem Renderer-Commit-Gate (`src/output/renderers/alert/`, `src/output/renderers/email/`, `trip_report.py`) sind mit `# i18n-log` bzw. `# i18n-fest: <Grund>` markiert; der tote Highlights-Pfad ist entfernt. `test_allowlist_ist_leer` läuft ohne `xfail`; jeder neue Fund ist sofort rot. Benannter Restbefund in
`tests/test_i18n_inbound_katalog_paritaet.py` (`_RESTBEFUND_P11`, Prüfdatum 2027-01-28), der rot wird,
sobald `trip_command_processor.py` ohne Fund ist.

*Regel-Budget: i18n-Ratsche Python — Prüfdatum 2027-01-28, siehe Tabelle unten. Spec:
`docs/specs/modules/i18n_p11_api_meldungen_ratsche_2674.md`.*

## Bausteine-Wächter `bausteine_waechter` (ADR-0112, #2913, seit 2026-11-10)

Erzwingt ADR-0112 „Oberflächen nur aus Design-System-Bausteinen und Tokens“ beim Merge (CI-Job
`frontend-test`, `npm test`). Test `frontend/src/lib/__tests__/bausteine_waechter.test.ts`, Regeln und
Konfiguration in `frontend/src/lib/__tests__/bausteine_waechter_regeln.ts` (Svelte-AST über
`svelte/compiler`, kein Regex für den Aufbau). Gleiches Ratschen-Muster wie `harte_farben_waechter`.

- **Regel (a) Aufbau** — nur für Dateien in `SEITEN_SCOPE` (Opt-in, startet leer; jede Scheibe von
  „Einstellungen neu“ trägt ihre neuen Seiten-/Reiter-Dateien ein): kein `<style>`, kein `style=`, keine
  `style:`-Direktive, keine Tailwind-Utility-Klassen (statisch, im Ausdruck, per `class:`-Direktive, auch auf
  Komponenten), keine rohen `<button>/<input>/<select>/<textarea>/<table>`, Komponenten-Importe nur aus
  `$lib/components/{atoms,molecules,organisms}` oder `FREIGEGEBENE_KOMPOSITIONEN`.
- **Regel (b) Tokens** — alle Dateien in `atoms/molecules/organisms` (`<style>`, `style=`, `style:`-Direktiven,
  Tailwind-Arbitrary-Werte wie `p-[12px]`): Hex, Farbfunktionen, Farbnamen, `var()` außerhalb `--g-*` und
  `px/rem/em/pt` (außer `0` und 1-px-Rahmen) sind Verstöße; `%`, `fr`, `auto`, `vh/vw`, `calc()/min()/max()`
  über Tokens sind erlaubt. Ratsche `AUSNAHMEN` = Ist-Stand je Bestandsdatei (Start 2026-11-10: 39 Dateien,
  396 Verstöße), Obergrenze darf nur sinken; neue Baustein-Dateien starten bei 0.
- **Neue-Datei-Regel** — jede `.svelte` unter `routes/` oder `lib/components/**` außerhalb der Baustein-Ordner
  steht in `SEITEN_SCOPE` oder in `BESTAND` (Start: 204 Dateien, `BESTAND_OBERGRENZE` = 204 als feste Zahl).
  Verwaiste Einträge und ein Bestand über der Obergrenze sind rot: der Bestand darf nur sinken.
- **Ausnahme:** `audit:exempt` mit Begründung in derselben Zeile oder der Zeile davor (Svelte-Kommentar
  `<!-- audit:exempt: … -->` bzw. CSS `/* audit:exempt: … */`); ohne Begründung bleibt es rot.
- **Geschlossen (Fix-Loop 1, Adversary F004/F005):** `<svelte:element>` (jedes Tag), `<style>` in
  `<svelte:head>`, `{@html}`, Spread mit `class`/`style`, Importpfade werden normalisiert
  (`$lib/components/atoms/../shared` ist fremd) und relativ aufgelöst, Barrel-Importe unter
  `lib/components/` zählen als Komponente, Importe im `<script module>`, weitere Tailwind-Präfixe
  (`table-`, `caption-`, `transform-`, `backface-`, `mask-`, `field-sizing-`, `scheme-`, `wrap-`, `contain-`,
  `prose`, `@container`); Regel (b): Farbnamen auch in Kurzschreibweisen (`border: 1px solid red`),
  Custom Properties mit Ziffern (`--g-s-2: 12px`), Großschreibung (`12PX`). Begründung bei `audit:exempt`:
  mindestens 10 Buchstaben, ein Wort mit mindestens 3.
- **Bekannte Restlücken:** Klassen nur aus Variablen (`class={cls}` ohne String-Literal) und Spread aus
  Variablen (`{...props}`), dynamische Komponenten (`<svelte:component>`, Komponente aus einer Variablen)
  und dynamische `import()`, Komponenten aus npm-Paketen (z. B. `bits-ui`) sind unsichtbar;
  Tailwind-Erkennung über eine Präfixliste (eigene Klassen mit Utility-Präfix wie `text-…` gelten als
  Utility, neue Tailwind-Präfixe fehlen bis zur Nachpflege); CSS-Deklarationen per Regex; unitlose Zahlen
  (Schriftgewicht, Zeilenhöhe) und Zeitangaben zählen nicht; Farbnamen nur aus einer festen Liste
  häufiger Namen. Tailwind-Utilities in Bausteinen (z. B. `p-4`) zählen nicht als Token-Verstoß, nur
  Arbitrary-Werte mit Hex/Maß.
- **Neuzählung Fix-Loop 1:** `AUSNAHMEN` Summe 396 → 398 (nur `organisms/PresetRail.svelte` 19 → 21),
  weiterhin 39 Dateien.
- **#3020 R2:** Restbestand gelöscht; `AUSNAHMEN` ohne `organisms/{AlertsCard,MetricOffShelf,OutboxCard,PresetRail}`
  (die Dateien bestehen nicht mehr), `BESTAND_OBERGRENZE` 162 → 155.

*Regel-Budget: Prüfdatum 2027-02-08, siehe Tabelle unten. Ersetzt das seit ADR-0111 außer Dienst gestellte
Design-Gate. Löschbedingung: kein nachweisbarer Fang bis dahin → Rückbau. Spec:
`docs/specs/modules/einstellungen_neu_neustart_adr_waechter_elementliste.md`.*

Zum Wächter gehört die **Elementliste** aus dem Mockup (Fassung 4, bis 2026-11-17 Fassung 3; ADR-0124): Generator
`scripts/elementliste_aus_mockup.ts` (Playwright per `file://`, Lauf: `cd frontend && node
--experimental-strip-types ../scripts/elementliste_aus_mockup.ts`), Artefakt
`docs/context/einstellungen_neu/elementliste.json` mit Mockup-Hash; `elementliste_aktuell.test.ts` wird rot,
wenn das Mockup geändert und die Liste nicht neu erzeugt wurde; ob Generator und Liste übereinstimmen, prüft
`elementliste-generator.mockup.spec.ts` in jedem PR im CI-Job `e2e` (#3178). Der Staging-Abgleich
`frontend/e2e/elementliste-abgleich.staging.spec.ts` (Config `playwright.elementliste.staging.config.ts`,
**nicht** im PR-CI, `assertNotProdBaseURL`) schreibt je Element `gefunden`/`abweichend`/`nicht_pruefbar`
(mit Grund) als JSON und Markdown. Start über den Starter `scripts/elementliste_abgleich.ts`:
`cd frontend && npm run elementliste:abgleich -- [--strict] [--scope <reiter[/zustand]>] [--sprache en]`
(übersetzt die Flags in `ELEMENTLISTE_STRICT/SCOPE/SPRACHE`, reicht den Exit-Code durch; `--strict` ⇒ rot bei
Abweichung oder `nicht_pruefbar`). Login mit `GZ_AUTH_USER/GZ_AUTH_PASS` nur im Speicher (fehlen sie, liest
der Starter nur diese zwei Werte aus der Staging-`.env`), keine Auth-Datei; nginx-Basic-Auth nur bei gesetztem
`GZ_VALIDATOR_*`. Fehlt dem Test-Konto ein Trip oder Orts-Vergleich, legt die Spec einen kurzlebigen
`E2E-GZ`-Datensatz an und löscht ihn. Zustände per Route-Abfangen: „lädt“ hängt die Datenabrufe auf,
„Ladefehler“ beantwortet sie mit 500, „Konto mit Lücken“ schreibt nur die lesenden Konto-Abrufe
(GET `/api/auth/profile` und die Hub-Seitendaten `__data.json`, dafür Navigation im Browser) auf
Telegram fehlt / SMS unbestätigt / Premium-SMS-Rückadresse verfallen um; Schreib-Requests laufen durch,
das Konto ändert sich nicht. Wird kein Konto-Abruf abgefangen, wird das Element mit Grund `nicht_pruefbar`.
Die Entscheidungslogik (Prod-Schutz, Scope, Route-Abfangen-Plan,
Bewertung, Bericht, Exit) liegt browserfrei in `e2e/elementliste_abgleich_logik.ts`
(`elementliste_abgleich_verdrahtung.test.ts`). Neue Seiten markieren ihre Abschnitte
mit `data-abschnitt="<name aus der Elementliste>"`, sonst bleibt ein Element `abweichend`.
Das Staging-Prüfkonto ist mit den Mockup-Beispieldaten vorbefüllt (Seed-Skript `scripts/staging_pruefkonto_mockupdaten.py`,
Runbook `docs/runbooks/staging_pruefkonto_seed.md`, #2967), damit der Abgleich dort keine Scheinabweichungen meldet.

**Bedienplan für Dialoge im Reiter Wetter (#2966, Stand 2026-11-17):** Abschnitte, die sich nur durch Bedienung
zeigen, prüft ein Bedienplan (`bedienPlan(abschnitt, lage)` in `e2e/elementliste_abgleich_logik.ts`), statt sie
nur anzuschauen: Abschnittskopf, Laden-Text (`role="status"`), Warnung (zwei Absätze), Grenzen-Dialog je Metrik
(nur Haken `grenzen-<id>` im offenen Zustand) und die vier Vorlage-Dialoge (Auswahl, Bestätigung, Speichern,
Speicherfehler). Die Haken sind `data-abschnitt`-Marker in `WetterTabInhalt`, `MetrikZeile`, `VorlageKarte` und
`SavePresetDialog`, ebenfalls unsichtbar. Der Plan stellt Dialoge nur her und speichert nichts: `schreibBefund` meldet jede schreibende Anfrage
(PUT, POST, PATCH, DELETE) während der Bedienung als Befund (Schreib-Tripwire). Lädt ein Abschnitt Daten an,
räumt `mitAufraeumen` sie auch bei Fehlern wieder weg (anlegen → arbeiten → aufräumen). Die Spec lädt die Seite
je Abschnitt neu, damit der Zustand des einen Dialogs den nächsten nicht beeinflusst.

**Ganzseiten-Abgleich / Gegenrichtung (#2913, Spec `docs/specs/modules/feat_2913_abgleich_ganzseite.md`,
Stand 2026-11-12):** Der Abgleich prüft auch die Gegenrichtung: Live-Texte unter `[data-seite="hub"]`, die weder
Listeneintrag noch Konto-Text noch Ausnahme sind, erhalten den Status `zusaetzlich` (stabile ID
`zus:<ctx>/<reiter>/<hash>`, Zahlen normalisiert). Gegenrichtung nur im Zustand normal, ohne Segment, Desktop;
fehlt der Hub-Anker, wird nie still grün gemeldet. Die Marker `data-seite="hub"` und `data-abschnitt` (in
`HubKopf`, `TripTabs`, `CompareTabs`, `VorlageKarte`, `WetterTabInhalt`) sind **unsichtbare Haken** ohne
Optik-Wirkung (nur ein stilloser Wrapper um die Reiterleiste): nicht entfernen, sonst läuft der Abgleich ins
Leere bzw. rot; ihre Golden-HTMLs (`tests/golden/f9_trip_flaechen`, `f10_vergleich_flaechen`) ziehen mit.
Besitzer-Datei `docs/context/einstellungen_neu/elementliste_besitzer.json` ordnet Einträge der Arten
`abweichend`/`nicht_pruefbar`/`zusaetzlich` einem Besitzer zu: `{ "besitzer": [ … ], "ausnahmen": [ … ] }`, je
Besitzer-Eintrag `art` = `element` (`id`), `abschnitt` (`ctx`, `reiter`, `abschnitt`; deckt alle Abweichungen des
Abschnitts) oder `zusaetzlich` (`text` oder `muster`, optional `ctx`/`reiter`), dazu Pflicht `grund` und `verweis`
(`#2913-c2`, `#2913-d`, `#2913-e` oder `#NNNN`); ein ungültiger Eintrag lässt den Parser mit Fehler abbrechen.
Ausnahmen (Text, der bewusst auf der Seite steht) brauchen Grund und Spec-Verweis.
Kategorie **„Mockup-Beispieldaten“** (Scheibe c2, #2913, Stand 2026-11-13): Kopf-Inhalte, die vom Prüf-Datensatz
abhängen (Name, Status-Pill, Meta-Zeile, Zähler, Vorlage-Stand), bekommen `verweis` `#2913` und einen `grund` mit dem
Präfix „Mockup-Beispieldaten, hängt vom Prüf-Datensatz ab: …“; belegt werden sie durch
`frontend/e2e/hub-kopf-c2-mockup.staging.spec.ts`. `#2913` (ohne Teil-Kennung) ist nach `BESITZER_VERWEIS` zulässig (`#NNNN`). Flag `--abnahme`: Exit ≠ 0, solange ein Eintrag dieser drei Arten keinen Besitzer hat (Freigaben zählen
als Besitzer). `--strict` unverändert (rot bei Abweichung oder `nicht_pruefbar`); `--abnahme` ist die mildere,
besitzerbasierte Prüfung für den Scheiben-Abschluss.
Stand 2026-11-19 (#3008, #3011): Der Platzhalter `{metrik}` in der Gegenrichtung passt nur auf bekannte Metriknamen (Registernamen aus `GET /api/metrics`, im Staging-Lauf einmal geladen, plus DE-Namen der Elementliste); ist die Menge leer, erklärt er nichts (fail-closed), und Fremdtexte mit „+ “ werden `zusaetzlich`. `{zahl}` und die Hinrichtung bleiben unverändert. `leseBesitzer` prüft zusätzlich Abschnitts-Besitzer (`ctx`, `reiter`, `abschnitt`) gegen die Elementliste; der Kern-Test `elementliste_besitzer_kern.test.ts` fängt verwaiste Einträge ohne Staging ab.

**Abnahme-Prüflauf Ganzseite (#3009, Spec `docs/specs/modules/feat_3009_abnahme_ganzseite.md`, Stand 2026-11-28):** Eigener Staging-Lauf `frontend/e2e/abnahme-3009-ganzseite.staging.spec.ts` mit Config `frontend/playwright.3009-abnahme.staging.config.ts`, nur in `/e2e-verify`, nie gegen Produktion und nicht im PR-CI. Er nimmt je Kontext (Trip, Orte, ein Ort) × vier Reiter × 1280/390 px × DE/EN die Ganzseite über `ganzseitenaufnahme.ts` auf (24 Mockup- und 48 Staging-Bilder). Der Ein-Ort-Kontext läuft über ein Wegwerf-Abo mit Namenspräfix `ABN-3009-`, das im `finally` und in `afterAll` gelöscht wird. Die Übersicht des Orte-Vergleichs nennt bei genau einem Ort nie „alle Orte“ (Regel in `docs/reference/i18n_glossar.md`, Zeile „Orte“). Start: `cd frontend && npx playwright test --config playwright.3009-abnahme.staging.config.ts`.

**Freigaben und geteilte Textknoten (#3439, Spec `docs/specs/modules/feat_3439_abgleich_freigaben.md`, Stand 2026-11-28):**
Die Datei `docs/context/einstellungen_neu/elementliste_freigaben.json` (`{ "freigaben": [ … ] }`) erlaubt bewusste Abweichungen vom Mockup. Jeder Eintrag nennt `ctx`, `reiter`, `abschnitt`, `i18n_keys` (Katalogschlüssel oder `text:<Muster bzw. Text>`), `grund` und `spec` mit AC-Nummer. `wendeFreigabenAn` macht eine Abweichung zu `freigegeben` (eigener Zähler, nie `gefunden`), nur wenn Abschnitt und Text passen. Eine Freigabe braucht immer eine Spec-Stelle; neue Einträge bekommen die AC der jeweiligen Spec. Der Abgleich erkennt außerdem **geteilte Textknoten** (AC-1): Stehen 2 bis 3 direkt benachbarte Textblöcke im selben Abschnitt, deren Verkettung mit Leerzeichen genau ein Soll trifft, gilt das als Treffer; trifft ein Einzelblock das Soll schon, gilt die Einzelbewertung. Die verbrauchten Blöcke erscheinen dann nicht als Zusatztext. Der Generator entfernt den Auswahlpfeil „▾ “ vor der Katalogsuche, damit EN-Texte wie „▾ 1 Abweichung“ nicht als Lücke gelten. Der Prüfkonto-Seed setzt je Ort das Feld `group` (Zweitzeile „Stadt · 60 m“ usw.) per Read-Modify-Write mit Merge.

**Nachzug „Was steht wo“ (#3419–#3422, Spec `docs/specs/modules/feat_3419_elementliste_nachzug.md`, Stand 2026-11-26):**
Zellmuster (`{metrik} in|im <Stelle>`) sind an ihre Tabellenzeile gebunden (#3420): Ein fehlendes Kästchen erzeugt genau
eine Abweichung, keine Reihenfolge-Kaskade (Zeilenbindung in `bewerteZelle`, `elementliste_abgleich_logik.ts`). Die
Grenzen-Abschnitte prüft der Datensatz `wetterOverrides` mit den Grenzwerten des Mockups inklusive Minuswerten
(#3421, Gültigkeit #3192 bleibt); stimmt eine Metrik mit der Vorlage ganz überein, rückt ihr Rot um 1 nach außen.
Die EN-Gegenrichtung übersetzt Metriknamen über die Namenspaare aus `daten/metrik_namen.json` und
`vergleich.zeile.*` (#3422, z. B. „Gusts 62 km/h“). Angenommene Beispielwerte der Hinrichtung (`{wert}`) erklären
die Gegenrichtung nur auf derselben Seite (ctx und Reiter, #3419 Nr. 6). Der Generator nimmt `aria-hidden`-Beschriftungen
mit `data-beschriftung="sichtbar"` und Emoji-Beispiele auf. Seed-Region ist „Münsterland“ (Runbook
`docs/runbooks/staging_pruefkonto_seed.md`).

**EN-Zuordner des Generators (#2968, Spec `docs/specs/modules/feat_2968_elementliste_en_zuordnung.md`, Stand
2026-11-19):** Grundsatz „nichts erfinden“: `text_en` kommt nur aus dem i18n-Katalog oder ist ein sprachneutrales
DE-Muster; neue Katalogschlüssel entstehen dafür nie. `ermittleEn(text, katalog, bekannte?)` prüft der Reihe nach:
exakter Katalogwert → Katalogmuster → sprachneutral → Segmente → Lücke. **Regel a** (Muster ohne Wortlaut-Hälfte):
passt ein Katalogmuster und ist **jeder** eingesetzte Wert aufgelöst (exakter Katalogwert, bekannter Metrikname,
Zahl/Einheit oder rekursiv wieder ein Muster nach Regel a, Rekursionstiefe höchstens 2), gilt der Treffer, auch
wenn der Wortlaut kürzer als die halbe Textlänge ist; sonst gilt weiter die Wortlaut-Hälfte (≥ halbe Textlänge,
Werte ≤ 40 Zeichen). **Regel b** (Segmente): ein Text mit „ · “ (auch führendes „· “) ist nur aufgelöst, wenn
jedes Segment aufgelöst ist (exakt, Regel a oder sprachneutral); `text_en` = Segment-EN mit „ · “ verbunden,
`i18n_key` null. Innerhalb eines Segments gilt die Wortlaut-Hälfte nicht, darum trifft „°C · vor der Etappe“ nie
über „{count} Etappe“. **Regel c** (sprachneutral, Feld `sprachneutral: true`, `text_en` = DE-Muster mit
`{zahl}`): nur Texte ohne Buchstaben, Zahl/Einheit (°C, km/h, mm, %, m, h), bekannte Kurz-/Protokoll-Token
(auch mit Zahlen/Zeichen dahinter, „N10“, „VS-“, „W 20-38@15“) und Eigennamen der Liste; ein deutsches Wort ist
nie sprachneutral, auch kein Metrikname. **Regel e** (Katalogwert + Zeichen): „<exakter Katalogwert> <Zeichen
ohne Buchstabe/Ziffer>“ („gelb >“) ist aufgelöst, EN = EN des Werts mit demselben Zeichen („yellow >“); die App
setzt die Grenzen-Beschriftungen so zusammen. **Regel f** (mehrdeutiges EN): steht ein DE-Text unter mehreren
Schlüsseln mit verschiedenem EN („Fertig“ ⇒ Done/Finished), trägt der Eintrag alle Kandidaten in
`text_en_alternativen`, und `erwartung(e,'en')` akzeptiert jeden davon (verankerte Alternation). Sonderfall
**Listenzeile** (#3007, `listenzeileEn`, analog `chipEn`): im Abschnitt `liste` der Reiter Etappen/Orte
ordnet der Generator Titel- und Lagezeilen den Kurzmustern `trip.hub.etappe_titel`, `vergleich.hub.ort_name`,
`vergleich.hub.ort_gruppe_hoehe` zu, wenn der allgemeine Zuordner keinen Schlüssel fand. Der EN-Abgleich (`erwartung`) prüft sprachneutrale Einträge wie das
DE-Muster, `{zahl}` nur auf Zahlen. **Regel d** (Schnappschüsse, kein Python zur Laufzeit):
`docs/context/einstellungen_neu/daten/metriknamen.json` aus `src/app/metric_catalog.py` (Drift-Test
`tests/test_2968_metriknamen_schnappschuss.py`; bei Katalogänderung neu schreiben aus dessen `erwartet()`) und
`daten/eigennamen.json` (handgepflegt, exakte Zeichenfolgen mit `quelle`, nur was im Mockup steht und kein
DE-Katalogwert ist; Test `elementliste_en_zuordnung_2968.test.ts`). Der Generator nennt am Ende die
verbleibenden EN-Lücken je Grund und Besitzer (`lueckenJeGrund`); jede Restlücke braucht einen Besitzer in
`elementliste_besitzer.json`.

**Regel g** (zusammengesetzt, #3194, Spec `docs/specs/modules/feat_3194_elementliste_en_zusammengesetzt.md`):
greift erst nach den Regeln a–f und nur für bisherige Lücken. Die exportierte Tabelle `ZUSAMMENGESETZT` nennt
je Zeile eine Folge benannter Katalogschlüssel mit Fuge, so wie die App sie zusammensetzt (Grenzen-Titel
`wetter.grenzen.oben_1`+`oben_2` bzw. `unten_1`+`unten_2` ohne Fuge; `wetter.grenzen.hinweis` bzw.
`wetter.gewitter.keins_gruen` + `wetter.grenzen.abweichend` mit Leerzeichen; Rumpf `wetter.vorlage.ersetzt_route`
bzw. `ersetzt_vergleich` + `bleibt` mit Leerzeichen). Treffer nur, wenn der Text exakt die verkettete DE-Folge
ist (`{vorlage}` = beliebiger Wert) und **jeder** Schlüssel DE und EN hat; `text_en` = EN-Folge mit derselben
Fuge, Platzhalter bleiben stehen, `i18n_key` = erster Schlüssel, `muster` = DE-Gesamtmuster (nur mit Platzhalter).
Neue Folgen nur als Tabellenzeile, nie als EN-Text.

**Sonderfall Metrik-Zeile und Metrik-Chips (#3241, Spec `docs/specs/modules/fix_3241_elementliste_en_metrikzeile_chips.md`, Stand 2026-11-28):** Im Abschnitt `metriken` hat `metrikZeileEn` Vorrang vor Regel b. „<Einheit> · <Hinweis-Schlüssel>“ wird als Ganzes gegen `wetter.hinweis.*` gelesen, nicht gesplittet (der Hinweis enthält selbst „ · “, z. B. „°C · daily high · daily low“). Der Grünbereich ohne Einheit („· grün: bis {bis}“) nutzt `wetter.gruen.*` ohne Einheit. Fehlt DE oder EN, bleibt die Zeile Lücke. Im EN-Abgleich wird jeder Metrik-Chip einzeln als „+ <EN-Name>“ aus dem Namenspaar `daten/metrik_namen.json` erwartet; ohne Paar ist er `nicht_pruefbar` („kein EN-Name für <DE-Name>“, nie geraten). Der DE-Lauf bleibt unverändert.

## Ratsche „Ein Katalog, eine Verarbeitung“ (ADR-0127, #3260, seit 2026-11-21)

Kern-Test `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py`, Erkennung
`tests/helpers/katalog_verarbeitung_scan.py`, Ausnahmeliste `tests/unit/ein_katalog_ausnahmen.json`
(Spec `docs/specs/modules/feat_3260_s1a_ratsche_ein_katalog.md`). Metrik-Wissen gehört allein in
`src/app/metric_catalog.py`, Metrik-Verarbeitung allein in `src/output/metric_format` (erlaubt sind
außerdem die Ampel-Vorlagen `src/app/ampel_templates.py`/`src/app/ampel.py`). Gescannt werden `src/`
(ohne `src/analysis/`), `api/`, `frontend/src/` (ohne Tests, `e2e/`, generierte Dateien), `internal/`,
`cmd/` (ohne `_test.go`) und `.claude/hooks/*.py`. Arten: `ID_SAMMLUNG`, `ID_VERZWEIGUNG`, `SCHWELLE`,
`VERARBEITUNG_AUSSEN` (Python, AST), `FRONTEND_LISTE`/`FRONTEND_VERZWEIGUNG`/`FRONTEND_SCHWELLE`,
`GO_LISTE`/`GO_VERZWEIGUNG`/`GO_SCHWELLE` (Token-Strom nach Entfernen der Kommentare; Listen als Klammer-Spannen,
Schwellen als `<`/`<=`/`>`/`>=` zwischen Messwert-Bezeichner bzw. Member-Ausdruck und Zahl, beide Seiten) und `VALIDATOR_IMPORT` (jeder importierte Name mit Metrik-Wissen:
`app.metric_catalog`, `app.ampel_templates`, `app.ampel`, `app.*` mit `metric`/`compare` im Namen, `output.*`,
`services.*`, auch verzögert in Funktionen; `app.config`, `i18n`, `app.models` zählen nicht). Kennungen kommen aus dem Register (`_METRICS`-Ids plus die
Alarm-Identitäten `alert_metrics`/`change_alert_metric`), nie von Hand.

**Regel: die Liste schrumpft nur.** Die Ausnahmeliste führt je Datei und Art eine Anzahl plus
`hoechststand`. Rot, wenn (a) eine Datei/Art mehr Funde hat als gelistet (Meldung nennt jede Fundstelle
mit Datei:Zeile, Art und Auszug), (b) weniger Funde als gelistet (Liste verkleinern, damit der Rückgang
festgeschrieben ist), (c) die Summe der Liste `hoechststand` übersteigt, (d) `hoechststand` größer ist als
die Konstante `HOECHSTSTAND` im Test, (e) gegenüber `origin/main` (`git show origin/main:tests/unit/ein_katalog_ausnahmen.json`)
`hoechststand` oder die Anzahl eines dort schon gelisteten Eintrags gestiegen ist — so hilft auch gemeinsames
Anheben von Liste und Konstante nicht. Ist `origin/main` nicht lesbar (kein git, flacher CI-Klon, Datei dort noch
nicht vorhanden), wird Regel e mit ausdrücklichem pytest-Skip-Grund übersprungen, nie still grün.
Startstand 2026-11-21: 457 Funde (`GO_SCHWELLE` ohne Bestand; ihre Wirksamkeit belegen die Gegenproben). Jede Scheibe von #3260 senkt die
Liste; am Ende von Schritt 6 ist sie leer. Grenzfälle werden durch Umbau oder Umbenennung aufgelöst,
nie durch Nachsicht in der Erkennung.

Stand 2026-11-28 (Scheibe D1, #3260): die Validatoren importieren `AMPEL_METRIC_IDS` und
`OUTLOOK_FRIENDLY_CAPABLE` nicht mehr; `hoechststand` in `ein_katalog_ausnahmen.json` ist 406. Stand 2026-12-06 (#3819, Schritt 6c): `hoechststand` und die Konstante `HOECHSTSTAND` stehen auf 374 (vorher 380; gesenkt, nie erhöht). Stand 2026-12-26 (#4015, Teil von #3825): `hoechststand` und `HOECHSTSTAND` stehen auf 344. Stand 2026-12-26 (#4016): beide stehen auf 284; der Ausblick je Briefing und die Grundauswahl-Tabelle sind Handregel im Prüfer, die RFC-8601-Auswertung liegt in `utils.authentication_results`. Stand 2026-12-26 (#4041, Plausibilitätsgrenzen in den Katalog): `hoechststand` und `HOECHSTSTAND` stehen auf 253 (16 SCHWELLE-Funde von `weather_metrics.py` entfallen, verbleibend 8 Wetter-Symbol- und Wolken-Emoji-Funde). Stand 2026-12-26 (#4040, Null-Regeln in Trip-Adapter, Orte-SMS und Token-Metriken in den Katalog): beide stehen auf 246 (vorher 253, gesenkt; Ausnahmeliste ohne `trip_result.py`, `orte_sms.py`, `tokens/metrics.py`). Offen bleibt `from app.loader import _DERIVED_METRIC_RULES` in `_soll_aus_konfiguration.py`, den die Ratsche nicht erfasst (Abbau in #3825). Stand 2026-12-27 (#4043, Vortags-Zeile, Briefing-Regen-Schwelle und Trend-Hinweis in den Katalog, verarbeitet in `metric_format`): `hoechststand` und `HOECHSTSTAND` stehen auf 231 (vorher 238, gesenkt). Stand 2026-12-27 (#4045, Konfidenz-Stufen und Sicht-Grenze der Mail-Bausteine in den Katalog): beide stehen auf 227. Stand 2026-12-27 (#4044, Grenzen in Risiko-Bewertung, Befehls-Antwort und Kurzfassung in den Katalog): beide stehen auf 223 (gesenkt). Stand 2026-12-27 (#4091, Zeilenbildung der Trip-Mail fragt den Katalog über `nacht_aggregation`, `nacht_hinweis_minimum`, `in_spalte_von`): beide stehen auf 96 (vorher 142 nach #4079; -13 durch #4091, -14 durch #4095 mit Metrik-Kennungen der Dienste und Kanal-Bausteine als Katalogfelder, -10 durch #4081 mit Gewitterstufe und Tagesfuß der Telegram-Kurzform, -9 durch #4096 mit Katalog-Ableitungen in Loader und Modellen, gesenkt). Stand 2026-12-27 (#4021, Go hält kein Metrik-Wissen mehr): Alarm-Namen, Standard-Schwellen, Alt-Schlüssel, Vergleichs-Aggregation, Ampel-Kennungen und Open-Meteo-Parameter stehen in erzeugten Go-Dateien (`scripts/generate_go_metrik_wissen.py`, `*.generated.go`, nie von Hand ändern). Der Paritätstest `tests/unit/test_go_metrik_wissen_paritaet_4021.py` vergleicht jede erzeugte Datei mit dem frisch aus der Python-Quelle berechneten Inhalt; die Go-Einträge der Ausnahmeliste sind entfallen, `hoechststand` und `HOECHSTSTAND` stehen auf 87 (vorher 96, gesenkt; `DefaultAlertThreshold` gelöscht). Metrik-Fakten für die Mail-Prüfer kommen aus dem Handregister `.claude/hooks/_soll_register.py`, nicht aus dem Produkt; ändert sich der Produkt-Katalog bewusst, wird das Register im selben Zug nachgezogen. Der Drift-Wächter `tests/test_soll_register_drift.py` erzwingt das und wird rot bei Abweichung (Details: `docs/reference/mail_validators.md`, Abschnitt „Soll aus der gespeicherten Konfiguration“). Stand 2026-12-27 (#4094, Tiefstwert-Quelle, Stufenwert, Hagelaussage und Ampel-Seitenbeschriftung als Katalogfelder `tiefst_quelle`/`stufenwert`/`hagel_aussage`/`ampel_seite_label`, verarbeitet in `metric_format`; Windzeile über `in_windzelle`): `hoechststand` und `HOECHSTSTAND` stehen auf 45 (−13 aus `narrow.py`, `alert/hours.py`, `alert/project.py`, `alert/render.py`). Stand 2026-12-27 (#4093, Spaltenschlüssel und Gewitter-Sonderwege der Mails aus dem Katalog: `ausblick_rang`, `stunden_grundrang`, `stunden_alt_schluessel`, `zell_sonderform`, `stunden_form` in `metric_catalog.py`, abgeleitet in `metric_format.py`; Renderer-Funde in `email/` gesenkt): `hoechststand` und `HOECHSTSTAND` stehen auf 48 (vorher 58, gesenkt). Stand 2026-12-27 (#4020, Scheibe B1, Spaltenfolge, Gruppenfolge des Reiters Wetter, Hinweis-Liste und Tages-Summe-Vorbelegung aus der einzigen Quelle statt eigener Frontend-Konstanten; `mailInhaltKonstanten.ts` gelöscht): `hoechststand` und `HOECHSTSTAND` stehen auf 17 (vorher 21; `ampelModell.ts` 2 und `mailInhaltKonstanten.ts` 1 auf 0, `metricsEditor.ts` 7 auf 6). Stand 2026-12-27 (#4020, Scheibe B2, Ableitungsregeln der Kind-Metriken aus `GET /api/metrics` statt `DERIVED_METRIC_RULES`): beide stehen auf 11 (`metricsEditor.ts` 6 auf 0). Stand 2026-12-28 (#4020, Scheibe C2, toter Route-Teil von `corridorEditorState.ts` samt Texten `layout.korridor_*` gelöscht): `hoechststand` und `HOECHSTSTAND` stehen auf 0 (vorher 4; die Ausnahmeliste ist leer). Metrik-Fakten für die Mail-Prüfer kommen aus dem Handregister `.claude/hooks/_soll_register.py`, nicht aus dem Produkt; ändert sich der Produkt-Katalog bewusst, wird das Register im selben Zug nachgezogen. Der Drift-Wächter `tests/test_soll_register_drift.py` erzwingt das und wird rot bei Abweichung (Details: `docs/reference/mail_validators.md`, Abschnitt „Soll aus der gespeicherten Konfiguration").
Zweiter Zähler, derselbe Grundsatz: die benannten Renderer-Ausnahmen der Form-Prüfung
(`RENDERER_AUSNAHMEN` in `.claude/hooks/_soll_aus_konfiguration.py`) zählt
`tests/tdd/test_validator_genau_eine_form.py` über `HOECHSTSTAND_AUSNAHMEN` (seit #3515: 0, nur sinkend).
Inhalt und Soll: `docs/reference/mail_validators.md`, Abschnitt „Eine Form je Stelle“.

**Blinde Flecken (bekannt, musterbasiert):** Messwerte mit neutralem Namen (`x > 40`, `v`, `hours`), Schwellen
über benannte Konstanten (`wind > STURM_AB`), Einzel-Nachschläge auf eine Kennung (`d["wind"]`, `.get("gust")`,
TS/Go `obj['wind'] > 3`), per String-Verkettung oder zur Laufzeit gebaute Kennungen und Sammlungen sowie
Vergleiche auf Aufrufe (`max(x) > 3`). Sie werden im Umbau mit erledigt, nicht durch Ausnahmen.

**Neu erzeugen nach einem Abbau** (der Test schreibt nie):
`uv run python -m tests.helpers.katalog_verarbeitung_scan --schreibe-ausnahmen`, danach `HOECHSTSTAND`
im Test auf den neuen `hoechststand` senken.

**Regel-Budget:** ersetzt die Entdeckungsstufe (Stufe 1) der Metrik-Listen-Ratsche aus #1856
(`tests/unit/test_metrik_listen_register_ratchet.py`, Prüfdatum 2026-11-15 abgelaufen); deren Stufe 2
(Tippfehler-Prüfung registrierter Listen) bleibt bis zum Abbau der Listen. Prüfdatum der neuen Ratsche
**2027-02-19**.

## Golden-Freigabe (#1996, seit 2026-11-29)

Golden-Dateien (`tests/golden/`) sichern nur „Ausgabe bleibt byte-gleich“, nicht „Inhalt ist richtig“.
Damit eine Regenerierung nicht still eine ungeprüfte Baseline einfriert, trägt jede Golden-Datei einen
**Freigabe-Vermerk** im Manifest `tests/golden/FREIGABE.json`: SHA-256 des Inhalts, Art, Datum, Beleg
(Issue/PR-Nummer). Der Wächter `tests/test_golden_freigabe.py` wird rot, sobald eine Golden-Datei neu,
geändert oder gelöscht ist und der Vermerk nicht passt.

**Freigabe-Art (PO-Entscheidung 2026-11-29):**

- **fachlich** — die Änderung ist für Nutzer sichtbar (anderer Wert, Text, Token, Einheit, Reihenfolge,
  neue/fehlende Zeile oder Spalte). Claude legt dem PO die gerenderte Ausgabe als **Vorschauseite**
  (vorher/nachher) zur Freigabe vor; erst nach seinem Ja wird vermerkt. Beleg = Issue/PR mit der Freigabe.
- **technisch** — nichts Nutzersichtbares ändert sich (Whitespace, Attribut-/CSS-Reihenfolge ohne
  Wirkung, Dateiname, neue Golden für bereits freigegebenes Verhalten in anderer Sprache/Variante).
  Claude prüft nach der Checkliste unten und vermerkt das Ergebnis im Issue/PR. Beleg = dieses Issue/PR.
- **bestand** — eingefrorener Stand bei Einführung (2026-11-29), nie nachträglich fachlich abgenommen.
  Wird nie neu vergeben; jede Änderung einer solchen Datei braucht eine der beiden Arten oben.

Im Zweifel ist eine Änderung **fachlich**.

**Checkliste fürs Draufschauen** (bei jeder Art, gegen den Diff der Golden-Datei): Einheiten
(°C, km/h, mm, m, %) · Ortszeiten und Zeitzone · Höhenangaben · Token-Reihenfolge und -Schreibweise
nach `docs/reference/sms_format.md` bzw. `premium_sms_format.md`/`telegram_format.md` · deutsche
Ausgabe byte-gleich, wo nur Englisch geändert wurde (ADR-0104) · keine Platzhalter, `None`, `nan`
oder leeren Zellen · Kontrast/Farben nur über bekannte Tokens (Mail-HTML).

**Vermerken** (nach Regenerierung und Prüfung):

```
uv run python3 tests/golden/freigabe.py --pruefen
uv run python3 tests/golden/freigabe.py --art technisch --beleg '#NNNN' [--notiz '…'] [PFAD …]
```

Ohne PFAD werden alle abweichenden/neuen Dateien vermerkt und Einträge gelöschter Dateien entfernt.
Prüfsummen nie von Hand nachtragen, den Wächter nie aufweichen.
**Merge-Rennen:** Ändert sich `tests/golden/` auf `main`, nachdem die CI eines PRs mit Golden- oder
Manifest-Änderung lief, vor dem Merge `origin/main` einmischen und `freigabe.py --pruefen` erneut laufen
lassen (Vorfall #3535/#3543, korrigiert in #3555).
Die Liste der `bestand`-Dateien ist eingefroren (`tests/fixtures/golden_bestand_2026-11-29.txt`,
Prüfsumme im Wächter); ein neuer Bestandsvermerk ist rot. Grenze: Python-Dateien unter `tests/golden/`
gelten als Testcode, nicht als Golden-Daten; ein von Hand gefälschter Vermerk mit richtiger Prüfsumme
ist technisch nicht zu verhindern und ein Regelverstoß, den der Diff zeigt.

*Regel-Budget: Prüfdatum 2027-02-27. Fang = eine Regenerierung, die ohne den Wächter ungeprüft als
neue Baseline eingefroren worden wäre.*

## Prod-Neustart-Sperre `prod_restart_gate.py` (#3998, seit 2026-12-25)

PreToolUse-Bash-Hook neben `prod_send_gate.py`: blockt `systemctl stop|restart|try-restart|kill|disable|mask`
auf `gregor-api`, `gregor-python`, `gregor-frontend` (mit/ohne `.service`, Listen, Muster wie `gregor-*`
oder `gregor-{api,python}`), auch hinter `sudo`, `ssh <host>`, `sh -c "…"` und in mit `;`, `&&`, `||`, `|`
verketteten Befehlen. Gezählt wird nur ein Teilbefehl, dessen Programm `systemctl` ist; Textfundstellen
(`grep`, `echo`, `gh --body`, `git commit -m`) bleiben frei, ebenso alle `-staging`-Dienste, `status`,
`start`, `journalctl` und `deploy-gregor-prod.sh`. Anlass: ein Tippfehler (Staging gemeint, Prod getroffen),
Analyse henemm-infra#189. Schutz vor Versehen, nicht vor Absicht.

**Notausweg:** dem Befehl `PROD_NEUSTART=ja ` voranstellen (Rollback, Restore). Fehlertolerant: ungültige
Eingabe oder interner Fehler ⇒ Exit 0. Tests: `tests/tdd/test_prod_restart_gate.py`.

## Aktive Hooks in `.claude/settings.json` — Kurzreferenz (Stand 2026-10-21)

Vollständige Liste der im Repo verdrahteten Hooks. Alle stehen in der geschützten Form
`if [ -f … ]; then python3 … ; fi` — **fehlt die Datei, läuft der Hook still als No-op.** Die
Workflow-Hooks (`workflow.py`, `workflow_gate`, Edit-Gate, `secret_egress_guard.py` u. a.) kommen
aus dem Plugin `agent-os-openspec` (`.claude/framework_version.json`: `plugin_mode: true`) und
liegen **nicht** in `.claude/hooks/`.

| Ereignis | Hook | Wirkung | Abschnitt / Beleg |
|---|---|---|---|
| PreToolUse Bash | `renderer_mail_gate.py` | blockt Commit an Mail-Inhalts-Dateien ohne frischen Matrix-Test + Validator | oben „Renderer-Commit-Gate" |
| PreToolUse Bash | `prod_send_gate.py` | blockt Bash-Kommandos, die einen echten Versand gegen Prod auslösen (Send-Pfad + Prod-Ziel Port 8000/8090 bzw. `gregor20.henemm.com` ohne `staging.` + kein reines GET) oder direkt `smtp.resend.com` ansprechen; eigener Notausgang: der PO tippt allein `prod-versand freigeben` → genau ein Prod-Versand in dieser Sitzung (an `session_id` gebunden, 1 h, Datei `<Haupt-Repo>/.claude/prod_send_release.json`); das allgemeine `override` öffnet dieses Gate nicht | #1148, #2125, Specs `gate_1148_prod_send_deny.md`, `gate_2125_prod_send_release.md` |
| PreToolUse Bash | `prod_restart_gate.py` | blockt `systemctl` stop/restart/try-restart/kill/disable/mask auf den drei Prod-Diensten (auch über `sudo`, `ssh`, `sh -c`, Verkettung); Notausweg `PROD_NEUSTART=ja` vorangestellt | oben „Prod-Neustart-Sperre", #3998 |
| PreToolUse Bash | `broad_test_run_gate.py` | blockt `uv run pytest` ohne benannte Testdateien | oben „Breiter Testlauf gesperrt" |
| PreToolUse Bash | `tmp_redirect_gate.py` | blockt Schreibziele (`>`, `>>`, `tee`, `--output`, `--junitxml`) in `/tmp`, `/var/tmp`, `/dev/shm` außerhalb des privaten Scratchpads `/tmp/claude-<uid>/`; Lesen, Projekt, `/dev/null` frei; fail-open; Prüfdatum 2027-02-25 | #1688 (Klartext-Lecks #1380 entstanden über `> /tmp/pytest_*.log`), `tests/tdd/test_tmp_redirect_gate.py` |
| PreToolUse Bash | `touched_tests_gate.py` | blockt Commit, der einen Test der berührten Dateien rot macht | oben „#1481 A" |
| PreToolUse Bash | `pendant_gate.py` | blockt Neuanlage einseitiger Trip-/Compare-Dateien | oben „Pendant-Sperre" |
| PreToolUse Bash | `secret_in_repo_gate.py` | blockt `git commit`, wenn eine vorgemerkte Datei den Klartextwert eines `.env`-Geheimnisses (`*_PASS`/`_TOKEN`/`_KEY`/`_SECRET`, ≥ 10 Zeichen) enthält; schaltet sich **nicht** automatisch ab, Wirksamkeitsprüfung 2026-11-04 | #1537 S1 |
| PreToolUse Write\|Edit | `test_naming_gate.py` | blockt neue issue-nummerierte Testdateien; Prüfdatum 2027-01-19 | oben „Testnamens-Gate" |
| PreToolUse Write\|Edit | `data_schema_backup.py` | Snapshot von `data/users/` nach `.backups/data-pre-rework-<ts>.tar.gz` vor Edit/Write an Schema-Dateien (Retention 20, übersprungen bei Snapshot < 5 Min) | CLAUDE.md „Daten-Schema-Reworks“, #102 |
| PostToolUse * | `secret_output_gate.py` | ersetzt Klartextwerte von `.env`-Geheimnissen in **Tool-Ergebnissen** durch `***<SCHLÜSSEL>***` | #1537 S2; repariert #1617 (Werkzeugname in Meldungen maskiert, Prüfdatum 2027-02-25) |
| UserPromptSubmit | `context_budget_guard.py` | `⚑`-Zeile ab 180k Kontext, Aufforderung zu `/clear` ab 260k; blockiert nie | CLAUDE.md „Parallele Sessions & Token-Budget" |
| UserPromptSubmit | `prod_send_release.py` | allein getippte Phrase `prod-versand freigeben` → einmalige Prod-Versand-Freigabe für diese Sitzung (1 h) für `prod_send_gate.py`, sichtbare Bestätigung; blockiert nie | #2125, Spec `gate_2125_prod_send_release.md` |
| Stop | `terminology_gate.py` | weist eine Antwort mit „Tour"/„Touren" zurück (Exit 2; Zitatzeilen `>` ausgenommen; fail-open) | Produktbegriffe Trip/Etappe/Ortsvergleich/Briefing |
| Stop | `track_token_usage.py` | schreibt Token-Verbrauch ins Workflow-State-JSON (`token_usage`); immer Exit 0 | #829 |
| Stop | `notify_sound.py` | Benachrichtigungston | — |
| SessionStart | `.claude/hooks/mq_check_messages.py` | MQ-Posteingang prüfen: auf dem Server direkt `/home/hem/claude-mq/check-messages.sh`, auf anderen Rechnern (iMac) per `ssh henemm`; nicht erreichbar → still Exit 0 (#3294) | `~/.claude/CLAUDE.md` |

**Nicht in `settings.json` verdrahtet**, aber in `.claude/hooks/` vorhanden und manuell bzw. von
Skripten/Skills aufgerufen: `staging_gate.py`, `prod_selftest.py`, `briefing_mail_validator.py`,
`email_spec_validator.py`, `official_alert_mail_validator.py`, `radar_alert_mail_validator.py`,
`e2e_frontend_browser_gate.py`, `e2e_browser_test.py`, `e2e_telegram_live.py`,
`e2e_commit_gate.py` (blockiert seit #339 nichts mehr, nur Hinweis + `detect_scope()`).

**Außer Dienst seit ADR-0111 (#2881, 2026-11-09):** das Design-Gate `pre_issue_close_design_gate.py`
(blockte `gh issue close` bei Label `design-compliance` ohne Design-Diff-Artefakt, #603) und sein
Messwerkzeug `design_fidelity_diff.py`. Der Hook-Eintrag in `.claude/settings.json` ist ausgetragen (2026-11-10), die
Skripte bleiben mit Vermerk liegen. Grund: die Soll-Bilder `claude-code-handoff/current/soll/*.png`
sind historisch (Juni 2026, zeigen u. a. den entfernten Signal-Kanal), und die Pixel-Differenz ließ auf
großen Papierflächen völlig andere Layouts bestehen. **Ersatz (Regel-Budget):** die Playwright-
Kontrast- und Paritätstests `kontrast-trip-vergleich.spec.ts` (#2879), `hub-anlegen-paritaet-flaechen.spec.ts`
(#2880), `hub-tab-bar.spec.ts` und `design-system-trip-vergleich.spec.ts` (#2881) im CI-Check `e2e`.
**Stillgelegt am 2026-11-12 (#2940):** das Datei-Claim-Gate `file_claim_gate.py` (PreToolUse
`Write|Edit`, trug bearbeitete Dateien in `.claude/file_claims.json` ein und blockte bei Belegung
durch eine andere Sitzung; PO-go 2026-08-13). Skript, Tests und (2026-11-29) der Hook-Eintrag in
`.claude/settings.json` sind entfernt; `tests/test_settings_hook_pfade.py` verhindert neue tote Einträge. Grund:
Prüfdatum 2026-11-11 erreicht, kein Fang-Nachweis in `gate-events.jsonl`, strukturell umgehbar
(nur `Write|Edit`, nicht Bash; #1197), und parallele Sitzungen arbeiten seit dem Worktree-Modell
isoliert, Kollisionen zeigen sich als Merge-Konflikt im PR.
`data_schema_backup.py` ist seit PR `tooling/hooks-pruefdaten` (2026-10-21) als PreToolUse `Write|Edit` verdrahtet (Tabelle oben); vorher fehlte der Eintrag trotz gegenteiliger Doku.

## Regel-Budget: Prüfdaten im Überblick

| Regel / Gate | Prüfdatum | Fang-Beleg bei Einführung |
|---|---|---|
| Mutations-Gegenprobe | 2026-11-01 | #1448 (2 von 3 Scheiben), #1457 (6 Findings) |
| Breiter Testlauf gesperrt | 2027-02-10 | #1477 (echter Telegram-Versand an Prod-Chat); `override` öffnet das Gate nicht mehr, Fang-Nachweis `tests/tdd/test_broad_test_run_gate_ignores_override.py` (#2227) |
| Ausgabe-Umleitung nach /tmp gesperrt `tmp_redirect_gate.py` (#1688) | 2027-02-25 | fünf weltlesbare Testausgaben mit Klartext-Zugangsdaten in drei Tagen (#1380); Fang-Nachweis `tests/tdd/test_tmp_redirect_gate.py` |
| CI-Ampel (eingeführt mit 5 Checks; seit #1771 S2 sechs, s. eigene Zeile `e2e`) | 2026-11-02 | 6 wochenlang unbemerkte test-Rote + ~5000 unbewachte tdd-Tests (#1196) |
| Pendant-Sperre (#1481 B, erweitert #2346) | 2027-01-21 (verlängert 2026-10-23, PO (Spec #2346)) | 8 Paare außerhalb der alten Reichweite (Aufmaß 2026-10-23, nachgemessen Adversary F003; Spec #2346) |
| Touched-Tests-Gate (#1481 A) | 2026-11-03 | — |
| Testnamens-Gate | 2027-01-19 (verlängert 2026-10-21, PO) | — |
| Test-Pfadregel-Ratsche (#1409) | 2026-10-27 | — |
| Secret-in-Repo-Sperre `secret_in_repo_gate.py` (#1537 S1) | 2026-11-04 (Wirksamkeitsprüfung, **keine** Selbstabschaltung) | #1537 (`GZ_AUTH_PASS` im Klartext im öffentlichen Repo) |
| Frontend-Browser-Gate (#1558) | 2026-11-05 | #1552 (Kernseite unbedienbar bei grüner Ampel) |
| 6. Check `e2e` (#1771 S2) | 2026-11-11 | offen — Kriterium: eine Regression, die die anderen fünf durchlassen |
| staging_gate — `frontend/e2e/` nicht als Code klassifiziert (#1197) | 2026-11-15 | Live erlebt 2026-08-15 (PR-Stack #1736/#1852/#1881/#1882), Fix folgt |
| Thunder-Scale-Wächter — keine neue lokale Kopie der Gewitter-Stufenskala (#1480, Backend + Frontend) | 2026-11-01 | 8 von 8 Python-Verstößen aus #1474 (`860a3baf^`) gefangen; Frontend 8 von 8 SYNTH-Formen inkl. der neunten Stelle (`['NONE','MED','HIGH','LOW']`) |
| `_SELF_EXEMPT`-Eintrag `test_gehzeit_metriken_bleiben_trip_exklusiv.py` in `test_765_backend_hygiene_compliance.py` (#1848 C) | 2026-11-17 | Kommentar-Wächter liest `src/app/metric_catalog.py` als DATEN für eine AST-Prüfung (sind in Kommentaren genannte Funktionsnamen auflösbar?) — kein Verhaltensnachweis auf Code-Strings; Freigabe Tech-Lead 2026-08-19 |
| Gestellte-Uhr-Ratsche make_trip+save_trip (#2242) | 2026-12-08 | 3 Dateien in 3 Wochen nach #2050 ungeschützt (#2242) |
| `user_id="default"`-Wächter — keine Defaults in `api/`, fixierte Bestandsliste in `src/` (#2151 Scheibe A); erweitert um Aufrufstellen-Prüfung (kein Literal `"default"` als `user_id`-Argument, `tests/test_user_id_default_guard.py`) und Test-Inventar `tests/test_test_suite_passes_user_id_explicitly.py` (#2151 Scheibe C) | 2026-12-18 | — |
| Store-Scope-Call-Guard — Store-Aufruf ohne vorherige `WithUser`-Bindung (Go, `internal/handler/store_scope_call_guard_test.go`) und `user_id` als Pflichtparameter in `api/routers/` (Python, `tests/test_router_user_id_required.py`); Ausnahmen nur als begründeter Marker im Quelltext (#2156) | 2026-12-20 | offen — startet bewusst bei 0 Befunden (24 Marker gesetzt). Kriterium: ein Handler oder Endpunkt, der ohne Bindung bzw. mit optionalem `user_id` ausgeliefert worden wäre |
| HERKUNFT-Zweig-Ratsche `context_herkunft_zweige_eingefroren.test.ts` (#2276 Scheibe S6a) — seit S6h (2026-09-25) dauerhaftes Drift-Schutz-Gate für die final 14 akzeptierten HERKUNFT-Einträge, **kein Rückbau zum Prüfdatum** (Ausnahme von der generischen Regel-Budget-Regel, siehe Fließtext oben) | 2026-12-19 | offen — startet bei 68 Fundstellen (Stand `a789b4b5`, nach S6a), 67 nach dem S6b-Rückbau von `WeatherMetricsTab.svelte:1273`, 53 nach dem S6c-Rückbau von 14 der 18 `AlarmeTab.svelte`-Einträge, 47 nach dem S6d-Rückbau von 6 der 28 `CorridorEditor.svelte`/`CorridorEditorMobile.svelte`-Einträge, unverändert 47 durch S6e, S6g und S6h (S6h kategorisiert final: 27 FACHLICH, 6 DARSTELLUNG, 14 HERKUNFT dauerhaft akzeptiert). Kriterium: eine unbeabsichtigt **verschobene** oder entfernte der 14 dauerhaften HERKUNFT-Verzweigungen, die ohne die eingefrorene Liste unbemerkt bliebe |
| Invarianten-Test Einstellung = Auslieferung (#2422 S1) | 2026-12-25 | KHW 403 (#2422): B1/B2/B3/B5 als Register-Einträge sichtbar |
| ADR-0049-Kanallisten-Ratsche `tests/test_adr0049_kanalliste_ratsche.py` — Dreier-Kanalliste ohne `premium_sms` nur mit Marke `ADR-0049` (#2229) | 2026-12-30 | — (bei Einführung 8 bewusst dreistellige Listen markiert; echter Fang offen) |
| Golden-Freigabe-Wächter `tests/test_golden_freigabe.py` + Manifest `tests/golden/FREIGABE.json` (#1996) | 2027-02-27 | offen — Startstand 321 Dateien als `bestand`; Kriterium: eine Regenerierung, die ohne Vermerk eingefroren worden wäre |
| ADR-Folgepflicht-Wächter in `tests/test_adr_index_drift.py` — jede Folgepflicht nennt `#Issue` oder einen Stand-Vermerk (#1579 Stufe 3; Erweiterung, kein neues Gate) | 2027-01-19 (wie der Index-Drift-Test) | Startstand 76 von 100 Folgepflichten ohne Issue-Bezug, bei Einführung alle eingeordnet |
| Trip-Schema-Drift-Gate `trip_schema_drift` — Test-Paar `tests/test_trip_schema_drift.py` + `internal/model/trip_schema_drift_test.go`, Allowlist `send_premium_sms`/`trip` (#2058) | 2027-01-03 | `suggestion_reason` nur in Python (Go-Editor-Save verwarf es still), bei Einführung geschlossen |
| Egress-Struktur-Wächter `tests/tdd/test_egress_single_dial_point.py` — `smtplib` (#1412 S3a) und `httpx`-POST (#1412 S3b) nur an den erlaubten Ausgängen (`TelegramOutput._post`, `SevenIoChannelBase._post`), Deckel 3 localhost-Ausnahmen | 2027-01-04 | `seven_io_base.py:171` (`httpx.post` direkt in `SevenIoChannelBase.send`) bei Einführung gefangen und in `_post` verlegt |
| Compare-Paritäts-Wächter `tests/unit/test_e2e_compare_paritaet_waechter.py` — jede `*compare*.spec.ts` bzw. Compare-Hub-Spec ohne Trip-Gegenstück braucht kind-Schleife oder `gz-eigenstaendig:`-Kopf; Altlastliste nur schrumpfend (#2347 S1, Epic #2345 P6) | 2027-01-24 | Regel 2 fand bei Einführung 2 Specs außerhalb der Compare-Dateinamen (`kanal-grenzen-ortsvergleich.staging.spec.ts`, `versand-tab-vergleich.spec.ts`); fehlende Trip-Cross-User-Schreibprüfung (geschlossen durch `hub-cross-user-write-block.spec.ts`) |
| i18n-Ratsche Frontend `keine_hartkodierten_nutzertexte.test.ts` + `katalog_schluessel_haben_verwender.test.ts` (Epic #2644, S4) — Allowlist seit F12 (#2661, 2026-11-02) leer, `hardcode_allowlist_leer.test.ts` hält sie leer | 2027-01-28 | offen — Endstand 2026-11-02: 0 Einträge; Startstand 2026-10-31 (`4f386528a`): 115 Dateien mit 1115 Trefferzeilen in 33 Allowlist-Einträgen; Kriterium: ein neuer hartkodierter Nutzertext oder verwaister Katalogschlüssel, der ohne die Ratsche ausgeliefert worden wäre |
| i18n-Ratsche Go (`internal/i18n/hardcode_guard_test.go`, Allowlist `internal/i18n/hardcode_allowlist.json`, #2679) | 2027-01-28 | Startstand = alle Fundstellen vom Tag der Einführung (2026-10-31: 72 Befunde in 16 Dateien, 16 Einträge (nur Einzeldateien, kein Verzeichnis-Präfix)); Endstand 2026-11-02: 0 Einträge (`[]`) |
| i18n-Ratsche Python (`tests/test_i18n_keine_hartkodierten_nutzertexte_python.py`, Allowlist `tests/fixtures/i18n_python_allowlist.json`, #2674) | 2027-01-28 | — (Startstand 2026-11-02: 222 Funde in 50 Dateien; Endstand 2026-11-15 (#2783): 0 Einträge (`{}`), `test_allowlist_ist_leer` ohne `xfail`; Stand nach #2751 Teil 2 waren es 17 Funde in 7 Einträgen (nur Renderer-Gate-Dateien)) |
| i18n-Paritätstests je Katalog (Frontend `paritaet_de_en.test.ts`, Python `test_i18n_*_katalog_paritaet.py`, Go `katalog_paritaet_test.go`; Epic #2644) | 2027-01-31 | eingeführt im Epic #2644 (Frontend laut Testkopf mit #2647); Kriterium: ein Schlüssel nur in `de` oder ein Platzhalter, der in einer Sprache fehlt |
| Bausteine-Wächter `bausteine_waechter` (ADR-0112, #2913) — Regel (a) Aufbau für `SEITEN_SCOPE`, Regel (b) Tokens als Ratsche `AUSNAHMEN`, Neue-Datei-Regel mit `BESTAND`; ersetzt das Design-Gate (ADR-0111) | 2027-02-08 | offen — Start 2026-11-10: `SEITEN_SCOPE` leer, 204 Bestandsdateien, 39 Bausteine mit 396 Token-Verstößen (398 nach Verschärfung Fix-Loop 1). Löschbedingung: kein nachweisbarer Fang (kein Merge mit echtem Verstoß aufgehalten, kein fehlender Baustein durch ihn zuerst ins System gebracht) → Rückbau |
| i18n-Token-Wächter `tests/test_metric_tokens_eingefroren.py` (Fixture `tests/fixtures/metric_tokens_frozen.json`, Epic #2644 P1) | 2027-01-31 | eingeführt im Epic #2644 (laut Konvention P1); Kriterium: eine Übersetzung oder Umbenennung von `col_label`, `compact_label` oder `sms_code`, die sonst still in Kanäle wanderte |
| Ratsche „Ein Katalog, eine Verarbeitung“ `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` (ADR-0127, #3260); ersetzt die Entdeckungsstufe der Metrik-Listen-Ratsche (#1856) | 2027-02-19 | offen — Startstand 2026-11-21: 457 Funde in der Ausnahmeliste; Kriterium: eine neue zweite Liste, Verzweigung, feste Schwelle oder ein Validator-Produktimport, der ohne die Ratsche ausgeliefert worden wäre |
| Echtbaum-Ratsche `tests/tdd/test_xdist_echtbaum_ratsche.py` — Echtbaum-Zugriff nur in der seriellen Gruppe `echtdaten` (#3209, CI parallel) | 2027-02-20 | Einführung: 44 Testdateien mit Echtbaum-Zugriff, alle bei Einführung in die Gruppe aufgenommen (u. a. 12 Leser materialisierter Kopien, ~30 Module mit Schreib-/Aufräumzugriffen am echten Baum); Kriterium: ein neuer Echtbaum-Zugriff ohne Gruppe, der unter xdist Fehlalarme oder Datenrennen ausgelöst hätte |
| Parsebarkeits-Prüfung `tests/tdd/test_bezeichner_vorfilter.py` und Bezeichner-Vorfilter der Scanner-Ratschen (#3279) | 2027-02-22 | offen — Startstand 2026-11-24: 0 unparsbare Dateien; Kriterium: eine kaputte `.py` unter `tests/` oder ein zu strenger Filter, der ohne die Prüfung unbemerkt geblieben wäre |
| Ratsche „Vorlagen ⇒ Ampel-Leser“ `tests/tdd/test_3645_legende_vorlagen_ratsche.py` (#3645) — jede Metrik mit Grenzwert in `AMPEL_TEMPLATES` liegt in `AMPEL_LESER ∪ AMPEL_ABGELEITET` oder in der benannten Ausnahmeliste im Test (Einführung: `freezing_level`, `snowfall_limit` → #2799) | 2027-03-01 | offen — Einführung 2026-12-01; Kriterium: eine Vorlage-Metrik mit Grenzwert, die die Ampel nicht liest und nicht als Ausnahme benannt ist, oder eine veraltete Ausnahme (Gegenrichtung) |
| Prozessregel „tote Tests mitentfernen“: abgelöste Funktion ⇒ zugehörige Tests im selben Umbau entfernen, Beleg im PR (#3207, `workflow_und_agenten.md` Regel-Budget; kein Gate, nur Doku-Compliance-Test `tests/test_regel_tote_tests_mitentfernen_pruefdatum.py`) | 2027-02-19 | Einführung: Inventur #3207 fand tote Tests aus Signal, der alten Python-Oberfläche, Telegram-Altzeilen, Befehlsblock und alten Reitern. Fang-Maß am Prüfdatum: Zahl der seither neu entstandenen toten Tests bzw. im selben Umbau mitentfernten Tests |
| Ablöse-Wächter `tests/test_spec_supersedes_drift.py` — `supersedes`/`superseded_by` in Spec-Köpfen beidseitig, Ziele existieren, `supersedes:` Pflicht ab `created` 2026-12-05, fünf Live-Specs nicht `draft` (#3817, Epic #3260 Schritt 6) | 2027-03-05 | Einführung 2026-12-05: 28 Befunde im Bestand (4 fehlende Rückverweise der Schritte 1 bis 4, 15 Altlücken ohne Gegenseite, 4 neue Specs ohne Key, 5 Live-Specs auf `draft`) sowie die fehlenden Seiten der rückwirkenden Paare, alle nachgezogen; Kriterium: eine abgelöste Spec ohne Rückverweis oder ein totes Ziel, das ohne den Wächter ausgeliefert worden wäre |

**Weitere Prüfdaten, die nur im Code stehen** (Abgleich 2026-10-21 per
`grep -rn "Prüfdatum\|Pruefdatum" tests .claude/hooks`; Fang-Beleg hier nicht erhoben):

| Wächter-Datei | Prüfdatum |
|---|---|
| `tests/test_adr_index_drift.py` (ADR-Index ↔ Dateien, in CLAUDE.md genannt) | 2027-01-19 (verlängert 2026-10-21, PO: Doku-Audit fand reale Drift) |
| `tests/test_api_contract_drift.py` (Routen + Kern-Struct-Tags ↔ `api_contract.md`) | 2027-01-19 (verlängert 2026-10-21, PO: Doku-Audit fand reale Drift) |
| `tests/test_resolution_loss_guard.py` | 2026-10-26 |
| `tests/test_success_status_guard.py` | 2026-10-26 |
| `tests/unit/test_compare_hourly_vocabulary_single_source.py` | 2026-10-30 |
| `tests/unit/test_sms_token_symbol_register_ratchet.py` | 2026-10-30 |
| `tests/tdd/test_data_root_hardcoding_ratchet.py` | 2026-11-07 |
| `tests/tdd/test_fixture_wallclock_ratchet.py` | 2026-11-08 |
| `tests/unit/test_metrik_listen_register_ratchet.py` (+ `tests/helpers/metrik_listen_scan.py`) | 2026-11-15 (Stufe 1 ersetzt durch die Ratsche „Ein Katalog, eine Verarbeitung“, #3260; Stufe 2 bleibt bis zum Abbau der Listen) |
| `tests/test_output_timezone_guard.py` | 2026-11-18 |
| `tests/test_pii_log_guard.py` | 2026-12-26 |
| Funktionsseiten-Prüfregeln (#3324): Drift-Test Ortsvergleich-Befehlssatz `tests/test_funktionen_befehle_drift.py` gegen `command_rows()`, Ratschlag-Erkennung im Katalogtest `frontend/src/lib/i18n/__tests__/funktionen_seite.test.ts`, Personendaten-Wächter im Renderer-Bildpfad `tests/test_funktionen_renderer_waechter.py` | 2027-02-22 | offen — Kriterium: ein Befehlswort, das im Ortsvergleich-Satz fehlt oder ein Nur-Trip-Befehl, der hineinrutscht; eine empfehlende Formulierung in `funktionen.*`; eine echt aussehende Nummer, die in einem Renderer-Bild landen würde |

Am Prüfdatum gilt: kein nachweisbarer Fang → **Rückbau**. Wirkmodell:
`docs/analysis/backlog-spirale-2026-07.md`.

## Grundprinzip aller Wächter

Beide Commit-Gates aus #1481 — und das Frontend-Browser-Gate — lassen bei **eigener** Störung immer
durch und sagen es. Ein defektes Gate darf nie die Ursache sein, dass nicht mehr gearbeitet werden
kann. Umgekehrt gilt: „Nachweis nicht erbringbar" ist **kein** Gate-Defekt und blockiert.
