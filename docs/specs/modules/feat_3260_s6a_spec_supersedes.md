---
entity_id: feat_3260_s6a_spec_supersedes
type: feature
created: 2026-12-05
updated: 2026-12-05
status: implemented
version: "1.0"
workflow: docs-3817-spec-supersedes
tags: [issue-3817, issue-3260, issue-3256, schritt-6, specs, supersedes, superseded_by, waechter, doc-compliance-test]
supersedes: []
---

# Schritt 6a: Wächter für `supersedes` / `superseded_by` in Spec-Köpfen

## Approval

- [x] Approved
- PO-Freigabe 2026-11-21, Issue #3260 (pauschale Freigabe „Alles, ohne Rückfrage“). AC-1 und AC-2 sind AC-6.1 und AC-6.2 aus #3260 Schritt 6 wörtlich; AC-3 ff. verfeinern sie.

## Purpose

Wird eine Vorgabe durch eine neuere ersetzt, steht das heute nur im Fließtext der neuen Spec, und die alte Spec wirkt weiter gültig. Diese Scheibe führt in jedem Spec-Kopf die Felder `supersedes` (neu) und `superseded_by` (alt) verbindlich ein und prüft sie mit einem Kern-Test, damit niemand mehr eine abgelöste Vorgabe für gültig hält.

## Source

- **Neu:** `tests/test_spec_supersedes_drift.py` (Wächter, `# doc-compliance-test`, Vorbild `tests/test_adr_index_drift.py`).
- **Doku/Specs (kein Produktcode):** `docs/specs/_template.md`, ca. 25 Spec-Köpfe unter `docs/specs/modules/` und `docs/specs/_archive/modules/`, `docs/README.md`, `docs/reference/gates_und_ratschen.md`, `.claude/commands/70-deploy.md`.
- **Kontext:** `docs/context/docs-3817-spec-supersedes.md` (Abschnitt „Analysis“, Variante B).

## Estimated Scope

- **LoC:** Test ca. 150, Specs/Docs ca. 70 Zeilen.
- **Files:** neuer Test, Vorlage, ca. 25 Spec-Köpfe, 3 Doku-Dateien.
- **Effort:** medium (viel Kleinarbeit, kein Produktcode).

## Scope

- **In Scope:** Wächter-Test über alle Spec-Köpfe unter `docs/specs/**`, rückwirkende Paare aus #3260 Schritt 1 bis 4 und #3256, Statusnachzug der fünf Live-Specs, Verweis `feat_3122` → ADR-0125, Vorlage, 70-deploy-Schritt, Doku (README, Prüfdaten-Tabelle).
- **Out of Scope:** Produktcode; Normalisierung von Altformen (Freitext, `#N`); Klassifizierung der übrigen rund 436 Drafts; `feat_3172` AC-8 (#3816); ADR-Status und Nachschlage-Dokus (#3818); tote Reste (#3819).

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `tests/test_adr_index_drift.py` | Test | Vorbild für Ratschen-Stil und Prüfdatum im Docstring |
| `docs/specs/_template.md` | Vorlage | trägt künftig `supersedes: []` |
| `workflow_gate` (Plugin) | Hook | liest `status` und `created`; zusätzliche Keys stören nicht |
| `docs/adr/0125-orte-sms-token-zeile-der-trip-sms.md` | ADR | Ziel für `feat_3122` (Nr. 16, AC-35 bis AC-37) |

## Implementation Details

**Format je Eintrag:** `<ziel> (<Teil, optional>)`. Ziel ist ein Spec-Stem (exakt, ohne `.md`), ein Pfad `docs/...`, ein `ADR-NNNN` oder `#N`. Erlaubt sind Flow-Liste, Block-Liste und Skalar. Der Wächter nutzt einen eigenen Regex-Parser statt yaml (Kommas in Klammern, Freitext): Klammertext und `.md` werden abgeschnitten, Anführungszeichen entfernt.

**Prüflogik als Funktion über ein Wurzelverzeichnis** (damit der Selbsttest sie mit synthetischen Specs in `tmp_path` aufrufen kann). Geprüft wird:

1. Spec-, Pfad- und ADR-Ziele existieren; ein Stem muss im Bestand eindeutig sein, sonst ist der Pfad verlangt (6 doppelte Dateinamen im Bestand).
2. Gegenseitigkeit nur für Spec zu Spec: `A.supersedes` enthält B genau dann, wenn `B.superseded_by` A enthält, über den gesamten Bestand `docs/specs/**`; Altlücken werden nachgezogen, nicht ausgenommen.
3. Specs mit `created >= 2026-12-05` tragen den Key `supersedes:` (leere Liste erlaubt).
4. Die fünf Live-Specs `feat_3097_orte_stundenverlauf_darstellung` (#3097), `feat_3156_renderer_nachzug_roh_einfach` (#3156), `feat_2795_s3b_teil1_zustellung` (#2795), `feat_2587_compare_briefing_nachholen` (#2587), `feat_1737_alarm_stundenzeilen` (#1737) stehen nicht auf `draft`.
5. Dateien ohne Frontmatter (ca. 105) werden toleriert; Freitext-Ziele und `#N` werden nur syntaktisch gelesen, ohne Gegenrichtung.

**Rückwirkend gesetzte Paare** (je mit Beleg im Text der neuen Spec; neue Seite `supersedes`, alte Seite `superseded_by`, bei Teilablösung Klammerzusatz und Status der alten Spec bleibt):

| Neue Spec | überholt | Beleg |
|---|---|---|
| `feat_3260_s1b_form_je_stelle` | `feat_3097_orte_stundenverlauf_darstellung` (Einfachformen Regen), `fix_2049_ausblick_darstellungsform` (AC-6) | s1b Kopf und Punkt 7 (beide Seiten teils schon gepflegt) |
| `feat_3260_s1c_zusammenfassung_telegram` | `feat_3260_s1b_form_je_stelle` (Known Limitation STUNDEN_MARKE) | s1c Kopf |
| `feat_3260_s2b1_trip_mail_nachholen` | `fix_1662_versandfehler_nachliefern` (AC-8) | s2b1 Purpose und Doku-Nachzug |
| `feat_3260_s2b2_orte_mail_nachholen` | `feat_3260_s2a_orte_zustellbilanz` (AC-8), `feat_2587_compare_briefing_nachholen` (Known Limitation Teilerfolg) | s2b2 Kopf und Dateitabelle |
| `feat_3260_s2c_uv_alarm_orte` | `issue_1191_compare_alert_deactivated_metric` (UV-Ausschluss, liegt unter `_archive`) | s2c Kopf und Abschnitt „Überholt“ |
| `feat_3260_s2d_orte_alarm_roh_einfach` | `feat_1737_alarm_stundenzeilen` (AC-5) | s2d Kopf und Abschnitt „Überholt“ |
| `feat_3260_s3b1_etappen_pille_vier_stufen` | `fix_1223_cockpit_stage_risk_colors` (PO-Mapping drei Wörter, `_archive`) | s3b1 Abschnitt „Überholt“ |
| `feat_3260_s3b2_pille_abo_ampel` | `stage_weather_python_endpoint` (Schritte 6 und 9, Vertrag g/y/r, AC-2 bis AC-4), `fix_1474b_gewitterschwelle_cockpit` (`has_any_risk`), `configurable_thresholds` (`risk_thresholds` als Bewertungsquelle der Pille), `wind_exposition` (`exposition_risk_thresholds` als Bewertungsquelle der Pille) | s3b2 Abschnitt „Überholt“ |
| `feat_3260_s3c_faerbung_eine_quelle` | `feat_2799_s7_ampel_weitere`, `feat_2799_s7a1_ampel_ableitung`, `feat_2799_s7a2_ampel_aktivierung` | s3c Abschnitt „Überholte Specs/ADR“ |
| `feat_3122_was_steht_wo` | `feat_3097_orte_stundenverlauf_darstellung` (Form je Stelle, Teil A Nr. 4), `fix_2049_ausblick_darstellungsform` (Form je Stelle, Teil A Nr. 4), `feat_3039_vergleich_kanal_layouts` (`channel_layouts` → `placements`) | #3256 Abschnitt 5 („feat_3122 nennt keine der überholten Specs (#3097, #2049, #3039)“) und feat_3122 Nr. B6/Altfelder |
| `feat_3260_s4a_oberflaeche_checkliste_kuerzel` | `feat_2417_kurzform_englisch` (AC-9, AC-10), `feat_3297_trip_pfad_ohne_altfelder` (AC-5), `issue_568_home_redesign` (5 Schritte, `_archive`) | s4a Abschnitt „Überholte Specs/ADR“ |

Dazu `feat_3122_was_steht_wo`: `superseded_by: ADR-0125 (Nr. 16, AC-35 bis AC-37)`, belegt durch ADR-0125 Kopf „Löst teilweise ab: ADR-0124 Nachtrag 1 (SMS-Kopf `Orte TT.MM.:`)“ und #3256; ADR-Ziele haben keine Gegenrichtung. Die Scheiben s1a, s1d, s1d2, s1e, s1e2, s2a, s3a überholen nur Code und Tests, nicht Specs (`supersedes: []`). Im Bestand vorhandene Nicht-Spec-Ziele (`"#1719 S3"`, Epic-Freitext, Pfade auf `docs/reference/...`) bleiben unverändert (siehe Known Limitations); Spec-Ziele im Bestand ohne Gegenseite (z. B. `issue_1110_compare_mail_v2`) werden nachgezogen.

**Prozess:** `.claude/commands/70-deploy.md` Schritt 1 verlangt vor dem Push den Spec-Kopf `status: implemented`. `docs/README.md` sagt, dass `superseded_by` der verlässliche Ablöse-Hinweis ist. Regel-Budget: die neue Pflicht trägt das Prüfdatum 2027-03-05 (+90 T.) im Docstring des Tests und in der Prüfdaten-Tabelle von `docs/reference/gates_und_ratschen.md`.

## Expected Behavior

- **Input:** alle Spec-Köpfe unter `docs/specs/**`.
- **Output:** Test grün, wenn alle Verweise stimmen und beidseitig gepflegt sind; rot mit Dateiname und fehlender Seite sonst.
- **Side effects:** keine Produktänderung; nur Spec-Köpfe, Vorlage, Doku und ein Test.

## Definition of Done

Alle ACs durch den Wächter-Test belegt und grün über den echten Bestand, Selbsttest rot/grün nachgewiesen, Adversary mit Mutations-Gegenprobe (Rückverweis entfernen, Ziel umbenennen, Status auf draft setzen muss rot werden), CI grün, ausgeliefert; Kästchen in #3256 abgehakt und Kommentar in #3260.

## Test Plan

### Automated Tests (TDD RED)

Datei `tests/test_spec_supersedes_drift.py`, `# doc-compliance-test`, kein Mock; wird in Phase 4 rot geschrieben (heute fehlen Rückverweise, die fünf Specs stehen auf `draft`, die Vorlage hat keinen Key).

- [ ] Test 1: GIVEN synthetische Specs in `tmp_path`, A nennt B in `supersedes`, B ohne Rückverweis / WHEN die Prüffunktion läuft / THEN rot; mit Rückverweis grün.
- [ ] Test 2: GIVEN ein Ziel, das nicht existiert, oder ein mehrdeutiger Stem / WHEN geprüft wird / THEN rot.
- [ ] Test 3: GIVEN eine synthetische Spec mit `created: 2026-12-05` ohne `supersedes:` / WHEN geprüft wird / THEN rot, mit `supersedes: []` grün.
- [ ] Test 4: GIVEN der echte Bestand / WHEN geprüft wird / THEN grün (Gegenseitigkeit, Existenz, Status der fünf Live-Specs).
- [ ] Test 5: GIVEN `docs/specs/_template.md` / WHEN gelesen / THEN trägt es `supersedes: []`.
- [ ] Test 6 (AC-8, `# doc-compliance-test`): GIVEN `.claude/commands/70-deploy.md` / WHEN Abschnitt „Schritt 1“ gelesen / THEN verlangt er vor dem Push `status: implemented` im Spec-Kopf.
- [ ] Test 7 (AC-9, `# doc-compliance-test`): GIVEN der Wächter-Docstring und `docs/reference/gates_und_ratschen.md` / WHEN gelesen / THEN nennen beide das Prüfdatum 2027-03-05 für diesen Wächter.
- [ ] Test 8 (AC-2, AC-7): GIVEN die Paar-Tabelle oben als von Hand abgeschriebene Erwartung im Test / WHEN der echte Bestand gelesen wird / THEN trägt jede alte Spec `superseded_by` mit der neuen Vorgabe und jede neue `supersedes` mit der alten.

## Acceptance Criteria

- **AC-1:** (aus #3260 AC-6.1, wörtlich) Given eine Spec, die eine andere als überholt benennt / When der Wächter-Test läuft / Then ist er nur grün, wenn die überholte Spec den Rückverweis trägt, und rot, wenn eine der beiden Seiten fehlt.
  - Test: synthetische Spec-Paare in `tmp_path`: nur eine Seite gesetzt ergibt rot, beide Seiten ergibt grün.
- **AC-2:** (aus #3260 AC-6.2, wörtlich) Given die in diesem Auftrag überholten Vorgaben / When jemand die alte Spec öffnet / Then steht im Kopf, durch welche Vorgabe sie abgelöst ist.
  - Test: für jedes rückwirkende Paar trägt der Kopf der alten Spec `superseded_by` mit dem Namen der neuen Vorgabe.
- **AC-3:** Given eine Spec nennt ein Ziel in `supersedes` oder `superseded_by` / When der Wächter läuft / Then existiert das Ziel (Datei, Pfad oder ADR), und ein Spec-Stem trifft genau eine Datei, sonst schlägt der Wächter mit Datei und Ziel an.
  - Test: synthetisch ein fehlendes Ziel und ein doppelter Stem, beide ergeben rot.
- **AC-4:** Given eine Spec mit `created` ab 2026-12-05 / When der Wächter läuft / Then trägt sie den Key `supersedes:` (leere Liste erlaubt), sonst rot.
  - Test: synthetische Spec ohne und mit Key; zusätzlich trägt die Vorlage `supersedes: []`.
- **AC-5:** Given die fünf live gegangenen Specs feat_3097, feat_3156, feat_2795_s3b_teil1, feat_2587 und feat_1737 / When der Wächter läuft / Then steht keine davon auf `draft`.
  - Test: Kern-Test über den echten Bestand; ein Status `draft` bei einer der fünf macht ihn rot.
- **AC-6:** Given die Prüflogik / When sie mit einem Wurzelverzeichnis aufgerufen wird / Then arbeitet sie unabhängig vom echten Bestand, sodass der Selbsttest sie mit synthetischen Paaren in `tmp_path` prüfen kann.
  - Test: Selbsttest ruft dieselbe Funktion für `tmp_path` und für den echten Bestand auf.
- **AC-7:** Given die rückwirkenden Paare der Tabelle oben (Schritt 1 bis 4 aus #3260) / When der Wächter über den echten Bestand läuft / Then tragen beide Seiten jedes Paares die Verweise, und `feat_3122_was_steht_wo` trägt `superseded_by` auf ADR-0125 (Nr. 16, AC-35 bis AC-37).
  - Test: Kern-Test über den echten Bestand, grün erst nach dem Nachziehen.
- **AC-8:** Given ein Entwickler schließt ein Issue über `/70-deploy` ab / When er Schritt 1 ausführt / Then verlangt die Anleitung vor dem Push den Spec-Kopf `status: implemented`.
  - Test: Test 6.
- **AC-9:** Given das Regel-Budget aus CLAUDE.md / When die neue Pflicht eingeführt wird / Then trägt der Wächter das Prüfdatum 2027-03-05 im Docstring und in `docs/reference/gates_und_ratschen.md`.
  - Test: Test 7.

## Known Limitations

- Altformen (Freitext-Ziele, `#N`) werden nicht normalisiert und nur syntaktisch gelesen, ohne Gegenrichtung.
- „Ausgeliefertes Issue ergibt nicht `draft`“ ist im Kern-Test (ohne Netz) nur für die fünf benannten Specs prüfbar; dauerhaft sichert es der 70-deploy-Schritt aus AC-8. Die Gesamtbestandsliste der 436 Drafts wird nicht rückwirkend klassifiziert.
- `feat_3172_orte_sms_token_zeile` AC-8 (ADR-0124 Nr. 5 und ADR-0125) kommt mit #3816 (Schritt 5), nicht hier.
- `feat_1406b_stundenverlauf_katalog` AC-4 (in #3260 Schritt 3 als „gefühlte Temperatur ungetönt“ genannt) ist dort ein Bestandsschutz-AC zu alten Kurzschlüsseln und berührt die Färbung nicht; die Aussage „gefühlte Temperatur ungefärbt“ steht tatsächlich in `feat_2799_s7a1_ampel_ableitung` AC-5 bzw. `feat_2799_s7a2`, die über das Paar s3c abgedeckt sind. feat_1406b erhält deshalb keinen Verweis (Nummernfehler im Epic, Vermerk im Issue). Das PO-Mapping #1223 ist über `fix_1223_cockpit_stage_risk_colors` (s3b1) abgedeckt, `risk_thresholds` über `configurable_thresholds` und `wind_exposition` (s3b2).
- Bei Teilablösung bleibt der Status der alten Spec; `superseded_by` mit Klammerzusatz ist dann der Hinweis, welcher Teil nicht mehr gilt.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Reine Doku-Pflege plus ein Wächter im Stil der bestehenden Index-Wächter; ADR-0127 (eine Quelle) und das Regel-Budget aus CLAUDE.md genügen.

## Changelog

- 2026-12-05: Initial spec created (Issue #3817, Epic #3260 Schritt 6a).
