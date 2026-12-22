# Adversary Dialog — docs-3817-spec-supersedes
Spec: docs/specs/modules/feat_3260_s6a_spec_supersedes.md
Datum: 2026-12-05 16:25

## Checkliste
- [x] **Input:** alle Spec-Köpfe unter `docs/specs/**`.
- [x] **Output:** Test grün, wenn alle Verweise stimmen und beidseitig gepflegt sind; rot mit Dateiname und fehlender Seite sonst.
- [x] **Side effects:** keine Produktänderung; nur Spec-Köpfe, Vorlage, Doku und ein Test.
- [x] **AC-1:** (aus #3260 AC-6.1, wörtlich) Given eine Spec, die eine andere als überholt benennt / When der Wächter-Test läuft / Then ist er nur grün, wenn die überholte Spec den Rückverweis trägt, und rot, wenn eine der beiden Seiten fehlt.
- [x] **AC-2:** (aus #3260 AC-6.2, wörtlich) Given die in diesem Auftrag überholten Vorgaben / When jemand die alte Spec öffnet / Then steht im Kopf, durch welche Vorgabe sie abgelöst ist.
- [x] **AC-3:** Given eine Spec nennt ein Ziel in `supersedes` oder `superseded_by` / When der Wächter läuft / Then existiert das Ziel (Datei, Pfad oder ADR), und ein Spec-Stem trifft genau eine Datei, sonst schlägt der Wächter mit Datei und Ziel an.
- [x] **AC-4:** Given eine Spec mit `created` ab 2026-12-05 / When der Wächter läuft / Then trägt sie den Key `supersedes:` (leere Liste erlaubt), sonst rot.
- [x] **AC-5:** Given die fünf live gegangenen Specs feat_3097, feat_3156, feat_2795_s3b_teil1, feat_2587 und feat_1737 / When der Wächter läuft / Then steht keine davon auf `draft`.
- [x] **AC-6:** Given die Prüflogik / When sie mit einem Wurzelverzeichnis aufgerufen wird / Then arbeitet sie unabhängig vom echten Bestand, sodass der Selbsttest sie mit synthetischen Paaren in `tmp_path` prüfen kann.
- [x] **AC-7:** Given die rückwirkenden Paare der Tabelle oben (Schritt 1 bis 4 aus #3260) / When der Wächter über den echten Bestand läuft / Then tragen beide Seiten jedes Paares die Verweise, und `feat_3122_was_steht_wo` trägt `superseded_by` auf ADR-0125 (Nr. 16, AC-35 bis AC-37).
- [x] **AC-8:** Given ein Entwickler schließt ein Issue über `/70-deploy` ab / When er Schritt 1 ausführt / Then verlangt die Anleitung vor dem Push den Spec-Kopf `status: implemented`.
- [x] **AC-9:** Given das Regel-Budget aus CLAUDE.md / When die neue Pflicht eingeführt wird / Then trägt der Wächter das Prüfdatum 2027-03-05 im Docstring und in `docs/reference/gates_und_ratschen.md`.

## Dialog

### Runde 1
**Adversary:** Beweis je Punkt gefordert (Input, Output, Side effects, AC-1 bis AC-9), dazu: Steht der 70-deploy-Satz wirklich in Schritt 1? Ändert der Diff Fließtext? Stört der neue Key andere Tests oder Hooks?
**Implementierer:** Belege:
- Input: `lies_bestand` liest rekursiv alle `*.md` unter `docs/specs`; Dateien ohne Frontmatter werden toleriert.
  Code reference: tests/test_spec_supersedes_drift.py:188
- Output: Befunde nennen Pfad, Feld und Ziel; Selbsttests prüfen den Wortlaut.
  Code reference: tests/test_spec_supersedes_drift.py:201
- Side effects: 50 Dateien, +72/-14; außer Frontmatter-Zeilen (`supersedes`, `superseded_by`, `status`, `updated`) kein Fließtext geändert; einzig `issue_568_home_redesign` erhielt einen neuen Kopf. Kein Produktcode.
- AC-1: `test_ac1_nur_eine_seite_rot_beide_seiten_gruen`, `test_ac1_nur_rueckverweis_ohne_supersedes_ist_rot`, `test_ac1_pfadziel_auf_spec_zaehlt_als_spec_paar` grün.
  Code reference: tests/test_spec_supersedes_drift.py:289
- AC-2/AC-7: `RUECKWIRKENDE_PAARE` von Hand aus der Spec-Tabelle abgeschrieben (11 Zeilen, 20 Alt-Specs, Abgleich identisch); `test_ac2_ac7_rueckwirkende_paare_beidseitig_im_kopf` grün; `feat_3122_was_steht_wo.md:7` trägt `superseded_by: [ADR-0125 (Nr. 16, AC-35 bis AC-37)]`.
  Code reference: tests/test_spec_supersedes_drift.py:381
  Code reference: docs/specs/modules/feat_3122_was_steht_wo.md:7
- AC-3: `test_ac3_fehlendes_ziel_ist_rot`, `test_ac3_fehlende_pfad_und_adr_ziele_sind_rot`, `test_ac3_mehrdeutiger_stem_ist_rot` grün.
  Code reference: tests/test_spec_supersedes_drift.py:314
- AC-4: `test_ac4_neue_spec_ohne_supersedes_key_ist_rot` grün; Vorlage trägt `supersedes: []`.
  Code reference: docs/specs/_template.md:7
- AC-5: `test_ac5_fuenf_live_specs_nicht_draft` über den echten Bestand.
  Code reference: tests/test_spec_supersedes_drift.py:411
- AC-6: `pruefe_bestand(wurzel, live_specs)` wird mit `tmp_path` und mit dem Repo aufgerufen.
  Code reference: tests/test_spec_supersedes_drift.py:373
- AC-8: Überschrift „## Schritt 1“ in Zeile 37, Satz in Zeile 50-52, „## Schritt 2 + 3“ erst in Zeile 59; der Test schneidet genau Schritt 1 aus.
  Code reference: .claude/commands/70-deploy.md:50
  Code reference: tests/test_spec_supersedes_drift.py:428
- AC-9: Docstring „Prüfdatum 2027-03-05“ und Tabellenzeile in gates_und_ratschen.
  Code reference: tests/test_spec_supersedes_drift.py:20
  Code reference: docs/reference/gates_und_ratschen.md:1113
- Andere Tests/Hooks: `supersedes` wird sonst nirgends ausgewertet; `workflow_gate` liest nur `status`/`created`; `tests/test_adr_index_drift.py` grün; Begleitlauf über 29 doku-nahe Testdateien: 2869 passed, 1 skipped.

### Runde 2
**Adversary:** Mutations-Gegenprobe (String-Ersetzung, externe Sicherung im Scratchpad, Rückspielung per md5sum geprüft, alle „restored-ok“):
| Mutation | Ergebnis |
|---|---|
| (a) `superseded_by` in `configurable_thresholds.md` entfernt | rot: `test_ac6_echter_bestand…`, `test_ac2_ac7_rueckwirkende_paare…` |
| (b) Ziel umbenannt (`…pille_abo_ampelX`) | rot: dieselben zwei Tests |
| (c) `feat_1737` auf `draft` | rot: `test_ac6_echter_bestand…`, `test_ac5_fuenf_live_specs…` |
| (d) `supersedes: []` aus der Vorlage entfernt | rot: `test_ac4_vorlage_traegt_supersedes_key` |
| (e) 70-deploy-Satz entfernt | rot: `test_ac8_…` |
| (f) Datum in gates_und_ratschen geändert | rot: `test_ac9_…` |
| (f2) Datum im Docstring geändert | rot: `test_ac9_…` |
| Zusatz: `feat_3122` ADR-0125 → ADR-0126 (existiert) | rot: `test_ac7_feat_3122_verweist_auf_adr_0125` |
8 von 8 Mutationen gefangen. Die Prüfung wirkt gegen den echten Bestand, nicht nur gegen synthetische Daten.
**Implementierer:** Bestätigt. Findings nur LOW:

```
Finding F001
  Severity: LOW
  Category: anti_pattern
  Code reference: .claude/commands/70-deploy.md:50
  Description: Satz „Vor dem Push …“ steht am Ende von Schritt 1 nach dem Merge-Block.
  Spec requirement: AC-8
  Conflict: Inhalt und Abschnitt erfüllen AC-8; nur die Leseposition wirkt nachträglich.
  Remediation: optional verschieben. Entscheidung Orchestrator: akzeptiert (AC-8 erfüllt, Test prüft Abschnitt).

Finding F002
  Severity: LOW
  Category: edge_case
  Code reference: docs/specs/_archive/modules/issue_568_home_redesign.md:1
  Description: Archiv-Spec ohne Kopf erhielt einen neuen Kopf mit `status: implemented`.
  Spec requirement: Scope (nur Köpfe nachziehen)
  Conflict: Status ohne Beleg im Text, faktisch plausibel (Archiv, Home-Redesign ausgeliefert).
  Remediation: optional `status` weglassen. Entscheidung Orchestrator: akzeptiert.
```
Keine CRITICAL/HIGH/MEDIUM-Findings.

## Herkunft der Vorbedingungen

- Frontmatter-Format der Spec-Köpfe: aus dem Bestand, vom Test gelesen.
- Stichtag 2026-12-05 und Paar-Tabelle: aus der Spec, im Test von Hand abgeschrieben (kein Import).

## Verdict

VERDICT: VERIFIED

Tests: 16 passed (Wächter), 2869 passed / 1 skipped im Begleitlauf. Mutationen 8/8 gefangen. Checkliste 12/12 bewiesen. Offen nur LOW F001, F002 (akzeptiert).

## Geprüfte Dateien

- sha256:81cd9772a6576d1024f618ae036386be48495904fdaf14c680f00aa2f82b6a33  .claude/commands/70-deploy.md
- sha256:cb94b90ec9042b2be26b3f03a03dbdefc6d88c7790cd4fe8a72ffe225e5ca34b  docs/reference/gates_und_ratschen.md
- sha256:f481f0921d9df6446eedc804a658085ea358c069e6db2b4d4acf1306edf1fde9  docs/specs/_template.md
- sha256:cd36d56321d449401a89bdc8f17277cc12eeeebcf829df212ceafdca651af859  docs/specs/modules/feat_3122_was_steht_wo.md
- sha256:7b038424bcf3954421a203cee6df5285d642524755322b99b313ca0e4f926642  tests/test_spec_supersedes_drift.py

## Prüfbasis

- base: 65d7f26d31f211d9f98bacdc3c3791a1bb15d2bd
- blob:12e2a0931add176e3247efe04c267204a5f3436a  .claude/commands/70-deploy.md
- blob:d9ee73f84420a70da53f6110979a07948d9e3349  docs/reference/gates_und_ratschen.md
- blob:60adead64c1b915a0d0ac7c3e114493ba0af5ae3  docs/specs/_template.md
- blob:03c242c30434a83c9e9ec01ebb3e489a50d82d23  docs/specs/modules/feat_3122_was_steht_wo.md
- blob:15a9a60b4f68c149c01edd5f600191960541bcb2  tests/test_spec_supersedes_drift.py
- fp:22fccceb04fc20e10c63c428e8cd47e79431f70b7cd1c76c2e05916c7eff4c48  .claude/commands/70-deploy.md
- fp:aa82e1f02e00a4182d05bbdc56b6fe68cc59697f58e614affa81ddd55fe7259d  docs/reference/gates_und_ratschen.md
- fp:90c862e9c23d16b917117302ccc571db3d898dee5065b309d89727d159a5c990  docs/specs/_template.md
- fp:d4f17bbc691a08caee61964a8be8ea515b6614a606825f1fe2555226d2604b1a  docs/specs/modules/feat_3122_was_steht_wo.md
- fp:2c59a673d658717f666f3c4e549fcb63a25bcb52d1157c50f5fc4cd334860d03  tests/test_spec_supersedes_drift.py
