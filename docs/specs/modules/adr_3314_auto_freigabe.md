---
entity_id: adr_3314_auto_freigabe
type: module
created: 2026-12-03
updated: 2026-12-03
status: draft
version: "1.0"
workflow: adr-3314-auto-freigabe
tags: [adr, doku, workflow, auto-modus]
---

# Auto-Modus ersetzt die Pflicht-Freigabe jeder Spec (Issue #3314)

## Approval

- [ ] Approved

## Purpose

Im Auto-Modus des Plugins agent-os-openspec gilt eine Spec bei grüner Ampel im unabhängigen PO-Briefing als freigegeben (PO-Entscheidung 2026-11-24). Die Projekt-Doku verlangt aber noch die PO-Freigabe jeder Spec; diese Spec löst den Widerspruch per neuem ADR-0135 und gleicht alle Stellen an. Reine Doku, kein Produktcode.

## Source

- **File:** `docs/adr/0135-auto-modus-spec-freigabe-bei-gruener-ampel.md` (neu)
- **Identifier:** ADR-0135 (teilweise ablösend: ADR-0099 Punkt 1)

> Schicht-Hinweis: keine Produktschicht betroffen (weder Frontend, Go-API noch Python-Core), nur Doku/ADR und ein Doku-Wächtertest. Kein Trip/Compare-Pendant, keine Nutzerdaten, keine Kanal-Inhalte.

## Estimated Scope

- **LoC:** ~60 (ohne Test ~45, Test ~40)
- **Files:** 7
- **Effort:** low

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `docs/adr/0135-auto-modus-spec-freigabe-bei-gruener-ampel.md` | CREATE | Neues ADR nach `docs/adr/_template.md` |
| `docs/adr/0099-autonomer-deploy-ohne-freigabe-halt.md` | MODIFY | Status-Kopf: Teilweise abgelöst durch ADR-0135 (Punkt 1) |
| `docs/adr/README.md` | MODIFY | Status 0099 identisch zur Datei, neue Zeile 0135 |
| `CLAUDE.md` | MODIFY | Z. 11 und Z. 53 angleichen, netto höchstens +3 Bytes (12285/12288) |
| `docs/reference/workflow_und_agenten.md` | MODIFY | Z. 4, 15, 21, 25 angleichen, Detailmechanik |
| `.claude/commands/README.md` | MODIFY | Z. 23–24 angleichen |
| `tests/test_adr_3314_auto_freigabe.py` | CREATE | Doku-Wächter (`# doc-compliance-test`) |

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| ADR-0099 | ADR | Punkt 1 (Freigabe jeder Spec) wird teilweise abgelöst, Punkte 2–4 (Deploy ohne Halt) bleiben |
| `workflow.py auto-approve` (Plugin, #470) | Plugin-Mechanik | Liefert `AUTO_APPROVE=done` bzw. `human` |
| `tests/test_claude_md_budget.py` | Test | Budget CLAUDE.md (12288 Bytes, 120 Zeilen) |
| `tests/test_adr_index_drift.py` | Test | Index-Status muss zur ADR-Datei passen, Folgepflichten mit Issue-Nr. |
| Issue #3761 | Issue | Folge: Cloud-Sitzungen laufen im Modus manual |

## Implementation Details

- ADR-0135: Entscheidung 2026-11-24. Im Auto-Modus ist die Spec freigegeben, wenn das unabhängige PO-Briefing (`po-briefer`, Abschnitt `## Ampel`) grün ist (`workflow.py auto-approve` → `done`). Bei roter oder fehlender Ampel (`human`) oder im Modus manual gibt der PO frei, als getippte Zeile `approved`/`freigabe` (das Plugin erkennt nur getippte Freigaben). Punkte 2–4 von ADR-0099 bleiben unverändert.
- Geltungsbereich: wirkt nur, wo das Plugin den Modus `auto` ermittelt (Mac-Benutzereinstellung `OPENSPEC_AUTONOMY` plus PyYAML; `autonomy_mode()` fällt ohne PyYAML fail-closed auf manual). Cloud-Sitzungen laufen daher im Modus manual; projektweites Einschalten braucht eine Override-Sperre und ist Folge-Issue #3761.
- Folgepflichten im ADR nur mit Issue-Nr. oder `*Stand: Dauerregel — …*` (siehe `docs/adr/README.md`).
- ADR-0099-Status: „Teilweise abgelöst durch [ADR-0135](…) (Punkt 1 …) — sonst Akzeptiert …“; Index-Zeile wortgleich.
- CLAUDE.md: Formulierungen kürzen, sodass netto höchstens +3 Bytes entstehen; Detailmechanik nur in `workflow_und_agenten.md`.
- Keine Änderung an `openspec.yaml` oder `.claude/settings.json`.

## Expected Behavior

- **Input:** Die vier Doku-Stellen (CLAUDE.md, workflow_und_agenten.md, commands/README.md, ADR-0099) verlangen heute die Freigabe jeder Spec.
- **Output:** Alle nennen die Auto-Modus-Ausnahme und verweisen auf ADR-0135; ADR-0135 existiert und steht im Index.
- **Side effects:** keine; keine neuen Permissions, AppStorage-Keys oder Dependencies.

## Test Plan

### Automated Tests (TDD RED)

- [ ] GIVEN die Doku-Stellen WHEN der Wächter sie liest THEN verlangt keine mehr die Freigabe jeder Spec ohne Auto-Modus-Ausnahme.
- [ ] GIVEN das Repo WHEN der Wächter läuft THEN existiert ADR-0135 und steht im Index `docs/adr/README.md`.
- [ ] Bestehend: `tests/test_claude_md_budget.py` und `tests/test_adr_index_drift.py` bleiben grün.

## Acceptance Criteria

- **AC-1:** Given ein Workflow im Auto-Modus mit grüner Ampel im PO-Briefing / When `workflow.py auto-approve` die Spec prüft / Then gilt sie laut Doku als freigegeben und der Workflow läuft ohne PO-Rückfrage weiter.
  - Test: Wächtertest liest ADR-0135 und die Regelstellen und prüft, dass die Auto-Modus-Ausnahme mit grüner Ampel dort verbindlich beschrieben ist.

- **AC-2:** Given der Modus manual oder eine rote bzw. fehlende Ampel / When eine Spec freizugeben ist / Then bleibt die Freigabe beim PO als getippte Zeile `approved`/`freigabe`.
  - Test: Wächtertest prüft, dass in allen vier Stellen die PO-Freigabe für manual und rote Ampel erhalten bleibt.

- **AC-3:** Given die Stellen CLAUDE.md, `workflow_und_agenten.md`, `.claude/commands/README.md` und ADR-0099 / When der Wächtertest sie prüft / Then verlangt keine mehr die Freigabe jeder Spec ohne Auto-Modus-Ausnahme.
  - Test: `tests/test_adr_3314_auto_freigabe.py` schlägt an, sobald eine Stelle die Pflicht-Freigabe ohne Ausnahme enthält.

- **AC-4:** Given das ADR-Verzeichnis / When der Index-Drift-Test läuft / Then existiert ADR-0135, steht im Index, und der Status von ADR-0099 („Teilweise abgelöst durch ADR-0135 (Punkt 1)“) ist in Datei und Index identisch.
  - Test: `tests/test_adr_index_drift.py` und der neue Wächtertest sind grün.

- **AC-5:** Given CLAUDE.md nach der Angleichung / When der Budget-Test läuft / Then bleibt sie höchstens bei 12288 Bytes und 120 Zeilen.
  - Test: `tests/test_claude_md_budget.py` ist grün.

- **AC-6:** Given eine Cloud-Sitzung ohne Benutzer-Settings oder PyYAML / When die Doku den Geltungsbereich beschreibt / Then steht dort, dass der Modus manual gilt und die Cloud-Angleichung als Folge-Issue #3761 geführt wird.
  - Test: Wächtertest prüft, dass ADR-0135 Geltungsbereich und Verweis auf #3761 enthält.

## Definition of Done

- [ ] Neuer Wächter-Test rot vor, grün nach der Änderung; `test_claude_md_budget.py` und `test_adr_index_drift.py` grün
- [ ] ADR-0135 angelegt, ADR-0099 und Index übereinstimmend nachgezogen, vier Regelstellen angeglichen
- [ ] PR mit allen 6 CI-Checks grün, gemergt; reine Doku-Änderung, kein Produktverhalten, Staging-Nachweis entfällt laut Doku-Ausnahme
- [ ] Issue #3314 geschlossen, Folge-Issue #3761 verlinkt

## Known Limitations

- Die Auto-Freigabe wirkt nur auf dem Mac mit gesetztem `OPENSPEC_AUTONOMY` und PyYAML; Cloud-Sitzungen bleiben bis #3761 bei manueller Freigabe.
- Der Wächtertest prüft Dokumenttext (`# doc-compliance-test`), keine Plugin-Laufzeit.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0135 (neu); löst ADR-0099 Punkt 1 teilweise ab
- **Rationale:** Die Entscheidung ändert eine bestehende Regel (Pflicht-Freigabe jeder Spec) und darf nach Projektregel nicht still erfolgen; daher neues ADR mit „Teilweise abgelöst“-Vermerk an ADR-0099 und Index.

## Changelog

- 2026-12-03: Initial spec created
