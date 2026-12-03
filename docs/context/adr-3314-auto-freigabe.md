# Context: adr-3314-auto-freigabe (Issue #3314)

## Request Summary

PO-Entscheidung 2026-11-24: Auto-Modus des Plugins agent-os-openspec aktiviert. Specs mit grüner
Ampel im unabhängigen PO-Briefing gelten ohne PO-Zutun als freigegeben (`workflow.py auto-approve`
→ `AUTO_APPROVE=done`); bei roter Ampel (`AUTO_APPROVE=human`) gibt weiterhin der PO frei.
Projekt-Doku verlangt noch die PO-Freigabe jeder Spec → Widerspruch auflösen per neuem ADR.

## Related Files

| Datei | Stelle | Änderung |
|---|---|---|
| `docs/adr/0099-autonomer-deploy-ohne-freigabe-halt.md` | Status-Kopf, Punkt 1 | „Teilweise abgelöst durch ADR-0135 (Punkt 1)“ |
| `docs/adr/0135-…md` (neu) | — | Auto-Freigabe bei grüner Ampel |
| `docs/adr/README.md` | Index-Zeile 0099 + neue Zeile 0135 | Status muss zur Datei passen (`tests/test_adr_index_drift.py`) |
| `CLAUDE.md` | Z. 11 („Spec-Freigabe“), Z. 53 („Freigabepflichtig ist allein die Spec“) | angleichen, **Budget: 12285 von 12288 Bytes, 116/120 Zeilen** (`tests/test_claude_md_budget.py`) → netto höchstens +3 Bytes |
| `docs/reference/workflow_und_agenten.md` | Z. 4, 15, 21, 25 | angleichen, Detailmechanik hier |
| `.claude/commands/README.md` | Z. 23–26 | angleichen |

## Existing Patterns

- Teilablösung: Status `Teilweise abgelöst durch ADR-XXXX (Teil)` (z. B. ADR-0006, ADR-0050); Index-Status identisch.
- Folgepflichten im ADR brauchen Issue-Nummer oder `*Stand: Dauerregel — …*` (Index-Drift-Test).

## Technischer Befund (offen zu prüfen aus dem Issue)

- `autonomy_mode()` (Plugin `workflow.py` ~Z. 2369): Projekt-`openspec.yaml` `autonomy.mode` hat Vorrang;
  fehlt der Eintrag, entscheidet Umgebungsvariable `OPENSPEC_AUTONOMY`. Projekt-`openspec.yaml` hat
  **keinen** `autonomy`-Abschnitt; der Schalter steht nur in `~/.claude/settings.json` des Mac-Benutzers.
- `trusted_config()` gibt ohne PyYAML `None` zurück → `autonomy_mode()` = manual, **auch wenn die
  Variable gesetzt ist**. Cloud-Sitzungen (ohne Benutzer-Settings, ggf. ohne PyYAML) laufen deshalb im
  Modus manual: dort gibt weiterhin der PO jede Spec frei. Fail-closed, kein Sicherheitsrisiko.
- Projektweites Einschalten (Eintrag in `openspec.yaml` = wirksame Gate-Config bzw. env in
  `.claude/settings.json` + PyYAML im Cloud-Bootstrap) braucht eine Sperre/Override und ist nicht
  Teil dieses Doku-Tickets → Folge-Issue.

## Risks

- CLAUDE.md-Budget extrem knapp: Umformulierung muss Bytes einsparen.
- Index-Drift-Test: Status-Zeile 0099 und Index müssen exakt übereinstimmen.

## Analysis

- **Type:** Rework (Doku/ADR), kein Code.
- **Affected Files:** CREATE `docs/adr/0135-auto-modus-spec-freigabe-bei-gruener-ampel.md`; MODIFY ADR-0099 (Status-Kopf), `docs/adr/README.md` (2 Zeilen), `CLAUDE.md` (Z. 11, 53, byte-neutral), `docs/reference/workflow_und_agenten.md` (Z. 4, 15, 21, 25), `.claude/commands/README.md` (Z. 23–24). 6 Dateien, ~60 LoC.
- **Scope/Risk:** niedrig, nur Regeltext; Wächter: `tests/test_claude_md_budget.py`, `tests/test_adr_index_drift.py`.
- **Technical Approach:** ADR-0135 löst ADR-0099 Punkt 1 teilweise ab: freigabepflichtig bleibt die Spec, im Auto-Modus gibt bei grüner Ampel des unabhängigen PO-Briefings (`po-briefer`, `## Ampel`) `workflow.py auto-approve` frei; rote/fehlende Ampel oder Modus manual → PO per `AskUserQuestion`. Punkte 2–4 (Deploy ohne Halt) bleiben. Geltungsbereich: wirkt nur, wo `autonomy_mode()` = auto (Mac); Cloud = manual → Folge-Issue #3761.
- **Dependencies:** keine Code-Abhängigkeit; Plugin-Mechanik `workflow.py auto-approve` (#470).
- **Open Questions:** keine (PO-Entscheidung liegt vor; Cloud-Angleichung als #3761 ausgelagert).
