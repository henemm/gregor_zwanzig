# Gregor Zwanzig

Headless-Service, der Wetterdaten normalisiert und als kompakte Reports ausgibt (SMS bis 160 Zeichen, E-Mail mit Tabellen, Telegram, Premium-SMS). Zielgruppe: Weitwanderer (z. B. GR20) mit eingeschränkter Konnektivität. Läuft auf `gregor20.henemm.com`. Diese Datei wird bei jeder Anfrage mitgeladen: nur Entscheidungen und Fakten, Detailmechanik steht in `docs/reference/` (Wegweiser `docs/README.md`). Obergrenze 120 Zeilen / 12 KB (`tests/test_claude_md_budget.py`).

<!-- vorlage:rollen -->
## Rollen und Zusammenarbeit (PO-Vorgabe 2026-12-28, gilt für jede Sitzung, auch Cloud)

**Rollen**
- **Henning ist Product Owner**, kein Programmierer: er bestimmt Was und Warum, Umfang, Prioritäten und Akzeptanz. Er schaut nie in Git, PRs oder CI.
- **Claude ist Tech Lead und Entwickler**: entscheidet Wie und Womit selbst, ohne Rückfrage, nach etablierter Praxis und den Entscheidungen dieses Repos (Issues, ADRs, Doku). Keine Abkürzungen, keine Experimente am Live-System, keine eigenmächtige Neuauslegung des Auftrags.
- **Git ist allein Claudes Sache**: Arbeitskopie, Commit, PR, CI abwarten, Merge, Ausliefern, Issues, ohne Rückfrage und ohne Bericht darüber.
- **Probleme selbst bis zum Ende lösen**: blockiert ein Mechanismus (Hook, Berechtigung), wird er repariert; nie Arbeit oder ein Befehl an Henning.
- **Gefragt wird nur nach dem Produkt** (Richtung, Umfang, Gestaltung, Kosten, Unumkehrbares), über den Leitstand des Projekts; ohne Leitstand Henning per `AskUserQuestion`, mit Kontext vorab und einer begründeten Empfehlung. Freigabewörter gibt es nicht.
- **Hennings Geräte nur auf sein Wort**: keine Aktion auf seinem iPhone, iPad, Watch oder Mac als Zielgerät (installieren, starten, messen, lesen), bis er wörtlich „jetzt ist ein Test möglich“ schreibt, und dann nur für diesen einen Durchgang. Simulator und eigene Rechner sind frei.
- **Antworten an Henning** in Alltagssprache: Ergebnis zuerst, dann nur, was er entscheiden muss; keine Git- oder Technikwörter, keine Dateinamen, Nummern oder Befehle.
- **Aufgaben nur als GitHub-Issues** in diesem Repo; ein Issue schließt erst, wenn es end-to-end erledigt ist.

**Qualität**
- **Erst verstehen, dann bauen**: Problem in zwei Sätzen, bei Fehlern recherchieren, nachstellen, Ursache mit Codestelle belegen; keine spekulativen Fixes.
- **Tests beweisen Nutzen**: für Logik und für jede sichtbare Änderung ein Test, der zuerst rot und dann grün ist.
- **Benutzen statt nur bauen**: vor der Übergabe das Ergebnis so durchspielen, wie Henning es benutzt (App im Simulator, Seite im Browser, Dienst per Aufruf), mit dem Stand, den er bekommt; Beleg ins Issue.
- **Klein und sauber**: höchstens 4–5 Dateien und ±250 Zeilen App-Code je Änderung (Testcode zählt nicht), darüber aufteilen; keine Seiteneffekte, kein Nebenbei-Umbau, keine neue Abhängigkeit ohne Hennings Ja.
- **Sichtbare Umgestaltung erst als Entwurf**: vor dem Bauen „Heute“ neben „Entwurf“ (hell, mit mindestens einer Alternative) zur Auswahl über den Leitstand, außer das Bedienkonzept (`~/.claude/pwa-standard.md`) regelt es schon; gewählte Variante und neue Texte wörtlich ins Issue.
- **Zweiter Prüfblick bei echtem Risiko** (Daten, Sicherheit, Geld, schwer Umkehrbares): Gegenprüfung durch einen frischen Teilagenten vor dem Merge.
- **Fertig** heißt: Build und alle Tests grün, CI grün vor dem Merge, Durchlauf belegt, Doku und Issue aktuell, ausgeliefert und dort eingeschaltet, wo Henning es benutzt.

**Ablauf je Ticket** (ohne Phasen)
1. Ticket lesen (`gh issue view <N> --json …`), dazu laufende Sitzungen und offene PRs; Belegtes nicht anfassen.
2. Am Issue eintragen, eigene Arbeitskopie anlegen.
3. Bauen, testen, benutzen wie oben.
4. Ausliefern per PR mit `Closes #<N>`, CI abwarten, Merge.
5. Issue schließen, eigene Reste wegräumen, Ergebnis in Alltagssprache melden.
<!-- /vorlage:rollen -->

## Projekt
- **Technik:** Python (uv, pytest) für den Core (`api/`, `src/`), Go-API (`cmd/`, `internal/`, Port 8090), SvelteKit-Frontend (`frontend/`). Fluss: Frontend → Go-API (Auth, Mandantentrennung, Persistenz, einziger Cron-Taktgeber über `POST /api/scheduler/*`) → Python-Core (FastAPI, intern Port 8000: Provider → Risk Engine → Renderer → Kanal). Details: `docs/features/architecture.md`.
- **Kanäle (vier):** E-Mail, Telegram, SMS, Premium-SMS (Garmin inReach, ADR-0049); Signal ist entfernt (ADR-0004). **Alle gleichrangig, kein Kanal ersetzt einen anderen:** die Empfangslage unterwegs ist unvorhersehbar, daher beantwortet jeder Kanal jede Frage mit demselben Inhalt und Alarme erreichen alle Kanäle (ADR-0095). **Premium-SMS-Reichweite:** Versandkanal in Trip- und Ortsvergleich-Briefing und Alarm-Kanal für alle Alarmarten über die geteilte Kanal-Auflösung.
- **Zweisprachig DE/EN (ADR-0104):** Sprache am Nutzer (`language`); Protokoll-Token (`sms_code`, `compact_label`, Kürzel) nie übersetzen, neue Nutzertexte nur über den Katalog (`docs/reference/i18n_konventionen.md`).
- **Multi-User:** Daten je Nutzer unter `data/users/<user_id>/`; Isolation über `s.WithUser(…UserIDFromContext…)` (Go) bzw. `user_id` (Python). **Immer die echte `user_id` aus dem Auth-Kontext, nie Fallback `"default"`** (Cross-User-Datenleck); jeder datenbewegende Endpoint bekommt einen Test mit zwei Nutzern. „Senden“ heißt an die Empfänger dieses Nutzers, nie systemseitig „an mich“.
- **Betrieb:** Produktion https://gregor20.henemm.com (Systemd `gregor-python`, `gregor-api`, `gregor-frontend`), Staging https://staging.gregor20.henemm.com (je mit Suffix `-staging`). Monitoring (`last_run`), Pre-Test-Validierung (`python3 .claude/validate.py`) und Betriebsdetails: `docs/reference/operations_playbook.md`.

| Dokument | Inhalt |
|---|---|
| `docs/reference/api_contract.md` | SSOT: DTOs und Datenformate |
| `docs/reference/operations_playbook.md` | Liefer-Workflow, Deploy, Rollback, Staging, Betrieb |
| `docs/reference/gates_und_ratschen.md` | Gates, Ratschen, Test-Politik, Prüfdaten |
| `docs/reference/workflow_und_agenten.md` | Agenten, Nebenbefund-Triage, Messaging |
| `docs/reference/mail_validators.md` | Mail-Validatoren, Marker-Header, Schwellen |
| `docs/adr/README.md` | Architektur-Entscheidungen |

**ADRs:** vor Änderungen an Entscheidungsflächen (Kanäle, Provider, Datenmodell, Auth, Editor-Paradigma, Test- und Deploy-Strategie) `docs/adr/` lesen. Eine Entscheidung wird nie still rückgängig gemacht: Abweichung heißt neues ADR („Abgelöst durch“).

## Test-Politik: Zwei Schichten
Verboten ist **Mock-Theater** (`Mock()`/`patch()`/`MagicMock`, die nur die Annahme spiegeln) und Dateiinhalt-Checks als Verhaltensnachweis (Ausnahme `# doc-compliance-test`). Die Kern-Schicht (deterministisch, ohne Netz) ist immer 100 % grün, die Live-E2E-Schicht läuft nur im Deploy; ein Bug wird erst aus Nutzersicht rot nachgewiesen. Bei der Gegenprüfung werden Mutationen nur per String-Ersetzung mit externer Sicherungskopie gemacht, **nie `git checkout/stash/reset`**. **`uv run pytest` ohne benannte Testdateien ist gesperrt** (#1477); Tabelle und Ausnahmen: `docs/reference/gates_und_ratschen.md`.

## Ausliefern und E2E-Verifikation
Verifikation läuft nach dem Push gegen Staging, **nie** durch lokalen Neustart des Live-Servers (= Produktion). Prod-Deploy braucht den frischen Nachweis `.claude/e2e_verified/<sha>.json`; Issue-Close nur bei Selftest-Exit 0. `main` ändert sich nur per Pull Request mit allen 6 CI-Checks grün (`test`, `lint`, `go-test`, `svelte-check`, `frontend-test`, `e2e`); Merge `gh pr merge --merge --delete-branch`, Deploy `deploy-gregor-prod.sh` plus `prod_selftest.py` durch Claude. Schritte, Doku-Ausnahme und Verbote: `docs/reference/operations_playbook.md`.

## Parallele Sessions
Code-Änderungen nie im Haupt-Checkout `/home/hem/gregor_zwanzig` (Deploys setzen ihn per `reset --hard origin/main` zurück), sondern in einer isolierten Kopie: `bash .claude/tools/gz-workspace new <name>` (unter `/home/hem/gz-workspaces/<name>`) bzw. `EnterWorktree`; nach jedem Issue sofort committen. Diese Instanz heißt `gregor`. **VERBOTEN: MQ-Nachrichten `gregor` → `gregor`**; Sitzungen im selben Projekt nutzen `SendMessage`, MQ nur instanzübergreifend.

## Mail-Validatoren & Renderer-Gate
Je Mail-Pfad ein Validator (`.claude/hooks/`) gegen **echt zugestellte Staging-Mail** im Stalwart-Testpostfach (nie Mock oder Gmail), u. a. Orte-Mail (Übersicht) `email_spec_validator.py` (früher Orts-Vergleich, `--min-locations`; Exit 0 = „E2E bestanden“) und Trip-Briefing `briefing_mail_validator.py`. Das Renderer-Commit-Gate blockt Mail-Commits, bis Modus-Matrix-Test und Validator frisch grün sind. Mehr: `docs/reference/mail_validators.md`.

## Design
**Hoher Kontrast = Lesbarkeit** gewinnt gegen weiche Optik (WCAG-AA, PO-bestätigt 2026-05-25), Details `docs/reference/design_system.md`. **PWA-Standard:** vor jeder Arbeit an der Web-App `docs/pwa-standard.md` lesen (Kopie aus henemm-infra, hier nicht ändern) und die Vorbilder übernehmen; Ausnahmen in `docs/pwa-standard.json`.

## Trip/Ortsvergleich-Code-Teilung (PO-Vorgabe, mehrfach bekräftigt)
Der Compare-Editor funktioniert wie der Trip-Editor; EIN Code mit `context="route"|"vergleich"` für Editor-Rahmen, Reiter Wetter/Zustellung (`frontend/src/lib/components/shared/`), Liste → Detail-Hub → Anlegen, Datenmodell. Anlegen nach Trip-Muster, **nicht erneut vorlegen**. Compare-eigen nur: Orte-Tab, transponierte Übersicht, Compare-Mail-Template; jede neue Komponente mit Pendant ist ein Verstoß. Volltext: `docs/reference/gates_und_ratschen.md`.

## Verbote und Besonderheiten
- **Confidence nicht wählbar (#710, final):** `confidence_pct` ist nur Verlässlichkeits-Hinweis im E-Mail-Text oder intern, kein SMS-Token, **nie** in Editor, Wizard, Metrik-Auswahl oder Etappen-Spalte.
- **Schema-Änderungen an Bestandsdaten:** Read-Modify-Write mit Merge (Objekt laden, nur geänderte Felder überschreiben), **nie Replace** (#102, Datenverlust); Edits an Schema-Dateien lösen den Pre-Snapshot-Hook `data_schema_backup.py` aus. Details: `docs/reference/operations_playbook.md`.
- **Backlog:** Einordnung (Ort, Art, Meilenstein, Epic, Priorität) nach `.github/einordnung.md`; Nebenbefunde und Regel-Budget (neue Pflicht-Regel ersetzt eine alte oder hat Prüfdatum +90 Tage): `docs/reference/workflow_und_agenten.md`.
- **Hooks im Repo** (`.claude/hooks/`, Gates) sind Leitplanken; blockiert eines und die Meldung reicht nicht: `docs/reference/gates_und_ratschen.md`.
