---
entity_id: validator_log_isolation_3914
type: fast
created: 2026-12-27
supersedes: []
status: draft
---

# Mini-Spec: Testläufe schreiben keine Validator-Nachweise ins geteilte Protokoll

**Issue #3914.** Beim Testlauf der Prüfstation entstanden im geteilten
Protokoll-Ordner der Validatoren Dateien unter der ID des aktiven Workflows,
ohne dass ein Validator gegen eine echte Mail lief. Das Commit-Gate für
Mail-Änderungen liest das jüngste Protokoll dieses Workflows und konnte
dadurch fälschlich durchlassen oder grundlos blockieren.

**Ansatz:** Alle sechs Validatoren (briefing, email_spec, radar_alert,
official_alert, deviation_alert, kanal) beachten die Umgebungsvariable
`GZ_WORKFLOW_LOG_DIR`; ist sie gesetzt, schreiben sie dorthin. Eine
Session-Fixture in `tests/conftest.py` setzt sie für jeden Testlauf auf ein
temporäres Verzeichnis (auch für Subprozesse). Im Betrieb ist sie ungesetzt,
der Standardpfad bleibt unverändert.

## Scope

Hilfsfunktion in `_validator_log.py`, die sechs Validatoren (je eine Zeile), Fixture in `tests/conftest.py`, neuer Test `tests/tdd/test_3914_validator_log_isolation.py`. Keine Datenformate, keine Kundenwirkung.

## Definition of Done

Neuer Test grün, bestehende Validator- und Gate-Tests grün, geteiltes Protokoll nach dem Lauf unverändert.

## Test Plan

Der neue Test ruft die Schreibfunktionen der Validatoren echt auf und vergleicht den Dateibestand des geteilten Ordners vorher/nachher (AC-1). Ein zweiter Test entfernt die Variable und prüft, dass `kanal_validator._standard_log_dir()` wieder auf das geteilte Protokoll-Verzeichnis zeigt (AC-2). Dazu Lauf der Tests zu Validator-Log und Renderer-Gate.

## Acceptance Criteria

- **AC-1:** Given ein Testlauf, When ein Validator sein Protokoll schreibt, Then liegt die Datei im temporären Verzeichnis und das geteilte Protokoll-Verzeichnis ist unverändert.
- **AC-2:** Given `GZ_WORKFLOW_LOG_DIR` ist nicht gesetzt (Betrieb), When ein Validator schreibt, Then gilt unverändert der bisherige Ablageort im geteilten Hauptrepo.
- **AC-3:** Given die bestehenden Tests zu Validator-Protokollen und Renderer-Gate, When sie laufen, Then bleiben sie grün.
