# Kontext: #3817 — Wächter supersedes/superseded_by für Specs (#3260 Schritt 6a)

## Request Summary

Teil von Epic #3260 (Schritt 6 – Aufräumen), Auftrag aus #3260 Abschnitt „Schritt 6“ und #3256 Abschnitt 5:

- Jede neue Spec benennt im Kopf die Specs, die sie ganz oder teilweise überholt (`supersedes`), die überholten tragen `superseded_by`.
- Wächter-Test analog `tests/test_adr_index_drift.py`: jede `superseded_by`-Angabe zeigt auf eine vorhandene Datei, beide Seiten stimmen überein, eine Spec mit `status: implemented` oder ausgeliefertem Issue steht nicht auf `draft`.
- Rückwirkend markieren: alle in #3260 Schritt 1–5 und #3256 genannten überholten Specs; Status live gegangener Specs nachziehen (`feat_3097`, `feat_3156`, `feat_2795_s3b_teil1`, `feat_2587`, `feat_1737`); `feat_3122` Nr. 16 / AC-35–37 mit Verweis auf ADR-0125.
- Regel-Budget: neue Pflicht ersetzt eine alte oder trägt Prüfdatum (+90 T. → 2027-03-05).
- ACs (wörtlich #3260): **AC-6.1** Wächter nur grün, wenn die überholte Spec den Rückverweis trägt, rot wenn eine Seite fehlt. **AC-6.2** Wer die alte Spec öffnet, sieht im Kopf, durch welche Vorgabe sie abgelöst ist.
- PO-Freigabe liegt pauschal vor (#3260: „Alles, ohne Rückfrage“, 2026-11-21).

## Related Files

- `tests/test_adr_index_drift.py` — Vorbild (doc-compliance-test, Prüfdatum im Docstring, Ratschen-Stil).
- `docs/specs/_template.md` — Frontmatter-Vorlage (heute ohne `supersedes`/`superseded_by`).
- `docs/specs/modules/*.md` (1235 Dateien). Status-Verteilung: 665 implemented, 436 draft, 106 approved, 10 superseded, 7 deprecated, 1 active.
- `docs/README.md` Abschnitt „Arbeits- und Wegwerf-Material“: sagt heute, `status:` verrät nicht, ob eine Spec gilt.
- `docs/reference/gates_und_ratschen.md` — Prüfdaten-Tabelle (Regel-Budget), dort neuen Wächter eintragen.
- `docs/reference/workflow_und_agenten.md:97` — Regel-Budget.

## Existing Patterns (Ist-Stand der Kopf-Felder, 20 Dateien)

Uneinheitlich:
- `supersedes: [stem (Teilangabe), stem (AC-6)]` — Liste mit Klammer-Zusatz (feat_3260_s1b, s1c, s2b2, s2c, s2d; s1a `[]`).
- `superseded_by: feat_3260_s1b_form_je_stelle` (Stem) bei feat_3097, fix_2049 — beide Seiten bereits gepflegt.
- `superseded_by: "docs/specs/modules/x.md"` (Pfad) bei favicon-einrichten, fix_2020_alarm_zeitangaben, logout_session_blacklist, layout_tab_vergleich, issue_1395_s3 (→ docs/specs/bugfix/…).
- `superseded_by: "#1719 S3"`, `"#1648"`, Epic-Freitext, `docs/reference/sms_format.md`, ADR-Pfad mit Anker — Nicht-Spec-Ziele.
- `trip_report_formatter_v2.md: supersedes: trip_report_formatter` (Skalar).
- Lücken heute schon: feat_3260_s2b2 → feat_3260_s2a / feat_2587 ohne Rückverweis; s1c → s1b; s2c → issue_1191; s2d → feat_1737 — jeweils `superseded_by` fehlt vermutlich.

## Zu markierende Vorgaben laut #3260 / #3256

- S1: feat_3097 (Einfachformen Regen), fix_2049 (AC-6) — erledigt.
- S2: feat_1737 AC-5, feat_2587 (Known Limitation Teilerfolg), feat_3260_s2a AC-8, issue_1191.
- S3: feat_1406b AC-4 (gefühlte Temperatur ungetönt); PO-Mapping #1223 (Spec suchen); `risk_thresholds` als Bewertungsquelle (Spec suchen).
- S5: feat_3172 AC-8 (ADR-0124 Nr. 5 / ADR-0125).
- #3256: feat_3122 Nr. 16 / AC-35–37 → ADR-0125; feat_3122 nennt überholte Specs #3097, #2049, #3039 nicht.
- Status nachziehen: feat_3097, feat_3156, feat_2795_s3b_teil1, feat_2587, feat_1737 (draft → implemented).

## Dependencies / Dependents

- Keine Produktcode-Berührung: nur `docs/specs/**`, `docs/README.md`, `docs/reference/gates_und_ratschen.md`, neuer Test unter `tests/`.
- `workflow_gate` (Plugin) liest Spec-Frontmatter (`status`, `created`) — neue Felder dürfen es nicht stören (zusätzliche YAML-Keys).
- Hook `data_schema_backup.py` nicht betroffen.

## Risks / offene Designfragen für /20-analyse

1. **Format:** ein maschinenlesbares Format festlegen (Liste von Stems, optional Klammer-Teilangabe) und Bestand vereinheitlichen, ohne Inhalte zu verlieren.
2. **Nicht-Spec-Ziele** (`#1719 S3`, Epic-Freitext, ADR-Anker): erlauben (Issue-/ADR-Verweis) oder auf Dateien umstellen? „zeigt auf vorhandene Datei“ verlangt Dateiziel → Issue-Verweise als Ausnahme definieren oder umschreiben.
3. **„ausgeliefertes Issue ⇒ nicht draft“**: ohne Netz im Kern-Test nicht über GitHub prüfbar. Deterministische Quelle nötig (z. B. Ratsche: kein `draft` in den ausdrücklich als live bekannten Specs + Bestandsliste schrumpft nur) — 436 drafts rückwirkend zu klassifizieren ist nicht Auftrag.
4. **Teilweise Ablösung** (nur ein AC): `superseded_by` bedeutet dann nicht „ganze Spec ungültig“ → Status bleibt `implemented`, Kopf trägt Teilangabe; AC-6.2 verlangt sichtbaren Hinweis im Kopf.
5. Regel-Budget: Prüfdatum 2027-03-05 in Docstring + Tabelle.

## Analysis

**Type:** Feature (Doku-Pflege + Wächter-Test), kein Produktcode.

### Affected Files (Change Type)

| Datei | Typ | Zweck |
|---|---|---|
| `tests/test_spec_supersedes_drift.py` | CREATE | Wächter (doc-compliance-test), Prüfdatum 2027-03-05 |
| `docs/specs/_template.md` | MODIFY | Key `supersedes: []` |
| ca. 25 Specs unter `docs/specs/modules/` und `docs/specs/_archive/modules/` | MODIFY | Kopf-Felder `supersedes`/`superseded_by`, Status draft→implemented für die fünf Live-Specs |
| `docs/README.md` | MODIFY | Satz zu `superseded_by` als verlässlicher Ablöse-Hinweis |
| `docs/reference/gates_und_ratschen.md` | MODIFY | Prüfdaten-Tabelle: neuer Wächter |
| `.claude/commands/70-deploy.md` | MODIFY | Schritt 1: vor dem Push Spec-Kopf `status: implemented` (dauerhafte Antwort auf „ausgeliefert ⇒ nicht draft“, da Kern-Test ohne Netz) |

### Technical Approach (Variante B aus Plan-Bewertung)

- **Format je Eintrag:** `<ziel> (<Teil, optional>)`; ziel ∈ Spec-Stem (exakt, ohne `.md`), Pfad `docs/...`, `ADR-NNNN`, `#N`. Flow-Liste, Block-Liste oder Skalar. Eigener Regex-Parser (kein yaml: Kommas in Klammern, Freitext). Klammertext und `.md` abschneiden, Anführungszeichen entfernen.
- **Wächter-Prüfungen:**
  (a) Spec-/Pfad-/ADR-Ziele existieren; Stem eindeutig, sonst Pfad verlangt (6 doppelte Dateinamen im Bestand).
  (b) Gegenseitigkeit für Spec↔Spec: A.supersedes ∋ B ⇔ B.superseded_by ∋ A — über den gesamten Bestand (Altlücken wie `issue_1110…` werden nachgezogen, nicht ausgenommen).
  (c) Specs mit `created >= 2026-12-05` tragen den Key `supersedes:` (leere Liste erlaubt).
  (d) Liste live gegangener Specs mit Beleg-Issue (feat_3097 #3097, feat_3156 #3156, feat_2795_s3b_teil1 #2795, feat_2587 #2587, feat_1737 #1737) steht nicht auf `draft`.
  (e) Selbsttest mit synthetischen Spec-Paaren in `tmp_path` (AC-6.1: fehlt eine Seite → rot, beide → grün), d. h. die Prüflogik ist als Funktion über ein Wurzelverzeichnis geschrieben.
- Freitext-Ziele (`Epic #1319 …`) und `#N` nur syntaktisch, keine Gegenrichtung.
- 105 Dateien ohne Frontmatter tolerieren; Gesamtbestand `docs/specs/**` ≈ 2264 .md.
- **Rückwirkende Paare:** s1b→feat_3097, fix_2049 (vorhanden); s1c→s1b; s2b1→fix_1662_versandfehler_nachliefern; s2b2→s2a, feat_2587; s2c→_archive issue_1191; s2d→feat_1737; s3b1→_archive fix_1223_cockpit_stage_risk_colors; s3b2→stage_weather_python_endpoint, fix_1474b_gewitterschwelle_cockpit; s3c→feat_2799_s7_ampel_weitere, feat_2799_s7a1_ampel_ableitung, feat_2799_s7a2_ampel_aktivierung; s4a→feat_2417_kurzform_englisch, feat_3297_trip_pfad_ohne_altfelder, _archive issue_568_home_redesign; s3a/s1d/s1a/s1d2/s1e/s1e2/s2a/s3a: `supersedes: []` bzw. nur Code/Test-Überholungen; feat_3122 superseded_by ADR-0125 (Nr. 16, AC-35–37) und feat_3122 supersedes feat_3097, fix_2049, feat_3039 (teilweise, sofern im Text belegt). feat_3172 AC-8 wird mit #3816 (S5) markiert, nicht hier.
- feat_1406b AC-4 (gefühlte Temperatur ungetönt) → s3c, falls im Text belegt.

### Scope / Risk

- Test ~150 LoC, Specs/Docs ~70 Zeilen. Risiko niedrig: nur Doku und Test; Hooks parsen Frontmatter nicht streng (geprüft).

### Open Questions

- Keine Produktfrage. PO-Freigabe pauschal (#3260, 2026-11-21).

## Stand Übergabe (2026-12-05, Phase 3)

- Spec geschrieben und nachgebessert: `docs/specs/modules/feat_3260_s6a_spec_supersedes.md` (AC-1/AC-2 wörtlich aus #3260 im Given/When/Then-Format; s3b2 überholt auch fix_1474b; ADR-0125 Kopf belegt feat_3122 Nr. 16).
- Offen in Phase 3: spec-validator (Vordergrund), po-briefer → `docs/briefings/docs-3817-spec-supersedes.md`, `set-briefing`, `auto-approve`, dann `/40-tdd-red`.
- Arbeitsordner: Worktree `fix-3815-orte-wetterdialog` steht auf origin/main (65d7f26d3); für die Auslieferung neuen Themen-Branch `docs-3817-spec-supersedes` anlegen.

## TDD RED (Phase 5) — Hinweise für /50-implement

- Wächter `tests/test_spec_supersedes_drift.py`: 9 Selbsttests grün (Prüflogik liegt im Test), 7 Bestands-Tests rot.
- Rot über den echten Bestand: 28 Befunde, davon 14 Altlücken mit Pfad-Zielen auf Specs (z. B. `telegram_webhook_inbound` muss `supersedes: [inbound_telegram_reader]` bekommen), 4 neue Specs vom 2026-12-05 ohne `supersedes:` (s4a, feat_3759, feat_3760, fix_3774), 5 Live-Specs auf `draft`.
- `issue_568_home_redesign` (Paar s4a) hat **keinen Frontmatter-Kopf**: minimalen Kopf (`status`, `superseded_by`) ergänzen, Rest unverändert.
- Dazu: Vorlage `supersedes: []`, 70-deploy Schritt 1 `status: implemented`, Zeile in `docs/reference/gates_und_ratschen.md` mit `test_spec_supersedes_drift` und `2027-03-05`, Satz in `docs/README.md`.

## Phase 6 Stand (Übergabe 2026-12-05)

- Developer-Agent fertig: 46 Spec-Köpfe + `_template.md`, `.claude/commands/70-deploy.md`, `docs/reference/gates_und_ratschen.md`, `docs/README.md` geändert (noch **nicht committed**, liegen im Worktree). Wächter 16/16 grün, Begleitlauf 31 Testdateien grün (2887 passed). Beleg: `docs/artifacts/docs-3817-spec-supersedes/test-green-output.txt` (git-ignoriert, lokal).
- Offen: `qa_gate.py --run` bricht ab „Kein Testbefehl konfiguriert“ (openspec.yaml ohne `qa_gate.test_command`). Klären, wie frühere Workflows `test-run-output.txt` erzeugt haben (z. B. fix-3691), dann GREEN-Artefakt registrieren, `auto-green`, Phase `phase6b_adversary`, Adversary mit Mutations-Gegenprobe (Rückverweis entfernen, Ziel umbenennen, Live-Spec auf draft).
- s4a steht weiter auf `status: draft` (nicht Auftrag).
