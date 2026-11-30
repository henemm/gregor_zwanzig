---
spec_file: docs/specs/modules/feat_3260_s2b1_trip_mail_nachholen.md
spec_sha256: 60f7f44b928614189b26952624552566b70e0f35f91a89fc54ed692083892894
spec_frozen_sha256: 6f39ea0758d27b8a485e9c4c9e68999c689229e1a1bb31cee99767c1d4a34666
---

# PO-Briefing: feat-3260-s2b-mail-nachholen

- **Spec:** docs/specs/modules/feat_3260_s2b1_trip_mail_nachholen.md
- **Issue:** #3260
- **Erstellt:** 2026-11-30

## Was gebaut wird

Scheitert beim Trip-Briefing nur die E-Mail, wird sie später allein nachgeschickt, mit Nachgeliefert-Hinweis.

## Definition of Done

Fällt die Mail aus, während Telegram oder SMS zustellen, kommt später genau eine Nachhol-Mail, ohne dass andere Kanäle erneut senden.

## Wie geprüft wird

Automatische Tests mit echten Versandnähten belegen Nachholen, Nicht-Doppeln und Nutzertrennung; auf Staging wird nur der Normalfall geprüft, nicht der Mail-Ausfall.

## Kritische Anmerkungen

- Orts-Vergleich fehlt in dieser Scheibe; Nachholen dort folgt direkt danach (Schnitt des Tech Leads), bis dahin ungleich zum Trip.
- Der Staging-Nachweis deckt nur den Normalfall; der neue Nachholweg ist allein durch automatische Tests belegt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
