# ADR-0135: Im Auto-Modus gibt die grüne Ampel des PO-Briefings die Spec frei

- **Status:** Akzeptiert
- **Datum:** 2026-12-03
- **Bezug:** Issue #3314 (PO-Entscheidung 2026-11-24), Folge-Issue #3761 (Cloud-Sitzungen), Spec `docs/specs/modules/adr_3314_auto_freigabe.md`; Plugin agent-os-openspec `workflow.py auto-approve` (#470)
- **Löst teilweise ab:** ADR-0099 (Punkt 1: Freigabe jeder Spec durch den PO)

## Kontext

ADR-0099 legt fest, dass allein die Spec freigabepflichtig ist und der PO jede Spec per
`approved`/`freigabe` freigibt; der Deploy läuft danach ohne Halt. Am 2026-11-24 hat der PO den
Auto-Modus des Plugins agent-os-openspec eingeschaltet: ein unabhängiger `po-briefer` schreibt zu
jeder Spec ein PO-Briefing mit dem Abschnitt `## Ampel`. Ist die Ampel grün, meldet
`workflow.py auto-approve` `AUTO_APPROVE=done` und die Spec gilt ohne PO-Zutun als freigegeben;
sonst `AUTO_APPROVE=human`. Die Projekt-Doku verlangte weiter die PO-Freigabe jeder Spec — ein
Widerspruch, der nach Projektregel nicht still aufgelöst werden darf.

## Entscheidung

1. **Auto-Modus, grüne Ampel:** Ist das unabhängige PO-Briefing (`po-briefer`, Abschnitt `## Ampel`)
   grün, gibt `workflow.py auto-approve` die Spec frei (`AUTO_APPROVE=done`). Der Workflow läuft
   ohne PO-Rückfrage weiter.
2. **Rote oder fehlende Ampel, oder Modus manual:** Der PO gibt die Spec frei, als
   getippte Zeile `approved`/`freigabe` (`AUTO_APPROVE=human`; das Plugin erkennt nur getippte
   Freigaben).
3. **Punkte 2–4 von ADR-0099 bleiben unverändert:** Deploy ohne Freigabe-Halt, kein
   „Tech-Lead-Brief" mit Bitte um 'go', Unterbrechung nur bei Hard-Gate-Fehler.
4. **Geltungsbereich:** Die Regel wirkt nur, wo das Plugin über `autonomy_mode()` den Modus `auto`
   ermittelt. Heute ist das der Mac mit der Benutzereinstellung `OPENSPEC_AUTONOMY` plus PyYAML;
   ohne PyYAML fällt `autonomy_mode()` fail-closed auf manual. Cloud-Sitzungen laufen im Modus
   manual, weil dort `OPENSPEC_AUTONOMY` fehlt (Benutzereinstellung des Mac) und ohne PyYAML
   ohnehin fail-closed manual gilt: dort gibt weiterhin der PO jede Spec frei. Ein
   `autonomy.mode` in `openspec.yaml` hätte Vorrang; projektweites Einschalten braucht eine
   Override-Sperre und ist Folge-Issue #3761.

## Verworfene Alternativen

- **Doku unverändert lassen** — Regeltext und gelebte Praxis widersprächen sich; jede Sitzung
  müsste raten, welche Regel gilt.
- **Auto-Modus projektweit in `openspec.yaml` einschalten** — ohne Override-Sperre könnte eine
  Sitzung den Modus selbst umstellen; gehört in #3761, nicht in dieses Doku-Ticket.

## Konsequenzen

- **Positiv:** Specs mit unstrittigem Inhalt laufen ohne Warten auf den PO durch; der PO entscheidet
  nur noch dort, wo das unabhängige Briefing Bedenken (rote Ampel) meldet.
- **Negativ / Preis:** Die Qualität der Freigabe hängt am unabhängigen Briefing; eine fälschlich
  grüne Ampel lässt eine Spec ohne PO-Blick durch. Auf Mac und Cloud gilt vorerst
  unterschiedliches Verhalten.
- **Folgepflichten:**
  - Cloud-Sitzungen an den Auto-Modus angleichen (Override-Sperre, PyYAML im Cloud-Bootstrap).
    *Stand: offen — #3761*
  - Regelstellen (CLAUDE.md, `docs/reference/workflow_und_agenten.md`,
    `.claude/commands/README.md`) nennen die Auto-Modus-Ausnahme mit Verweis auf ADR-0135
    (`tests/test_adr_3314_auto_freigabe.py`). *Stand: Dauerregel — Doku-Wächter hält die Stellen
    übereinstimmend.*
