# Kontext: fix-3367-leere-anzeige (Issue #3367)

## Problem
Trip mit `display_config: {}` (oder null): das erste Speichern der Tabelle "Was steht wo" schreibt nur `{placements}`. Der Python-Lader (`src/app/loader.py`) liest `{placements}` ohne `metrics` als "nie eingestellt" (Profil-Vorgabe), `{}` dagegen als Register-Standard. Die Briefing-Größen wechseln ohne Nutzerhandlung.

## Betroffene Stellen
- `internal/store/briefing_placements.go` `SaveBriefingPlacements` (Read-Modify-Write auf `display_config`).
- `src/app/loader.py` (liest `metrics: []` als Altbestand = Register-Standard, #3047 H5) - unverändert.

## Entscheidung
Fix auf Go-Seite: bei zuvor leerem display_config zusätzlich `metrics: []` schreiben. Nicht bei fehlendem Schlüssel, Fremdfeldern, vorhandenen Metriken oder Orts-Vergleichen. Read-Modify-Write mit Merge bleibt (Daten-Schema-Regel).

## Mandantentrennung
`s.UserID` unverändert; Test mit zwei Nutzern.

## Rot-Nachweis
Go-Test `internal/store/briefing_placements_leer_3367_test.go` ist am Stand von origin/main rot.

## Mac-Übernahme (2026-12-02, Sammelauftrag #3648)
- PR #3599 per update-branch auf aktuellen main gebracht (56 Commits), keine Konflikte.
- Nachtrag am Issue (aus #3020 R1, Kennung `BEFUND_B9` in `frontend/src/lib/components/shared/wetter-tab/__tests__/editor_standard_gleich_ausgabe_3020.test.ts`): Trip **ohne** `display_config` bzw. nur mit `placements` zeigt im Reiter Wetter andere Größen als Karte/Mail. Laut freigegebener Spec ausdrücklich „Aus“ → bleibt als Folge-Issue offen, wird nicht in diesem PR behoben.
- Offener Schritt: RED gegen main-Code erneut belegen, Adversary auf Merge-Stand, CI, Merge, Staging, Prod.

## Analysis
- **Type:** Bugfix (Root Cause belegt, Cloud-Analyse auf Merge-Stand nachgeprüft).
- **Root Cause:** `src/app/loader.py:630-634` (`_nur_placements`) wertet ein `display_config`, das allein `placements` trägt, als „nie eingestellt“ → Profil-Vorgabe; `{}`/null führt dagegen über `loader.py:1080-1091` zum Register-Standard. `internal/store/briefing_placements.go` `SaveBriefingPlacements` machte aus `{}` beim ersten Speichern `{placements}` → Größenwechsel.
- **Affected Files:** `internal/store/briefing_placements.go` (MODIFY, +7), `internal/store/briefing_placements_leer_3367_test.go` (CREATE), `tests/unit/test_loader_leeres_display_config_3367.py` (CREATE), `docs/reference/api_contract.md` (MODIFY, 1 Zeile).
- **Scope/Risk:** niedrig–mittel; ein Zweig im Tabellen-PUT, nur Trips mit leerem display_config, Read-Modify-Write bleibt.
- **Approach:** Go ergänzt `metrics: []` (Altbestand #3047 H5 = Register-Standard) nur wenn display_config-Schlüssel vorhanden und leer und kein Orts-Vergleich.
- **Dependencies:** Lader-Vertrag `metrics: []` → Register-Standard (Python-Test sichert ihn).
- **Open Questions:** keine; Nachtrag BEFUND_B9 (Trip ohne display_config) laut Spec „Aus“ → Folge-Issue.
