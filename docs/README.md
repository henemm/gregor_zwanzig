# Dokumentation — Gregor Zwanzig: Wegweiser

> Stand: 2026-07-21 (Doku-Audit #1340/#1341), Ordner-Abgleich 2026-10-21. Regel: **lieber wenig Korrektes
> als viel Halbwahres** — was aus dem Code ablesbar ist (Inventare, Mappings,
> Exporte), wird nicht in Prosa gedoppelt. Offene Arbeit steht ausschließlich
> in GitHub Issues.

## Referenz (gepflegt — hier zuerst suchen)

| Ort | Inhalt |
|---|---|
| `CLAUDE.md` (Repo-Root) | Arbeitsregeln, Workflow, Deploy, Pflicht-Gates |
| `reference/` | Technische Referenz: `api_contract.md` (DTOs, SSOT — driftgesichert via `tests/test_api_contract_drift.py`), `decision_matrix.md` (Provider-Ist-Stand), `operations_playbook.md` (Deploy/E2E/Rollback), `mail_validators.md`, `metric_output_matrix.md` (Metrik×Kanal-Ausgabeorte-Matrix, #1514), `navigation.md` (URL-Modell), `frontend_components.md` (Konzepte, kein Inventar), `design_system.md` (+ `design_system_tokens.css`), `critical_lessons.md` (Regeln ohne anderen Wächter), **`gates_und_ratschen.md`** (Detailmechanik aller Gates/Hooks/Ratschen, Prüfdaten, Test-Politik „Zwei Schichten"), **`workflow_und_agenten.md`** (Workflow-Befehle, Agenten-Modelle, Workflow-State, Nebenbefund-Triage, Messaging — aus `CLAUDE.md` ausgelagert, #2640), `renderer_email_spec.md` (E-Mail-Renderer), `sms_format.md` (SMS-Wire-Vertrag, SSOT fürs Token-Format), `telegram_format.md` (Telegram-Format), `premium_sms_format.md` (Premium-SMS/inReach-Format), `sms_briefing_overview.md` (SMS-Leitlinie Soll/Ist), `sveltekit_best_practices.md`, `i18n_glossar.md` (bindende Wortliste DE→EN, ADR-0104), `i18n_konventionen.md` (Konventionen Sprache, Katalog und Ratschen, ADR-0104) |
| `adr/` | Architektur-Entscheidungen (nummeriert; Status beachten — einzelne sind superseded) |
| `design-system/` | CHARTER, COMPONENTS, TOKENS, SCREENS |
| `features/` | `architecture.md` (Systemarchitektur), `scope.md` (Vision), **`gewitter-gesamtkonzept.md`** (Gewitter Ende zu Ende: was der Nutzer sieht, wie die Stufe entsteht, Eichung, Fahrplan — führend gegenüber den Einzel-Specs), `openspec_workflow.md` (Workflow-Wegweiser) + aktive Epic-Dokumente |
| `project/` | `known_issues.md` (Root-Cause-Archiv), `strategic-directions.md` (PO-Richtungsentscheide über ein Ticket hinaus — 2026-08-05 aufgelöst, #1166, am 2026-08-17 neu angelegt, weil CLAUDE.md dorthin verweist; Grundsatzentscheidungen weiterhin als ADR), Architektur-Programm 2026-07 |
| `runbooks/` | Betriebsanleitungen (`telegram-webhook.md`, `inbound-webhooks.md`, `premium_sms_generalprobe.md`, `staging_pruefkonto_seed.md` — Seed des Staging-Prüfkontos mit Mockup-Daten für den Elementlisten-Abgleich, #2967, `funktionen_screenshots.md` — Neuerzeugung der Bilder für `/funktionen`, #3319) |

## Arbeits- und Wegwerf-Material

| Ort | Charakter |
|---|---|
| `specs/modules/`, `specs/fast/`, `specs/_archive/` | **Datierte Umsetzungs-Berichte: was wann gebaut wurde — kein Ist-Stand.** Verlässlich ist allein `created`/`updated` im Kopf. Weder der Ordner noch das `status:`-Feld sagen, ob eine Spec noch gilt: gemessen 2026-08-07 liegen 115 von 140 issue-benannten Specs zu **geschlossenen** Issues in `modules/`, und 297 von 367 Dateien stehen auf `status: draft`, obwohl längst live. Wer wissen will, wie das System **heute** arbeitet, liest `reference/` und `adr/` (oben) — nie eine Spec. Ob eine Spec (ganz oder teilweise) abgelöst ist, sagt verlässlich `superseded_by` im Spec-Kopf (Gegenseite `supersedes` in der neuen Spec; Wächter `tests/test_spec_supersedes_drift.py`, #3817). Template: `specs/_template.md` |
| `artifacts/` | Workflow-Artefakte laufender Vorgänge — Ordner abgeschlossener Workflows werden gelöscht (Git-Historie bewahrt sie) |
| `analysis/` | Punktuelle Analysen (datiert, nicht gepflegt) |
| `context/` | Kontext-/Analyse-Notizen je Workflow (von `/10-context`/`/20-analyse` erzeugt; nach der Löschung 2026-07-21 wieder angewachsen, Stand 2026-10-21: über 500 Dateien) — Momentaufnahmen, kein Ist-Stand |
| `briefings/` | Arbeits-Briefings an Agenten je Workflow (Kopf `spec_file`/`spec_sha256`) — Momentaufnahmen |
| `design-requests/`, `claude-design-queue/`, `design/` | Design-Austausch-Artefakte (Momentaufnahmen) |

## Gelöscht (2026-07-21, in Git-Historie abrufbar)

`context/` (Sitzungsnotizen pro Issue — Ordner seither neu befüllt, s. o.), `project/backlog/` (Alt-Planung —
Planung lebt in GitHub Issues), `bugs/`, alte `artifacts/`-Ordner,
`reference/provider_mapping.md` (MET/MOSMIX-Ära), `features/cli_spec.md`,
`features/epic-438-compare-wizard.md`, `features/epic-677-compare-editor.md`
(Wizard-Ära), `project/migration-plan-go-sveltekit.md` (Migration
abgeschlossen). Tote Links auf diese Pfade in alten Specs/Changelogs sind
Historie — im Zweifel `git log --all -- <pfad>`.
