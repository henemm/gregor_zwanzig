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
