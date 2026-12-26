---
entity_id: authentication_results
type: module
created: 2026-12-26
updated: 2026-12-26
status: approved
supersedes: []
version: "1.0"
tags: [mail, inbound, validator, security, issue-4016, issue-2961, issue-2252]
---

# Modul: utils.authentication_results (RFC-8601-Auswertung)

## Freigabe

Freigegeben über die Fast-Spec `docs/specs/fast/validator-soll-konfig-mailtrust-4016.md`
(Issue #4016, Soll Nr. 3, AC-5). Dieses Dokument benennt nur die verschobenen
Entitäten; es entscheidet nichts Neues.

## Purpose

Neutrales Modul für die Auswertung des `Authentication-Results`-Kopfs
(RFC 8601). Der Produktions-Eingang (`services.inbound_email_reader`) und die
Mail-Validatoren (`.claude/hooks/_mail_trust.py`) nutzen dieselbe Auswertung –
eine Kopie, ein Parser (Entscheidung #2961). Der Code zieht mit #4016
unverändert aus `services.inbound_email_reader` hierher, damit die Validatoren
kein `services.*` mehr importieren (Ratsche ADR-0127, Fund-Art VALIDATOR_IMPORT).

## Source

- **File:** `src/utils/authentication_results.py` (Vorbild `src/utils/mail_tls.py`)
- **Identifier:**
  - Klasse `AuthResultSegment` (ein Ergebnis-Segment: method, result, props)
  - `_tokenize_auth_results` (Zustandsautomat, Quotes/Kommentare, #2252)
  - `_segment_from_words`, `_has_duplicate_property` (F002, fail-closed)
  - `parse_authentication_results_segments` (authserv-id und Segmente oder `None`)
  - `parse_authentication_results` (dünner Wrapper method -> result)
  - `_norm_domain`, `_domain_aligned`, `_alignment_accepts` (Annahmeregel V3)

## Estimated Scope

- **LoC:** ~150 verschoben, +12 Import in `inbound_email_reader`
- **Files:** 2 (neu `src/utils/authentication_results.py`, geändert `src/services/inbound_email_reader.py`); `_mail_trust.py` folgt mit Teil B
- **Effort:** low

## Dependencies

| Entity | Type | Purpose |
|--------|------|---------|
| `services.inbound_email_reader` | Verbraucher | importiert alle bisherigen Namen zurück (bleiben dort erreichbar) |
| `.claude/hooks/_mail_trust.py` | Verbraucher | Absender-Vertrauen der Mail-Validatoren |

## Implementation Details

Reiner Umzug ohne Verhaltensänderung: gleiche Funktionen, gleiche Signaturen,
gleiche Fehlerfälle (Parse-Fehler -> `None`, doppelte Property -> `None`).
Kein Metrik-Wissen, keine I/O.

## Expected Behavior

- **Input:** Wert eines `Authentication-Results`-Kopfs, From-Domain
- **Output:** `(authserv-id, [AuthResultSegment, ...])` bzw. `None`; Annahme ja/nein nach V3
- **Side effects:** keine

## Acceptance Criteria

- **AC-1:** Given die bestehenden Tests der Echtheitsprüfung (Parser, Absender-Authentisierung des Eingangs, Absender-Vertrauen der Prüfer) / When sie nach dem Umzug laufen / Then sind sie unverändert grün.
  - Test: `tests/tdd/test_authentication_results_parsing.py`, `tests/tdd/test_inbound_email_sender_authentication.py`, `tests/tdd/test_mail_validator_absender_vertrauen.py`
- **AC-2:** Given Produktions-Eingang und Prüfer / When sie einen Kopf auswerten / Then nutzen beide dasselbe Modul `utils.authentication_results` (Annahme und Ablehnung bitgleich).
  - Test: Ratsche `tests/unit/test_ein_katalog_eine_verarbeitung_ratsche.py` (kein VALIDATOR_IMPORT in `_mail_trust.py`) und die Tests aus AC-1

## Known Limitations

- Die Namen mit Unterstrich bleiben aus Kompatibilität in `services.inbound_email_reader` erreichbar.

## Architektur-Entscheidung (ADR)

- **ADR-Nr.:** ADR-0127 (Nachtrag #4016)
- **Rationale:** Validatoren importieren kein `services.*`; ein neutrales Modul hält eine einzige Auswertung.

## Changelog

- 2026-12-26: Angelegt mit #4016 (Umzug aus `services.inbound_email_reader`)
