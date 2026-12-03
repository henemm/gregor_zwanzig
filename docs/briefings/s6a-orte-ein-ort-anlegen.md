---
spec_file: docs/specs/modules/feat_3587_orte_ein_ort_anlegen.md
spec_sha256: facc3d8e707f0de1e2f0d535f971620ad275b9428d98d47afedeb943cd425b21
spec_frozen_sha256: 8207487440f3d04d85b177bca1ed53b2cf51bd65c146a572eb4fe569f872fdbd
---

# PO-Briefing: s6a-orte-ein-ort-anlegen

- **Spec:** docs/specs/modules/feat_3587_orte_ein_ort_anlegen.md
- **Issue:** #3587
- **Erstellt:** 2026-11-30

## Was gebaut wird

Orte-Abos lassen sich mit nur einem Ort anlegen, und die Anzeige sagt „1 Ort“ statt „1 Orte“.

## Definition of Done

Mit einem gewählten Ort sind Weiter, Wetter, Zustellung und Aktivieren frei; Status-Zeile und Startseite zeigen „1 Ort“.

## Wie geprüft wird

Automatische Oberflächentests belegen alle sechs Kriterien auf Deutsch und Englisch, auch Handy-Breite und die Anlage-Anfrage mit einem Ort; Staging-Abnahme folgt separat.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
