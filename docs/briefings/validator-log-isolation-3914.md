---
spec_file: docs/specs/fast/validator-log-isolation-3914.md
spec_sha256: b65f591dcb8b574e7c7f7df65710afb1c5eea5b0ce0aa7835e3d893634a981f4
spec_frozen_sha256: 2f1e2718d7555fff036c5e05b0b04fb7fe96a860335f101f43a9ed7fb8c00e65
---

# PO-Briefing: validator-log-isolation-3914

- **Spec:** docs/specs/fast/validator-log-isolation-3914.md
- **Issue:** #3914
- **Erstellt:** 2026-12-27

## Was gebaut wird

Testläufe schreiben ihre Validator-Nachweise nur noch in ein temporäres Verzeichnis, nie mehr ins geteilte Protokoll des aktiven Workflows.

## Definition of Done

Der neue Test ist grün, die bestehenden Validator- und Gate-Tests bleiben grün, und das geteilte Protokoll ist nach einem Testlauf unverändert.

## Wie geprüft wird

Ein Test vergleicht den Dateibestand des geteilten Ordners vor und nach dem Schreiben; ein zweiter prüft den Betriebs-Standardpfad, jedoch nur für einen der sechs Validatoren.

## Kritische Anmerkungen

- Der Betriebs-Standardpfad (AC-2) wird nur an einem Validator getestet, die fünf anderen sind nicht einzeln abgesichert.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
