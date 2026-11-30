---
entity_id: feat_3354_compact_orte_mailpruefung
type: module
created: 2026-11-30
updated: 2026-11-30
status: approved
version: "1.0"
tags: [e2e-verify, orte, compact, mailpruefung]
---

# Compact-Format in der Staging-Mailpruefung des Orts-Vergleichs

## Approval

- [x] Approved (Auftrag PO-Vorhaben #3047 / Epic #3090, Issue #3354)

## Purpose

`staging_mail_pruefen.py --format compact` setzt bisher nur beim Trip das Format. Beim Orts-Vergleich
soll das Preset `display_config.email_format=compact` tragen und der Validator das Format gegen das
Soll aus `--konfig` pruefen.

## Source

- **File:** `.claude/tools/staging_mail_pruefen.py`
- **Identifier:** `baue_preset`, `_bereite_compare`, `_fahre_pfad`
- Doku: `.claude/commands/e2e-verify.md` (Abschnitt `compact`)

## Estimated Scope

- **LoC:** ~30
- **Files:** 3 (+ Tests)
- **Effort:** low

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `email_spec_validator.py` | Validator | liest `display_config.email_format` aus `--konfig` (#3059) |

## Implementation Details

- `baue_preset(tag, ids, email_format)` legt bei `compact` `display_config={"email_format":"compact"}` an.
- `--typ compare --format compact` schaltet `--konfig` (samt `--orte`) fuer den Compare-Pfad ein.
- Trip-Pfad und `--format full` bleiben unveraendert. Mandantentrennung unveraendert (Wegwerf-Nutzer je Lauf).
- Kanaele: nur E-Mail betroffen (Pruefwerkzeug).

## Acceptance Criteria

- **AC-1:** Given ein Lauf `compare` mit Format compact, When das Preset angelegt wird, Then traegt der POST-Body `display_config.email_format` gleich `compact`; bei Format full fehlt `display_config`.
- **AC-2:** Given ein Lauf `compare` mit Format compact ohne `--konfig`, When der Validator aufgerufen wird, Then erhaelt er `--konfig` und `--orte`, und die Konfig-Datei traegt `display_config.email_format=compact`.
- **AC-3:** Given die vom Werkzeug erzeugte Konfiguration, When eine ausfuehrliche Mail geprueft wird, Then scheitert der echte Validator mit Exit 1 (`SOLL: Format 'full' statt 'compact'`); bei einer kompakten Mail ist er gruen (Exit 0).
- **AC-4:** Given `--format full` oder der Trip-Pfad, When gelaufen wird, Then bleibt das Verhalten unveraendert (kein `--konfig` ohne den Schalter).
