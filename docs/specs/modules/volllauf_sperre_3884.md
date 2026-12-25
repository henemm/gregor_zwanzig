---
entity_id: volllauf_sperre_3884
type: feature
created: 2026-12-16
updated: 2026-12-25
status: implemented
version: "1.0"
workflow: volllauf-sperre-3884
supersedes: []
tags: [tests, qa-gate, volllauf, sperre, infrastruktur]
---

# Gregor-Volläufe auf dem Server laufen nacheinander (#3884)

## Approval

- [x] Approved

## Purpose

Zwei gleichzeitige Volläufe (je ca. 35 min) überlasten den Server; wechselnde Tests reißen die 30-s-Grenze, und jeder falsche rote Lauf kostet eine Wiederholung. Zwei Läufe ohne Konkurrenz waren auf Anhieb grün (31005 und 31121 bestanden). Gregor meldet seine Volläufe deshalb an der rechnerweiten Sperre des Plugins agent-os-openspec an, sodass ein zweiter Volllauf sichtbar wartet.

## Source

- **File:** `tests/helpers/volllauf_anmeldung.py` (neu), Aufruf aus `tests/conftest.py`
- **Identifier:** `pytest_configure` (conftest, Z. 1040) ruft den Helfer; Plugin-Seite: `core/hooks/volllauf_sperre.py` → `pytest_anmelden(config, projekt)` (agent-os-openspec 4.50.0, agent-os-openspec#1033)

> **Schicht:** Test-Infrastruktur. Kein App-Code, kein Go-/Python-Core-Anteil, keine Nutzerdaten, keine Kanäle betroffen.

## Estimated Scope

- **LoC:** ~50 Produktcode (Helfer, conftest, Konfiguration), Tests zusätzlich
- **Files:** 5 plus Tests
- **Effort:** low

## Scope

### Affected Files

| File | Change Type | Description |
|------|-------------|-------------|
| `openspec.yaml` | MODIFY | Abschnitt `qa_gate`: `serial_run: true` |
| `tests/helpers/volllauf_anmeldung.py` | CREATE | Plugin-Ordner ermitteln, Modul per Dateipfad laden, nur bei Volllauf-Ziel anmelden |
| `tests/conftest.py` | MODIFY | `pytest_configure` ruft den Helfer |
| `docs/reference/gates_und_ratschen.md` | MODIFY | Abschnitt „Sicherer Offline-Volllauf“: Warten und Statusbefehl |
| `tests/test_volllauf_sperre_3884.py` | CREATE | Prozess-Tests zu AC-1 bis AC-5 |
| `docs/artifacts/volllauf-sperre-3884/` | CREATE | Protokoll des Serverlaufs (AC-6) |

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| agent-os-openspec 4.50.0, `core/hooks/volllauf_sperre.py` | plugin | fertige Sperre: `pytest_anmelden`, `qa_gate.serial_run`, Override `OPENSPEC_VOLLLAUF_DIR`, vererbtes `OPENSPEC_VOLLLAUF_PID` |
| `~/.claude/plugins/installed_plugins.json` | register | Fundort des Plugin-Ordners (Schlüssel `agent-os-openspec@…`) |
| `.claude/hooks/renderer_mail_gate.py` (Z. 570-577) | hook | startet `uv run pytest tests/golden/email/` mit timeout=60, bei Zeitüberschreitung fail-open; bleibt unverändert |
| `tests/test_qa_gate_run_timeout_config.py` | test pattern | Vorbild für das Lesen von `openspec.yaml` durch `qa_gate.py` |
| agent-os-openspec#885 | issue (offen) | gemeinsame Konfiguration wird aus dem Haupt-Checkout gelesen |

## Implementation Details

1. **`openspec.yaml`:** unter `qa_gate` `serial_run: true`. Die Wartezeit zählt dann nicht gegen `run_timeout` 3000.
2. **`tests/helpers/volllauf_anmeldung.py`:** Plugin-Ordner aus `~/.claude/plugins/installed_plugins.json` ermitteln (Schlüssel `agent-os-openspec@…`; Eintrag mit scope `user` bevorzugt, sonst der erste). Modul per Dateipfad laden (`importlib`, `sys.path` bleibt unverändert) und `pytest_anmelden(config, "gregor_zwanzig")` aufrufen. Fehlt Register, Datei oder Funktion (CI, altes Plugin) oder ist das Register kaputt: ohne Sperre und ohne Absturz weiter.
3. **Nur Volllauf-Ziele melden an.** Das Plugin hält jeden Ordner für einen Volllauf. Das Mail-Gate startet `uv run pytest tests/golden/email/` (timeout=60, fail-open) und würde während eines fremden Volllaufs warten und danach ungeprüft durchlassen. Der Helfer meldet daher nur an, wenn mindestens ein Ziel den Ordner `tests/tdd` enthält oder gleich ist (Projektwurzel, `tests`, `tests/tdd`; dort liegen ca. 1500 der rund 2000 Testdateien). Kleinere Ordner (`tests/golden/email`, `tests/unit`), einzelne Testdateien, `-k` und `--collect-only` warten nie. Ziele werden relativ zu `config.invocation_params.dir` aufgelöst. Das Gate bleibt unverändert.
4. **`tests/conftest.py`:** `pytest_configure` ruft den Helfer auf.
5. **Doku:** im Abschnitt „Sicherer Offline-Volllauf“ steht, dass ein zweiter Volllauf sichtbar wartet, und der Statusbefehl `python3 <plugin>/core/hooks/volllauf_sperre.py status`.

Innere Testläufe eines Volllaufs erben `OPENSPEC_VOLLLAUF_PID` und warten nicht; Voraussetzung ist, dass kein Test im Bestand einen inneren Lauf mit Ordnerziel und geleerter Umgebung startet (beim Durchsehen des Bestands: alle bauen auf `os.environ` auf; der komplette Volllauf mit gehaltener Sperre belegt es).

## Expected Behavior

- **Input:** pytest-Start mit Ziel Projektwurzel, `tests` oder `tests/tdd`.
- **Output:** Ist die Sperre frei, startet der Lauf und hält sie. Ist sie belegt, nennt der Lauf sofort den Halter (Projekt, Prozessnummer), führt keinen Test aus und startet nach Freigabe von selbst.
- **Side effects:** Sperrdatei unter `~/.openspec/volllauf/` (im Test per `OPENSPEC_VOLLLAUF_DIR` umgeleitet). Alle anderen Läufe unverändert.

## Test Plan

### Automated Tests (TDD RED)

Echte Prozesse, eigenes `OPENSPEC_VOLLLAUF_DIR`, kein geerbtes `OPENSPEC_VOLLLAUF_PID`, keine Mocks. Tests, die das Plugin brauchen, überspringen mit Begründung, wenn es fehlt (z. B. in der CI); die übrigen nutzen ein selbst angelegtes Register unter eigenem HOME.

- [ ] GIVEN Sperre durch fremden Prozess belegt WHEN Volllauf-Ziel gestartet THEN Halter genannt, kein Test läuft, Start nach Freigabe
- [ ] GIVEN Sperre belegt WHEN Einzeldatei, `-k`, `--collect-only` oder `tests/golden/email` THEN Start sofort
- [ ] GIVEN Sperre belegt und verfälschter Golden-Stand WHEN Mail-Gate prüft THEN Gate blockiert weiterhin
- [ ] GIVEN Volllauf hält die Sperre WHEN er innere Läufe startet THEN diese warten nicht; kompletter Volllauf mit Sperre grün
- [ ] GIVEN Plugin fehlt / altes Plugin ohne Sperrdatei / kaputtes Register WHEN Lauf gestartet THEN normaler Start ohne Absturz
- [ ] GIVEN `openspec.yaml` WHEN `qa_gate.py` sie liest THEN `serial_run` ist true
- [ ] GIVEN mehrere Registereinträge WHEN Plugin-Ordner ermittelt THEN der Eintrag mit scope `user` gewinnt

## Acceptance Criteria

- **AC-1:** Given die Sperre ist von einem anderen Prozess belegt / When ein Gregor-Volllauf gestartet wird / Then nennt er sofort den Halter (Projekt, Prozessnummer), beginnt keinen Test und startet nach Freigabe der Sperre von selbst
  - Test: Prozess-Test — fremder Prozess hält die Sperre in eigenem `OPENSPEC_VOLLLAUF_DIR`; Volllauf-Ziel starten, Ausgabe und Ausbleiben von Tests prüfen, Sperre freigeben, Lauf beginnt

- **AC-2:** Given die Sperre ist belegt / When ein Lauf mit einzelnen Testdateien, `-k`, `--collect-only` oder einem kleinen Ordner wie `tests/golden/email` gestartet wird / Then startet er sofort, und ein absichtlich verfälschter Golden-Stand wird während eines fremden Volllaufs weiter vom Mail-Gate blockiert
  - Test: Prozess-Test — je Aufrufart Start ohne Wartezeit; Mail-Gate mit verfälschtem Golden-Stand bei belegter Sperre liefert Blockade

- **AC-3:** Given ein Volllauf hält die Sperre und startet selbst innere Testläufe / When diese beginnen / Then warten sie nicht, und ein kompletter Volllauf mit Sperre endet ohne Selbstblockade grün
  - Test: Prozess-Test — ein Lauf hält die Sperre und startet einen inneren Lauf mit Volllauf-Ziel, dieser beginnt ohne Warten; dazu ein kompletter Gregor-Volllauf mit gehaltener Sperre bis zum grünen Ende

- **AC-4:** Given das Plugin fehlt, ist zu alt (ohne Sperrdatei) oder das Register ist kaputt / When ein Lauf gestartet wird / Then startet er normal ohne Sperre und ohne Absturz
  - Test: Prozess-Test — drei Fälle unter eigenem HOME (kein Register, Plugin ohne Sperrdatei, ungültiges JSON); Lauf endet normal

- **AC-5:** Given `openspec.yaml` mit `serial_run: true` und ein Register mit mehreren Einträgen / When `qa_gate.py` die Konfiguration liest und der Helfer den Plugin-Ordner wählt / Then ist `serial_run` true und der Eintrag mit scope `user` gewinnt
  - Test: Unit wie `tests/test_qa_gate_run_timeout_config.py`; Register mit zwei Einträgen, erwartet wird der user-Pfad

- **AC-6:** Given Gregor-Volllauf und Volllauf von agent-os-openspec werden auf dem Server gleichzeitig gestartet / When beide laufen / Then laufen sie nacheinander und der zweite meldet das Warten
  - Test: Serverlauf — Protokoll mit Zeitstempeln unter `docs/artifacts/volllauf-sperre-3884/`, Kurzfassung im Issue

## Known Limitations

- Nur Linux, je Benutzerkonto; macOS läuft mit Hinweis ohne Sperre.
- Die gemeinsame Konfiguration wird aus dem Haupt-Checkout gelesen (agent-os-openspec#885, offen): bis dieser den neuen Stand hat, wirkt `serial_run` bei `qa_gate`-Läufen aus Worktrees nicht; die Anmeldung in der conftest greift trotzdem, die Wartezeit zählt dann aber gegen die 3000 s.
- Ältere Worktrees ohne diesen Stand melden sich nicht an.
- Wer einen wartenden Lauf in eine eigene kurze Zeitgrenze packt, bricht ihn ab.
- Hängt ein Halter über 90 Minuten, startet der Wartende mit Warnung.
- Verworfen: 30-s-Grenze anheben (behebt die Speichernot nicht), `flock` im Testbefehl (Wartezeit gäbe falsches Rot), alle Ordnerläufe sperren (Mail-Gate, siehe oben), alle Projekte sperren.

## Definition of Done

- [ ] AC-1 bis AC-5 durch automatische Tests belegt, AC-6 durch das Protokoll des Serverlaufs
- [ ] Kompletter Gregor-Volllauf mit gehaltener Sperre grün
- [ ] Alle CI-Prüfungen grün (dort ohne Plugin, also ohne Sperre)
- [ ] Doku aktualisiert, Ergebnis im Issue

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** keine
- **Rationale:** Nutzung der fertigen Plugin-Sperre; keine neue Entscheidungsfläche für das Produkt.

## Changelog

- 2026-12-16: Initial spec created (Issue #3884)
- 2026-12-25: Volllauf hebt seinen `oom_score_adj` auf 800, bei Speichermangel wird er vor den Diensten beendet (Issue #3984)
