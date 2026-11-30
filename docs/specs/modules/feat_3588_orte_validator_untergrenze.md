---
entity_id: feat_3588_orte_validator_untergrenze
type: feature
created: 2026-11-30
updated: 2026-11-30
status: draft
version: "1.0"
workflow: s6b-validator-untergrenze
tags: [validator, mail, orte, ein-ort, epic-2791, s6]
---

# Orte-Mail-Validator ohne Untergrenze 3 (S6b, #3588)

## Approval

- [ ] Approved

Freigabe-Grundlage: PO-Entscheidung ADR-0107 Nr. 5 („Der Mail-Validator des Pfads prüft die Ortszahl gegen die Ortszahl des Abos (≥1), nicht gegen eine feste Untergrenze von 3“) und PO-Notiz in #2798 („Der Validator verlangt heute ≥3 Orte und muss angepasst werden“).

## Purpose

Ein Orte-Abo darf genau einen Ort haben (ADR-0107 Nr. 1). Der Orte-Mail-Validator `email_spec_validator.py` lässt eine echte Ein-Ort-Mail aber nur mit `--konfig` oder `--min-locations 1` bestehen; ohne beides verlangt er weiter mindestens drei Orte. Die feste Untergrenze 3 entfällt: ohne Angabe genügt ein Ort, mit `--konfig` gilt wie bisher die Ortszahl des Abos.

## Source

- **File:** `.claude/hooks/email_spec_validator.py`
- **Identifier:** `run_validation`, `validate_message`, `validate_location_count`, `_min_orte`, CLI `--min-locations`

> **Schicht-Hinweis:** Reines Tooling (`.claude/hooks/`, `docs/`) plus Tests unter `tests/tdd/`. Keine Änderung an Go-API, Frontend oder Python-Core.

> **Querschnitts-Prüfpunkte:**
> - **Trip/Orte-Teilung:** betrifft nur den Orte-Validator; kein neues Bauteil.
> - **Mandantentrennung:** keine Nutzerdaten bewegt; der Validator liest nur eine zugestellte Mail.
> - **Kanäle:** nur E-Mail-Prüfung; Telegram, SMS und Premium-SMS sind für einen Ort bereits durch #3122 (AC-36) gedeckt.
> - **DE/EN:** keine neuen Nutzertexte; die Fehlermeldung des Validators ist Werkzeugausgabe.

## Estimated Scope

- **LoC:** ca. +10/-6 Code, +90 Tests, +5 Doku
- **Files:** 2 MODIFY, 1 CREATE
- **Effort:** small

## Scope

Nur der Standardwert der Mindest-Ortszahl. Die Ableitung aus `--konfig` (#3047 F008a) und der Vorrang eines gesetzten `--min-locations` bleiben unverändert.

## Dependencies

| Abhängigkeit | Art | Zweck |
|---|---|---|
| `_soll_aus_konfiguration.soll_aus_daten` | bestehend | Ortszahl aus `--konfig` |
| `tests/fixtures/einstellung_gleich_mail/fallliste_orte.json` (Zustand `ein_ort`) | bestehend | echte Ein-Ort-Mail als Prüfling |

## Implementation Details

1. Modulkonstante `_MIN_ORTE_STANDARD = 1` mit Verweis auf ADR-0107 Nr. 5.
2. `run_validation(min_locations=...)`, `validate_message(min_locations=...)`, `validate_location_count(min_expected=...)`: Standardwert `_MIN_ORTE_STANDARD` statt `3`.
3. `_min_orte`: beide Rückfälle (`konfig is None`, Konfiguration ohne Orte-Kontext) geben `_MIN_ORTE_STANDARD` zurück. Der Deckel `min(3, Kennungen)` bei Orte-Konfiguration ohne auflösbare Namen bleibt (er ist kein Mindestwert, sondern verhindert ein zu hohes Soll bei gelöschten Orten).
4. CLI-Hilfe `--min-locations`: „default: 1 (ADR-0107 Nr. 5) …“.
5. `docs/reference/mail_validators.md`: Satz „Die Untergrenze der Ortszahl (`--min-locations`, ohne `--konfig` 3) bleibt bei #2798.“ ersetzen durch die neue Regel.

## Expected Behavior

- **Input:** zugestellte Orte-Mail (IMAP oder `--eml`), optional `--konfig`, optional `--min-locations N`.
- **Output:** Exit 0 bei einer fehlerfreien Mail mit mindestens einem Ort; mit `--konfig` bzw. `--min-locations` wie bisher deren Zahl.
- **Side effects:** keine.

## Test Plan

### Automated Tests (TDD RED)

Datei `tests/tdd/test_orte_validator_untergrenze_3588.py`, ohne Netz, echte Renderer-Mail aus der Fallliste (Zustand `ein_ort`) bzw. `render_compare_html` mit einem Ort, kein Mock:

- `test_ac1_ein_ort_ohne_konfig_besteht_cli` – CLI `--eml <ein-ort.eml>` ohne `--konfig`/`--min-locations` → Exit 0.
- `test_ac1_ein_ort_ohne_konfig_besteht_api` – `validate_message(msg)` ohne `min_locations` → keine `LOCATIONS:`-Meldung.
- `test_ac2_min_locations_gesetzt_hat_vorrang` – dieselbe Mail mit `--min-locations 2` → Exit 1 mit `LOCATIONS: 1 Locations gefunden, erwartet: mindestens 2`.
- `test_ac3_konfig_mehrere_orte_bleibt_scharf` – `_min_orte(None, konfig_mit_drei_orten)` → 3; `_min_orte(None, None)` → 1.
- `test_ac4_mail_ohne_ort_scheitert` – Mail, aus der die Ortsspalten entfernt sind → `LOCATIONS: 0 …` (Untergrenze 1 wirkt).

## Acceptance Criteria

- **AC-1:** Given eine echt gerenderte Orte-Mail mit genau einem Ort, When `email_spec_validator.py` ohne `--konfig` und ohne `--min-locations` läuft, Then endet er mit Exit 0 und meldet keinen `LOCATIONS:`-Fehler.

- **AC-2:** Given dieselbe Ein-Ort-Mail, When der Validator mit `--min-locations 2` läuft, Then scheitert er mit Exit 1 und der Meldung „1 Locations gefunden, erwartet: mindestens 2“ (ein gesetzter Wert hat weiter Vorrang).

- **AC-3:** Given eine Orte-Konfiguration mit drei auflösbaren Orten, When die Mindest-Ortszahl aus `--konfig` abgeleitet wird, Then ist sie 3; ohne Konfiguration ist sie 1 (keine feste Untergrenze 3 mehr).

- **AC-4:** Given eine Orte-Mail ohne jede Ortsspalte, When der Validator ohne Angaben läuft, Then scheitert er mit einem `LOCATIONS:`-Fehler (mindestens ein Ort bleibt Pflicht).

- **AC-5:** Given die Referenz `docs/reference/mail_validators.md`, When man die Regel zur Ortszahl liest, Then nennt sie den Standard „mindestens 1 Ort“ und die Ableitung aus `--konfig`, und der Verweis „ohne `--konfig` 3 bleibt bei #2798“ ist entfernt.

## Definition of Done

- [ ] AC-1 bis AC-4 durch Tests in `tests/tdd/test_orte_validator_untergrenze_3588.py` belegt, vorher rot
- [ ] Bestehende Validator-Tests (`test_einstellung_gleich_mail_validatoren.py`, `test_compare_validator_mail_selection.py`, `test_issue_1150_compare_validator_hourly.py`) grün
- [ ] Doku AC-5 nachgezogen
- [ ] Adversary VERIFIED mit Mutations-Gegenprobe
- [ ] PR mit 6 CI-Checks grün, gemergt (reines Tooling)

## Changelog

- 2026-11-30: Erstfassung (Cloud-Sitzung, Epic #2791 S6).
