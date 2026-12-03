# Adversary Dialog — adr-3314-auto-freigabe
Spec: docs/specs/modules/adr_3314_auto_freigabe.md
Datum: 2026-12-03 20:58

## Checkliste
- [x] **Input:** Die vier Doku-Stellen (CLAUDE.md, workflow_und_agenten.md, commands/README.md, ADR-0099) verlangen heute die Freigabe jeder Spec.
- [x] **Output:** Alle nennen die Auto-Modus-Ausnahme und verweisen auf ADR-0135; ADR-0135 existiert und steht im Index.
- [x] **Side effects:** keine; keine neuen Permissions, AppStorage-Keys oder Dependencies.
- [x] **AC-1:** Given ein Workflow im Auto-Modus mit grüner Ampel im PO-Briefing / When `workflow.py auto-approve` die Spec prüft / Then gilt sie laut Doku als freigegeben und der Workflow läuft ohne PO-Rückfrage weiter.
- [x] **AC-2:** Given der Modus manual oder eine rote bzw. fehlende Ampel / When eine Spec freizugeben ist / Then bleibt die Freigabe beim PO als getippte Zeile `approved`/`freigabe`.
- [x] **AC-3:** Given die Stellen CLAUDE.md, `workflow_und_agenten.md`, `.claude/commands/README.md` und ADR-0099 / When der Wächtertest sie prüft / Then verlangt keine mehr die Freigabe jeder Spec ohne Auto-Modus-Ausnahme.
- [x] **AC-4:** Given das ADR-Verzeichnis / When der Index-Drift-Test läuft / Then existiert ADR-0135, steht im Index, und der Status von ADR-0099 („Teilweise abgelöst durch ADR-0135 (Punkt 1)“) ist in Datei und Index identisch.
- [x] **AC-5:** Given CLAUDE.md nach der Angleichung / When der Budget-Test läuft / Then bleibt sie höchstens bei 12288 Bytes und 120 Zeilen.
- [x] **AC-6:** Given eine Cloud-Sitzung ohne Benutzer-Settings oder PyYAML / When die Doku den Geltungsbereich beschreibt / Then steht dort, dass der Modus manual gilt und die Cloud-Angleichung als Folge-Issue #3761 geführt wird.

## Dialog

### Runde 1
**Adversary:** AMBIGUOUS, F001-F003 (Details unten, Abschnitt "Stand vor Runde 3").
**Implementierer:** F001-F003 behoben (siehe unten).

### Runde 2
**Adversary:** BROKEN, F004/F005 (Details unten).
**Implementierer:** Wächtertest in Runde 3 geschärft (siehe unten).

## Herkunft der Vorbedingungen

<!-- vom Prüfer auszufüllen, siehe `precondition_origins.py` -->

## Verdict

VERDICT: VERIFIED

## Stand vor Runde 3 (Übergabe an frische Sitzung, Kontext voll)

### Runde 1 — Adversary: AMBIGUOUS
- F001 (MEDIUM): Widerspruch „Spec-Freigabe per AskUserQuestion“ (CLAUDE.md:11, ADR-0135 Punkt 2, Spec AC-2) gegen Plugin-Mechanik „getippte Zeile“ (workflow_und_agenten.md:25).
- F002 (MEDIUM): Wächter prüfte nur Teilstrings, 14 Mutationen überlebten.
- F003 (LOW): ADR-0099 Rumpf Punkt 1 ohne Verweis auf ADR-0135.
**Implementierer:** Spec AC-2 auf „getippte Zeile“ präzisiert und neu freigegeben (Ampel grün, auto-approve); CLAUDE.md:11/53, ADR-0135 Punkt 2/4, ADR-0099 Punkt 1, workflow_und_agenten.md:21 angepasst; Wächter absatz-/punktgenau neu.

### Runde 2 — Adversary: BROKEN
F001–F003 geschlossen. Neu F004 (MEDIUM): Polarität grün/rot und Klauseln ungeprüft — Mutationen M03 (ADR-0135 „ohne PyYAML“→„mit“), M07 (Tabellenzeile /30-write-spec), M09 (README „roter Ampel“), M16 (CLAUDE.md „rote Ampel gibt frei“), M21 (Ausnahmeklausel zurück auf „Gilt auch für Spec-Freigaben“), M22 (Kopf workflow_und_agenten.md ohne ADR-0135) überlebten. F005 (LOW): Statustext ADR-0099 Datei/Index nur als Klasse verglichen (M24), M23 Folgepflicht #3761.

### Runde 3 — Implementierer
Nur tests/test_adr_3314_auto_freigabe.py geschärft: Polarität („grüne Briefing-Ampel“, `\brot` ausgeschlossen) in CLAUDE.md- und README-Test; neue Tests für Rückfrage-Absatz (getippt-Ausnahme, kein „Gilt auch für Spec-Freigaben“), Tabellenzeile + Kopf (ADR-0135), Status-Klammer ADR-0099 Datei/Index wortgleich inkl. „Issue #3314“, Folgepflicht #3761; PyYAML-Satz per Regex. Eigene Gegenprobe: M03, M07, M09, M16, M21, M22, M24a/b, M23 alle rot. 82 passed (6 benannte Dateien).
**Offen:** Adversary Runde 3 (letzte erlaubte Runde nach BROKEN) — nur Prüfung F004/F005 + Stichproben, danach Protokoll-Checkliste abhaken, add-artifact, stamp, qa_gate --checklist.

### Runde 3 — Adversary: VERIFIED
Tests: `uv run pytest tests/test_adr_3314_auto_freigabe.py tests/test_adr_index_drift.py tests/test_claude_md_budget.py -q` gruen (58 Punkte, 0 Fehler), Output: docs/artifacts/adr-3314-auto-freigabe/adversary-pytest-r3.txt.

Mutations-Gegenprobe (String-Ersetzung, Sicherung im Scratchpad, danach zurueckkopiert, `git diff` vor/nach byte-identisch):
- M03 ROT, M07 ROT, M09 ROT, M16 ROT, M21 ROT, M22 ROT, M23 ROT, M24a (Index Issue-Nr.) ROT, M24b (ADR-0099 Datei Issue-Nr.) ROT.
- Stichproben: X1 ADR-0135 Punkt 1 gruen->rot ROT; X2 ADR-0099 Punkt 1 ohne Verweis ROT; X3 Cloud laeuft `auto` ROT; X5 workflow_und_agenten "rot -> auto-approve gibt frei" ROT; X7 ADR-0135 Status Akzeptiert->Vorgeschlagen ROT.
- UEBERLEBT: X4 (workflow_und_agenten.md: "bis #3761" entfernt) und X6 (CLAUDE.md: Klammer "(Staging BROKEN, Selftest-Exit != 0)" entfernt).

Findings (alle LOW, nicht blockierend):
- F006 (LOW, anti_pattern): Folge-Issue #3761 in workflow_und_agenten.md nicht bewacht (nur in ADR-0135). Code reference: docs/reference/workflow_und_agenten.md:21. AC-6 verlangt es in der "Doku"; ADR-0135 ist bewacht, die Referenzdatei nicht.
- F007 (LOW, anti_pattern): Hard-Gate-Klammer in CLAUDE.md ungeprueft. Code reference: CLAUDE.md:53.

F004/F005 geschlossen.

Code reference: CLAUDE.md:53
Code reference: docs/reference/workflow_und_agenten.md:21
Code reference: .claude/commands/README.md:24
Code reference: docs/adr/0099-autonomer-deploy-ohne-freigabe-halt.md:3
Code reference: docs/adr/0135-auto-modus-spec-freigabe-bei-gruener-ampel.md:3
Code reference: docs/adr/README.md:172
Code reference: docs/specs/modules/adr_3314_auto_freigabe.md:87
Code reference: docs/briefings/adr-3314-auto-freigabe.md:1
Code reference: tests/test_adr_3314_auto_freigabe.py:160

Checkliste: AC-1..AC-6 CONFIRMED (CLAUDE.md 12262 Bytes, 116 Zeilen, AC-5 gruen).

## Geprüfte Dateien

- sha256:3368e371863a19b0be6b2f3cd5f8da86564d4a16f5b792f7fc6946537fa51e3e  .claude/commands/README.md
- sha256:a93573e062f8e12ade72e8cb0c24dcdc4919509523e9bd04e5d5737ada7b9b56  CLAUDE.md
- sha256:7e8752cc0f579f5b6104c90d20566026267b654b3b09902c0b3b11d5b17bfd3c  docs/adr/0099-autonomer-deploy-ohne-freigabe-halt.md
- sha256:f73e91825d7019fd04c76c34c2d334e9409be103ba362f21ffd78f510f11cec8  docs/adr/0135-auto-modus-spec-freigabe-bei-gruener-ampel.md
- sha256:a4bee6efda703bc7af6251d7d1f42426575672a5ac5d0855ba17840caf45eed6  docs/adr/README.md
- sha256:5ef9db6d5a20a079189e0db8efdf14a72d8d0286f5b89064ee743c5825714e4e  docs/briefings/adr-3314-auto-freigabe.md
- sha256:cc724224223d117e9867884dbc6e4028c3db0d35b02fa23cc9cb980775ce9a69  docs/reference/workflow_und_agenten.md
- sha256:b0b06544b9ec783e8a15ec1701d84ca4298cd17ce69f9858132417cfd1979e8d  docs/specs/modules/adr_3314_auto_freigabe.md
- sha256:94ee6c4b736bdef879695fb96442881d499660870acdbecb9e04a83295887048  tests/test_adr_3314_auto_freigabe.py

## Prüfbasis

- base: 91e68b2129a766c13c8e4b1a23c811b1e474f6f3
- blob:9730bdc5d27fdea833559576082d7ba895de2fdb  .claude/commands/README.md
- blob:e27d7d979677109beac48863f61efea0448a5c13  CLAUDE.md
- blob:d64a7d303f64adcc4cd92250a030b8a16abe18a8  docs/adr/0099-autonomer-deploy-ohne-freigabe-halt.md
- blob:541686f683baa52989aa5dd07d7896744c3e153d  docs/adr/0135-auto-modus-spec-freigabe-bei-gruener-ampel.md
- blob:af39d1ce4ac8255b41ae43fee7ada358961c34fe  docs/adr/README.md
- blob:320b893d722d10e36cf7a3aef8f1d4b909f07e66  docs/briefings/adr-3314-auto-freigabe.md
- blob:503713f545f941ae8abe5caf465cb7cbb9ce8f24  docs/reference/workflow_und_agenten.md
- blob:916d038571813972cb21a5c0d84b61162825eb4c  docs/specs/modules/adr_3314_auto_freigabe.md
- blob:30ffb1d4f8f166008a0c970cee36cc339379477b  tests/test_adr_3314_auto_freigabe.py
- fp:7357661f3f3e8fa52726a0166199c768251dc13680ccbf24f68fa9e1662e45eb  .claude/commands/README.md
- fp:d9366ab1ce93016fd4e8600b58ae189bbaef06a20a0618f93ed50c93b8282902  CLAUDE.md
- fp:a60a9e277b8609444e36389bd1cfd35a7a2a4e632c8fbb19248e7ea422693e8d  docs/adr/0099-autonomer-deploy-ohne-freigabe-halt.md
- fp:60af3aca28269ff39b409543b7fdfb7634e170bd6c4f4aa6a337a0bbc633c33e  docs/adr/0135-auto-modus-spec-freigabe-bei-gruener-ampel.md
- fp:64fde1771a9bb62b780615ea67deb7ec57f3b7a809f40e94b87115ab57ec4186  docs/adr/README.md
- fp:b809697a1137ebb011a96c209ab2ec95aa76348ad85421a7e841f4e4dc718137  docs/briefings/adr-3314-auto-freigabe.md
- fp:9d9506b0cc61e736ecefe93f5a69b4506ea8ff2b0b9c63da5027bf19e5625662  docs/reference/workflow_und_agenten.md
- fp:11caa82703b00d1d9a9bb34f440f9cbd3ca1838f39011dcc1a8198972b72c56e  docs/specs/modules/adr_3314_auto_freigabe.md
- fp:a4a57eb8a9cede001f4f4317323d1d1714a32d87586685d8f16c4acacc3c15ff  tests/test_adr_3314_auto_freigabe.py
