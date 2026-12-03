---
entity_id: fix_3627_alarm_gate_abweichung
type: bugfix
issue: 3627
epic: 3585
created: 2026-12-02
updated: 2026-12-02
status: draft
version: "1.0"
tags: [issue-3585, issue-3627, mail-validatoren, renderer-gate, abweichungs-alarm, scheibe-3]
workflow: fix-3627-alarm-gate-abweichung
---

# Scheibe S3: Renderer-Gate verlangt den Abweichungs-Nachweis, fremder Mailtyp ist kein Bestehen

## Approval

- [ ] Approved

## Purpose

Die Alarm-Renderer unter `src/output/renderers/alert/` (außer `official_alerts.py`) erzeugen Radar- und Abweichungs-Alarm, das Renderer-Gate verlangt beim Commit aber nur einen Radar-Nachweis. Der Abweichungs-Alarm kann so ungeprüft geändert werden, obwohl es seit S1 (#3625) und S2 (#3626) einen Prüfer und einen Staging-Weg dafür gibt. Zusätzlich melden der Radar- und der Warn-Prüfer bei fremdem oder fehlendem `X-GZ-Mail-Type` „bestanden" (stilles No-Op), was einen Nachweis ohne Prüfung erzeugen kann. Diese Scheibe schließt beide Lücken. Scheibe S3 des Epics #3585 (Issue #3627).

## Source

- **File:** `.claude/hooks/renderer_mail_gate.py` (MODIFY), `.claude/hooks/radar_alert_mail_validator.py` (MODIFY), `.claude/hooks/official_alert_mail_validator.py` (MODIFY)
- **Identifier:** `_RADAR_PATTERNS`, `_radar_validator_log_ok`, `_official_validator_log_ok`, neu `_alert_log_ok` und `_deviation_validator_log_ok`, `_do_hook`; `radar_alert_mail_validator.validate_message`, `official_alert_mail_validator.validate_message`
- Vorbild für „fremder Typ ist kein Bestehen": `deviation_alert_mail_validator.validate_message` und `briefing_mail_validator.py` (Grundsatz #1282).

> Schicht: Werkzeug (`.claude/hooks/`, `tests/`, `docs/`). Kein Produktcode in `api/`, `src/`, `internal/`, `frontend/`; die gestageten Renderer werden nur überwacht, nicht geändert.

> Querschnitt: Kein Trip/Vergleich-Pendant im Gate (Alarm-Renderer sind geteilt, der Abweichungs-Prüfer kennt `--kontext trip|vergleich` bereits). Keine Nutzerdaten bewegt, daher kein Zwei-Nutzer-Test. Kanäle: betroffen ist nur der E-Mail-Prüfweg, Inhalt und Kanäle des Alarms bleiben unverändert.

> **Ablösung:** Die Festlegung aus der archivierten Spec `docs/specs/_archive/modules/issue_830_radar_alert_validator.md` („fremder Mailtyp = sauberes No-Op mit Bestehen") wird hiermit ausdrücklich abgelöst. Es gilt der Grundsatz #1282: „No-Op ist kein Bestehen", wie schon beim Abweichungs- und Briefing-Prüfer.

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `.claude/hooks/renderer_mail_gate.py` | MODIFY | generischer Log-Prüfer `_alert_log_ok`; `_radar_validator_log_ok` und `_official_validator_log_ok` als dünne Hüllen; neu `_deviation_validator_log_ok` (Log `*_deviation_alert_validation.yaml`); `_do_hook` verlangt bei gestagten Radar-Muster-Dateien zusätzlich `deviation_ok`; Fehlertext mit Abhilfe |
| `.claude/hooks/radar_alert_mail_validator.py` | MODIFY | fremder/fehlender Mailtyp: `(False, [... "No-Op ist kein Bestehen"])`, Exit 1, Log `passed: false` |
| `.claude/hooks/official_alert_mail_validator.py` | MODIFY | dito |
| `tests/tdd/test_issue_830_radar_alert_validator.py` | MODIFY | `test_ac2_validator_exit2_for_wrong_mail_type` umdrehen (ok=False) |
| `tests/tdd/test_official_alert_mail_validator.py` | MODIFY | `test_wrong_mail_type_is_clean_noop` umdrehen |
| `tests/tdd/test_validator_log_unique_filenames.py` | MODIFY | `_GATE_CASES` um den Abweichungs-Fall ergänzen |
| `tests/tdd/test_issue_3627_alarm_gate_abweichung.py` | CREATE | Gate-Läufe an temporärem Git-Repo, Prüfer-Läufe an echten `.eml`-Dateien |
| `docs/reference/mail_validators.md` | MODIFY | Abweichungs-Nachweis im Gate, fremder Typ = kein Bestehen |
| `docs/reference/gates_und_ratschen.md` | MODIFY | Renderer-Gate: zweiter Nachweis für Alarm-Renderer |

## Estimated Scope

- **LoC:** Quellcode ca. +40/-40 (Refaktor spart das Duplikat), Tests ca. +250, Doku ca. +30
- **Files:** 9 (1 CREATE, 8 MODIFY)
- **Effort:** medium (Gate-Code, hohes Adversary-Risiko, zwei Dialogrunden)

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `.claude/hooks/deviation_alert_mail_validator.py` (S1, #3625) | module | schreibt den Nachweis `*_deviation_alert_validation.yaml` mit `workflow_id`, `passed`, `validated_at` (UTC, naiv) über `_validator_log.place_exclusively`; Vorbild für Typ-Strenge |
| `.claude/hooks/_validator_log.py` | module | Ablage und Dateinamen der Nachweise |
| `scripts/send_gate_test_mails.py` (S2, #3626) | script | erzeugt Testmails, druckt den Abweichungs-Prüfaufruf (`--only deviation`) |
| `.claude/hooks/briefing_mail_validator.py` | module | Vorbild `skipped`/Typ-Strenge (nur gelesen) |
| `tests/tdd/test_validator_log_unique_filenames.py` | Test | `_GATE_CASES` für eindeutige Nachweisdateien |
| `feat_3585_s1_deviation_alert_validator`, `feat_3626_s2_deviation_staging_pruefweg`, `fix_3691_deviation_pruefer_schwellen_aufbau` | Spec | Prüfer und Staging-Weg des Abweichungs-Alarms |
| `issue_830_radar_alert_validator` (archiviert) | Spec | abgelöste No-Op-Festlegung |

## Implementation Details

**Gate.** Ein generischer Log-Prüfer `_alert_log_ok(shared, name, repo, staged, kind, is_file)` ersetzt die zwei fast identischen Kopien; `_radar_validator_log_ok` und `_official_validator_log_ok` rufen ihn mit ihrem Log-Glob und Datei-Prädikat. Neu `_deviation_validator_log_ok` mit Glob `*_deviation_alert_validation.yaml`; die Frische wird gegen dieselben Radar-Muster-Dateien (`_RADAR_PATTERNS`, ohne `official_alerts.py`) gemessen, weil dieselben Renderer den Abweichungs-Alarm erzeugen. Ein Nachweis zählt nur, wenn `passed: true`, `workflow_id` gleich dem aktiven Workflow und `validated_at` jünger als die neueste gestagte Alarm-Datei. In `_do_hook` wird `deviation_ok` nur verlangt, wenn `radar_staged` gilt; `official_alerts.py` allein verlangt ihn nicht. Der Fehlertext nennt den fehlenden Abweichungs-Nachweis samt Abhilfe: Testmails über `scripts/send_gate_test_mails.py --only deviation`, dann `deviation_alert_mail_validator.py --konfig … --kontext … --subject-contains …`.

**Prüfer.** In `radar_alert_mail_validator.validate_message` und `official_alert_mail_validator.validate_message` liefert ein fremder oder fehlender `X-GZ-Mail-Type` künftig `(False, ["... No-Op ist kein Bestehen"])` statt `(True, [Info])`; `main()` endet mit Exit 1 und das Log trägt `passed: false`. Die IMAP-Auswahl filtert schon nach Typ, der fremde Typ erreicht `validate_message` praktisch nur über `--eml` oder Direktaufruf. Kein Aufrufer (`e2e-verify.md`, `send_gate_test_mails.py`, übrige Hooks) verlässt sich auf das alte No-Op-Bestehen.

**Tests.** Echte Hook-Läufe als Unterprozess an einem temporären Git-Repo mit gestageter Alarm-Datei und echten Nachweis-Dateien; Prüfer-Läufe an echten `.eml`-Dateien. Kein Mock-Theater. Mutations-Gegenprobe durch den Adversary (z. B. `deviation_ok` entfernen, `workflow_id`-Vergleich entfernen, Frischevergleich umkehren, No-Op wieder auf True).

## Expected Behavior

- **Input:** Commit mit gestageten Alarm-Renderern bzw. Prüfer-Aufruf mit beliebiger Mail.
- **Output:** Gate erlaubt nur mit zwei frischen, bestandenen Nachweisen (Radar und Abweichung) des aktiven Workflows; Prüfer melden bei fremdem Mailtyp Exit 1.
- **Side effects:** Log-Datei mit `passed: false` bei fremdem Typ; künftige Commits an Alarm-Renderern brauchen zwei Staging-Nachweise.

## Acceptance Criteria

- **AC-1:** Given ein Alarm-Renderer (Radar-Muster, nicht `official_alerts.py`) ist gestaged und es liegt ein frischer bestandener Radar-Nachweis, aber kein Abweichungs-Nachweis vor / When der Commit versucht wird / Then blockiert das Renderer-Gate mit Exit 2, und die Meldung nennt den fehlenden Abweichungs-Nachweis samt Abhilfe (`scripts/send_gate_test_mails.py` und `deviation_alert_mail_validator.py --konfig … --kontext … --subject-contains …`).
  - Test: echter Hook-Lauf an temporärem Git-Repo mit gestagetem Renderer und nur Radar-Nachweis; Exit 2 und Meldungstext geprüft.
- **AC-2:** Given ein Alarm-Renderer ist gestaged und beide Nachweise (Radar und Abweichung) sind bestanden, gehören zum aktiven Workflow und sind jünger als die gestagte Datei / When der Commit versucht wird / Then erlaubt das Gate den Commit.
  - Test: echter Hook-Lauf mit beiden frischen Nachweis-Dateien; Exit 0.
- **AC-3:** Given der Abweichungs-Nachweis ist veraltet, hat `passed: false` oder stammt von einem anderen Workflow / When der Commit mit gestagtem Alarm-Renderer versucht wird / Then blockiert das Gate mit Exit 2 und benennt den Abweichungs-Nachweis als Grund.
  - Test: drei echte Hook-Läufe (veraltet, `passed: false`, fremder Workflow), je Exit 2.
- **AC-4:** Given nur `official_alerts.py` ist gestaged und der Warn-Nachweis ist frisch und bestanden, aber es gibt keinen Abweichungs-Nachweis / When der Commit versucht wird / Then verlangt das Gate keinen Abweichungs-Nachweis und erlaubt den Commit wie bisher.
  - Test: echter Hook-Lauf mit nur Warn-Nachweis; Exit 0.
- **AC-5:** Given eine echte `.eml` mit fremdem oder fehlendem `X-GZ-Mail-Type` / When der Radar-Prüfer sie per `--eml` prüft / Then endet er mit Exit 1, das Log enthält `passed: false` und die Meldung sagt, dass ein No-Op kein Bestehen ist.
  - Test: Prüfer als Unterprozess an zwei `.eml`-Dateien (fremder Typ, fehlender Typ); Exit-Code, Log und Meldung geprüft; `test_ac2_validator_exit2_for_wrong_mail_type` ist umgedreht.
- **AC-6:** Given eine echte `.eml` mit fremdem oder fehlendem `X-GZ-Mail-Type` / When der Warn-Prüfer (official-alert) sie per `--eml` prüft / Then endet er ebenfalls mit Exit 1, Log `passed: false` und der Meldung „kein Bestehen".
  - Test: Prüfer als Unterprozess an echten `.eml`-Dateien; `test_wrong_mail_type_is_clean_noop` ist umgedreht.
- **AC-7:** Given eine Mail mit dem jeweils richtigen Mailtyp (radar-alert bzw. official-alert) / When der jeweilige Prüfer sie prüft / Then verhält er sich unverändert: gültige Mail Exit 0, fehlerhafte Mail Exit 1, und das Gate für Radar- und Warn-Nachweise arbeitet wie zuvor.
  - Test: Bestandstests von `test_issue_830_radar_alert_validator.py`, `test_official_alert_mail_validator.py` und `test_validator_log_unique_filenames.py` (mit ergänztem Abweichungs-Fall in `_GATE_CASES`) bleiben grün.

## Test Plan

### Automated Tests (TDD RED)

Rot-Nachweis aus Werkzeugsicht: heute erlaubt das Gate den Commit eines Alarm-Renderers ohne Abweichungs-Nachweis, und der Prüfer meldet bei fremdem Mailtyp Exit 0 mit `passed: true`.

- [ ] Test 1: GIVEN gestagter Renderer und nur Radar-Nachweis WHEN Hook THEN Exit 2 mit Abweichungs-Hinweis (AC-1)
- [ ] Test 2: GIVEN beide Nachweise frisch, passed, richtiger Workflow WHEN Hook THEN Exit 0 (AC-2)
- [ ] Test 3: GIVEN Abweichungs-Nachweis veraltet / passed false / anderer Workflow WHEN Hook THEN Exit 2 (AC-3)
- [ ] Test 4: GIVEN nur `official_alerts.py` gestaged WHEN Hook THEN kein Abweichungs-Nachweis verlangt (AC-4)
- [ ] Test 5: GIVEN `.eml` mit fremdem/fehlendem Typ WHEN Radar-Prüfer THEN Exit 1, Log `passed: false` (AC-5)
- [ ] Test 6: GIVEN dieselbe `.eml` WHEN Warn-Prüfer THEN Exit 1, Log `passed: false` (AC-6)
- [ ] Test 7: GIVEN richtige Mailtypen WHEN Prüfer und Gate THEN unverändert (AC-7)

Adversary und Mutations-Gegenprobe sind Pflicht (Mutationen per String-Ersetzung mit externer Sicherungskopie, nie `git checkout/stash/reset`).

## Definition of Done

- Neue Tests rot vor, grün nach der Änderung; umgedrehte Bestandstests und `_GATE_CASES` grün.
- AC-1 bis AC-7 je durch einen Test belegt; Adversary mit Mutations-Gegenprobe bestanden, jedes Finding behoben oder mit Issue-Nummer geführt.
- Doku `mail_validators.md` und `gates_und_ratschen.md` nachgezogen.
- Nachweis: Werkzeug-Änderung, kein Nutzerverhalten; Gate-Prüfung lokal, kein Staging-Lauf nötig.

## Known Limitations

- Künftige Commits an Alarm-Renderern werden aufwendiger: zwei Staging-Nachweise (Radar und Abweichung) statt einem.
- Der Abweichungs-Nachweis wird gegen die Radar-Muster-Dateien gemessen; er unterscheidet nicht, ob die Änderung tatsächlich den Abweichungs-Pfad berührt (bewusst grob, da `render.py`, `project.py` und `model.py` beides speisen).
- Die IMAP-Auswahl der Prüfer bleibt unverändert; die Typ-Strenge wirkt nur auf `--eml` und Direktaufrufe von `validate_message`.
- Warn-Mail-Staging-Weg (S4, #3628) ist nicht Teil dieser Scheibe.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Werkzeug-Detail; der Grundsatz „No-Op ist kein Bestehen" (#1282) gilt bereits für Abweichungs- und Briefing-Prüfer. Die abgelöste Festlegung stammt aus einer archivierten Modul-Spec, nicht aus einem ADR.

## Changelog

- 2026-12-02: Initial spec created (Workflow fix-3627-alarm-gate-abweichung, Issue #3627, Epic #3585).
