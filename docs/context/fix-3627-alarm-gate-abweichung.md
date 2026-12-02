# Context: fix-3627-alarm-gate-abweichung

Issue #3627 (Epic #3585, Teil S3). Voraussetzungen S1 (#3625, Abweichungs-Prüfer) und S2 (#3626, Staging-Prüfweg) sind geschlossen.

## Request Summary

1. **Renderer-Gate:** Werden Alarm-Renderer (`src/output/renderers/alert/*.py` außer `official_alerts.py`) gestaged, verlangt das Gate heute nur einen frischen, bestandenen Radar-Nachweis. Diese Dateien erzeugen aber Radar- UND Abweichungs-Alarm (`render.py`/`project.py`/`model.py`). Künftig zusätzlich ein frischer, bestandener Nachweis von `deviation_alert_mail_validator.py` (`*_deviation_alert_validation.yaml`, `workflow_id` == aktiver Workflow, `passed: true`, `validated_at` jünger als die gestagte Alarm-Datei).
2. **Radar- und Warn-Mail-Prüfer** (`radar_alert_mail_validator.py`, `official_alert_mail_validator.py`): `validate_message` gibt bei fremdem `X-GZ-Mail-Type` heute `(True, [Info])` zurück → `main()` Exit 0 und Log `passed: true`. Künftig wie Abweichungs-/Briefing-Prüfer (#1282): fremder Typ = kein Bestehen (`ok=False`, Exit 1, Log `passed: false`).

## Related Files

| Datei | Rolle |
|---|---|
| `.claude/hooks/renderer_mail_gate.py` | Gate; `_RADAR_PATTERNS` (Z. 60), `_radar_validator_log_ok` (Z. 257), `_official_validator_log_ok` (Z. 300, fast gleich), `_do_hook` (Z. 498: `radar_ok`, Fehlertexte Z. 608ff.) |
| `.claude/hooks/radar_alert_mail_validator.py` | `validate_message` Z. 170–185 (No-Op True), `main` Z. 368 |
| `.claude/hooks/official_alert_mail_validator.py` | `validate_message` Z. 300–311 (No-Op True), `main` Z. 568 |
| `.claude/hooks/deviation_alert_mail_validator.py` | Vorbild: Z. 492–497 (fremder Typ = kein Bestehen), Log-Schreiber Z. 522 (`deviation_alert_validation`) |
| `.claude/hooks/briefing_mail_validator.py` | Vorbild: Z. 1382–1402, `skipped: true` im Log |
| `tests/tdd/test_issue_830_radar_alert_validator.py` | `test_ac2_validator_exit2_for_wrong_mail_type` (Z. 159) erwartet heute ok=True → muss umgedreht werden; Gate-Tests Z. 309ff. |
| `tests/tdd/test_official_alert_mail_validator.py` | `test_wrong_mail_type_is_clean_noop` (Z. 182) erwartet ok=True → umdrehen |
| `tests/tdd/test_validator_log_unique_filenames.py` | `_GATE_CASES` (Z. 161) — Abweichungs-Fall ergänzen (`_deviation_validator_log_ok`) |
| `docs/reference/mail_validators.md`, `docs/reference/gates_und_ratschen.md` | Doku nachziehen |

## Existing Patterns

- Gate-Nachweisfunktionen (`_radar_validator_log_ok`, `_official_validator_log_ok`) sind Kopien mit anderem Log-Glob und Mtime-Prädikat → neue Funktion für den Abweichungs-Log nach demselben Muster (oder gemeinsamer Helfer).
- „Fremder Mailtyp ist nie Bestehen" (#1282) ist im Abweichungs- und Briefing-Prüfer bereits umgesetzt.
- IMAP-Auswahl der Radar/Warn-Prüfer filtert schon nach Typ (`_message_matches`); der fremde Typ kommt praktisch nur über `--eml` oder direkte Aufrufe von `validate_message`.

## Dependencies / Dependents

- Aufrufer der Radar/Warn-Prüfer: `scripts/send_gate_test_mails.py` (druckt Prüfaufrufe), `.claude/commands/e2e-verify.md`, `email_spec_validator.py` / `e2e_browser_test.py` (nur Kommentare). Keiner verlässt sich auf das No-Op-Bestehen (zu prüfen in der Analyse).
- Abweichungs-Prüfer braucht `--konfig` (Trip-/Vergleichs-JSON); Staging-Weg aus S2 (`send_gate_test_mails.py` druckt den Aufruf).

## Existing Specs

- `docs/specs/modules/feat_3585_s1_deviation_alert_validator.md`, `feat_3626_s2_deviation_staging_pruefweg.md`, `fix_3691_deviation_pruefer_schwellen_aufbau.md`
- `docs/specs/_archive/modules/issue_830_radar_alert_validator.md` (ursprüngliche No-Op-Festlegung, wird hiermit abgelöst)

## Risks

- Gate-Code = hohes Adversary-Risiko (2 Dialogrunden).
- Bestehende Tests verankern das alte No-Op-Verhalten → bewusst umstellen, nicht still.
- Künftige Commits an Alarm-Renderern werden aufwendiger (zwei Staging-Nachweise); Abhilfe-Text im Gate muss den Abweichungs-Aufruf (mit `--konfig`) nennen.

## Analysis

**Type:** Feature (Prüflücke im Werkzeug, kein Nutzerfehler). Score 2 → Kontext und Analyse in einem Durchgang (Intake-Regel Summe 1–3).

### Affected Files (Change Type)

| Datei | Change |
|---|---|
| `.claude/hooks/renderer_mail_gate.py` | MODIFY: generischer Log-Prüfer `_alert_log_ok(shared, name, repo, staged, kind, is_file)`; `_radar_validator_log_ok`/`_official_validator_log_ok` werden dünne Hüllen; neu `_deviation_validator_log_ok` (Log `*_deviation_alert_validation.yaml`, Frische gegen dieselben Radar-Muster-Dateien); `_do_hook`: `deviation_ok` wenn `radar_staged`; Fehlertext mit Abhilfe (`send_gate_test_mails.py` + `deviation_alert_mail_validator.py --konfig … --kontext … --subject-contains …`) |
| `.claude/hooks/radar_alert_mail_validator.py` | MODIFY: fremder/fehlender Typ → `(False, ["… No-Op ist kein Bestehen"])` → Exit 1, Log `passed: false` |
| `.claude/hooks/official_alert_mail_validator.py` | MODIFY: dito |
| `tests/tdd/test_issue_830_radar_alert_validator.py` | MODIFY: `test_ac2_validator_exit2_for_wrong_mail_type` umdrehen (ok=False) |
| `tests/tdd/test_official_alert_mail_validator.py` | MODIFY: `test_wrong_mail_type_is_clean_noop` umdrehen |
| `tests/tdd/test_validator_log_unique_filenames.py` | MODIFY: `_GATE_CASES` um Abweichungs-Fall ergänzen |
| `tests/tdd/test_issue_3627_alarm_gate_abweichung.py` | CREATE: Gate an echtem temporärem Git-Repo (nur Radar-Log → blockt; Radar+Abweichung frisch → erlaubt; Abweichungs-Log veraltet / `passed: false` / anderer Workflow → blockt; `official_alerts.py` allein verlangt KEINEN Abweichungs-Nachweis); Prüfer: fremder Typ per `--eml` → Exit 1 und Log `passed: false` |
| `docs/reference/mail_validators.md`, `docs/reference/gates_und_ratschen.md` | MODIFY: Doku |

### Scope / Risk

~5 Quelldateien (Gate, 2 Prüfer, 2 Doku) + Tests, Quell-Delta ≈ +40/−40 LoC (Refaktor spart Duplikat). Risiko hoch nach Adversary-Regel (Gate-Code) → 2 Dialogrunden.

### Technical Approach

1. Gate: generischen Log-Prüfer einführen; Abweichungs-Nachweis nur verlangen, wenn Radar-Muster-Dateien gestaged sind (dieselben Renderer erzeugen den Abweichungs-Alarm; `official_alerts.py` nicht).
2. Prüfer: fremder Typ ⇒ kein Bestehen, analog `deviation_alert_mail_validator.validate_message` (#1282). Die IMAP-Auswahl filtert ohnehin nach Typ; betroffen sind `--eml` und Direktaufrufe.
3. Kein Aufrufer verlässt sich auf das alte No-Op-Bestehen (geprüft: `e2e-verify.md`, `send_gate_test_mails.py`; übrige Hooks erwähnen die Prüfer nur in Kommentaren).
4. Die alte Festlegung „No-Op = Bestehen" aus `issue_830` (archiviert) wird in der neuen Spec ausdrücklich abgelöst; kein ADR betroffen (Werkzeug-Detail, #1282-Grundsatz gilt bereits).

### Dependencies

S1/S2 geschlossen; der Abweichungs-Prüfer schreibt sein Log bereits über `_validator_log.place_exclusively` mit `workflow_id` und `validated_at` (UTC, naiv) — vom Gate-Parser lesbar.

### Open Questions

Keine Produktfrage.
