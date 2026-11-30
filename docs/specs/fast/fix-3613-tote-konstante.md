---
entity_id: fix_3613_tote_konstante
type: fast
created: 2026-11-30
status: draft
---

# Mini-Spec: fix-3613-tote-konstante

Issue: #3613 (Nebenbefund F010 aus #3572/#3573, Epic #3090)

## Was ändert sich

- `.claude/hooks/kanal_validator.py`: die unbenutzte Konstante `_TRIP_KONTEXTE = ("trip", "route")` wird entfernt (eine Zeile). Trip bleibt wie bisher der Restfall nach `ist_orte_kontext`.

## Was darf sich nicht ändern

- `KONTEXTE` (gültige `--kontext`-Werte) und `_ORTE_KONTEXTE` bleiben unverändert.
- Verhalten des Kanal-Validators für Trip- und Orte-Läufe bleibt identisch (Kontextwahl `auto|trip|route|orte|vergleich`).
- Kein Produktivcode außerhalb des Validators.

## Manuelle Test-Schritte

1. `git grep -n _TRIP_KONTEXTE` → keine Treffer.
2. `uv run pytest tests/tdd/test_3571_kanal_validator.py tests/tdd/test_3572_kanal_validator_orte.py` → grün wie vorher.

## Acceptance Criteria

**AC-1:** Given der Kanal-Validator nach der Änderung, When das Repository nach `_TRIP_KONTEXTE` durchsucht wird, Then gibt es keinen Treffer mehr.

**AC-2:** Given die bestehenden Validator-Tests für Trip- und Orte-Kontext (#3571, #3572), When sie nach der Änderung laufen, Then sind sie unverändert grün, die Kontextwahl `trip`/`route`/`orte`/`vergleich`/`auto` verhält sich wie vorher.

## Inline-Test

- [ ] Bestehende Tests `test_3571_kanal_validator.py` und `test_3572_kanal_validator_orte.py` decken die Kontextwahl ab; kein neuer Test nötig (reine Entfernung toten Codes ohne Verhaltenswirkung).
