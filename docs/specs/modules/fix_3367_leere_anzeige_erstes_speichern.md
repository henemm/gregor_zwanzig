---
entity_id: fix_3367_leere_anzeige_erstes_speichern
type: bugfix
created: 2026-11-30
updated: 2026-11-30
status: approved
version: "1.0"
workflow: fix-3367-leere-anzeige
tags: [trip, was-steht-wo, display_config, go-store]
---

# Erstes Speichern von „Was steht wo“ ändert die Größen bei leerer Anzeige-Einstellung nicht (Issue #3367)

## Approval

- [x] Approved (Auftrag Epic #2791, Haupt-Sitzung 2026-11-30; Bug-Issue)

## Purpose

Ein Trip mit `display_config: {}` (oder null) liest der Python-Lader als Register-Standard. Speichert Go die Tabelle, steht danach nur `{placements}` in der Datei; das liest der Lader als „nie eingestellt“ (Profil-Vorgabe) und die Briefing-Größen wechseln. Go schreibt deshalb bei zuvor leerem display_config zusätzlich `metrics: []` (Altbestand, #3047 H5, derselbe Register-Standard).

## Source

- **File:** `internal/store/briefing_placements.go` (`SaveBriefingPlacements`)

> **Schicht:** Go-Store (Read-Modify-Write bleibt, nur ein leeres Feld wird ergänzt). **Mandantentrennung:** unverändert über `s.UserID`; Test mit zwei Nutzern. **Kanäle:** Größen aller Kanäle bleiben gleich.

## Scope

- **In:** `SaveBriefingPlacements` (Go-Store) ergänzt bei zuvor leerem (`{}`/null) Trip-`display_config` zusätzlich `metrics: []`.
- **Aus:** Python-Lader (liest `{metrics: []}` bereits als Register-Standard), Orts-Vergleiche (`vergleich`), Trips ohne `display_config`-Schlüssel, Trips mit Fremdfeldern oder Metriken, Frontend. Betroffen: 1 Produktionsdatei (+7 Zeilen), 2 Testdateien.

## Definition of Done

- Go-Test `briefing_placements_leer_3367_test.go` am Stand von `origin/main` rot, mit Fix grün.
- Python-Test `test_loader_leeres_display_config_3367.py` grün (Lader-Vertrag).
- Adversary + Mutations-Gegenprobe ohne offenes Finding.
- PR mit allen 6 CI-Checks grün; Issue offen bis Staging-Abnahme.

## Test Plan

- `go test ./internal/store -run 'SaveBriefingPlacements_(LeeresDisplayConfig|VergleichBekommtKein)'` (leer vor/nach Speichern, fehlender Schlüssel, Fremdfelder, vorhandene Metriken, Orte-Abos, zwei Nutzer).
- `PYTHONPATH=src uv run pytest tests/unit/test_loader_leeres_display_config_3367.py -p no:warnings`.

## Acceptance Criteria

- **AC-1:** Given ein Trip hat `display_config` als `{}` oder null, When die Tabelle „Was steht wo“ erstmals gespeichert wird, Then trägt die Datei `metrics: []` und der Lader liefert dieselben Größen wie vorher.
- **AC-2:** Given display_config fehlt, hat Fremdfelder oder bereits Metriken, Then wird kein `metrics` ergänzt bzw. bestehende bleiben unverändert; Orte-Abos bleiben unberührt.
- **AC-3:** Given zwei Nutzer mit gleicher Trip-Kennung, Then bleibt der Trip des anderen Nutzers unverändert.
