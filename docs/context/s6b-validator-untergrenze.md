# Kontext: s6b-validator-untergrenze (#3588, Teil von #2798 S6, Epic #2791)

## Request Summary
Der Orte-Mail-Validator `.claude/hooks/email_spec_validator.py` verlangt ohne `--konfig` weiterhin mindestens 3 Orte. ADR-0107 Nr. 5 (PO-Entscheidung, #2798): Ortszahl gegen das Abo (≥1), keine feste Untergrenze 3. Mit `--konfig` ist das bereits umgesetzt (#3047 F008a, `_min_orte`).

## Related Files
- `.claude/hooks/email_spec_validator.py`: `run_validation(min_locations=3)` Z. ~1816, `validate_message(min_locations=3)` Z. ~1854, `validate_location_count(min_expected=3)` Z. ~1035, `_min_orte` Rückfall `return 3` (ohne `--konfig` und bei Konfig ohne Orte-Kontext) Z. ~2000–2016, CLI-Hilfe `--min-locations` Z. ~2041.
- `docs/reference/mail_validators.md` Z. 468: „Untergrenze … ohne `--konfig` 3 bleibt bei #2798“.
- Tests: `tests/tdd/test_einstellung_gleich_mail_validatoren.py` (Ein-Ort-Fälle VB-B5-3/-5/-6, `--min-locations`-Vorrang Z. 1143–1153), `tests/tdd/test_compare_validator_mail_selection.py` (ruft `min_locations=3` explizit).

## Existing Patterns
`_min_orte(gesetzt, konfig)`: gesetztes `--min-locations` hat Vorrang; mit Orte-Konfiguration Zahl der auflösbaren Orte, ohne Namen `min(3, Kennungen)`.

## Dependencies / Dependents
Aufrufer: CLI (Staging-Abnahmen, `/e2e-verify`), Python-Aufrufe in Tests. Kein Laufzeitcode (`src/`, `api/`, …) betroffen.

## Risks
- Untergrenze 1 schwächt die Prüfung bei Mehr-Orte-Mails ohne `--konfig` (eine fehlende Spalte fiele nicht mehr auf). Gegenmittel steht bereit: `--konfig` bzw. `--min-locations N`; die Doku empfiehlt `--konfig`.
- `min(3, Kennungen)` bei Konfig ohne auflösbare Namen bleibt (keine feste Untergrenze für 1–2 Orte, nur Deckel).

## Analysis

**Type:** Feature (Werkzeug-Änderung, kein Laufzeitcode). Umfang ist durch die S6-Lückenanalyse (Explore, 30.11.) und die Kontext-Suche vollständig kartiert; weitere Such-Agenten entfallen.

**Affected Files**
| Datei | Change | Grund |
|---|---|---|
| `.claude/hooks/email_spec_validator.py` | MODIFY | Standard der Mindest-Ortszahl 3 → 1 in `run_validation`, `validate_message`, `validate_location_count`, `_min_orte` (Rückfall ohne `--konfig` bzw. ohne Orte-Kontext), CLI-Hilfe |
| `docs/reference/mail_validators.md` | MODIFY | Satz „ohne `--konfig` 3 bleibt bei #2798“ ersetzen |
| `tests/tdd/test_orte_validator_untergrenze_3588.py` | CREATE | rote Tests: Ein-Ort-Mail ohne `--konfig` besteht (CLI + Python-API), `--min-locations 2` gegen Ein-Ort-Mail scheitert weiter, Mehr-Orte-Konfig unverändert |

**Scope/Risk:** ~10 LoC Produktiv, Risiko niedrig. Schwächung bei Mehr-Orte-Mails ohne `--konfig` bewusst (ADR-0107 Nr. 5: Soll kommt aus dem Abo); `--konfig`/`--min-locations` bleiben die scharfen Wege.

**Technical Approach:** Eine Konstante `_MIN_ORTE_STANDARD = 1` und alle Standardwerte darauf. `_min_orte`: `return _MIN_ORTE_STANDARD` statt `3` in den beiden Rückfällen; Deckel `min(3, Kennungen)` bei Konfig ohne auflösbare Namen bleibt (keine Untergrenze, nur Deckel gegen gelöschte Orte).

**Dependencies:** keine Aufrufer mit implizitem Standard außerhalb von Tests; Tests mit explizitem `min_locations=3` bleiben gültig.

**Open Questions:** keine (PO-Entscheidung ADR-0107 Nr. 5, #2798).
