---
spec_file: docs/specs/modules/feat_3653_sms_eingang_oeffentlich.md
spec_sha256: e70da6da4bea11f409da522ba4c6088ed43379b871ccc6f740b63788932e72b2
spec_frozen_sha256: 5bddf08e7cbea1a4e5be5f4c06211682f3d06c76128aa5098d0e9efd0be7aa1e
---

# PO-Briefing: feat-3653-sms-eingang-doku

- **Spec:** docs/specs/modules/feat_3653_sms_eingang_oeffentlich.md
- **Issue:** #3653
- **Erstellt:** 2026-12-01

## Was gebaut wird

Website, Konto-Seite und Dokumentation nennen den SMS-Befehlseingang und das Tageskontingent für SMS-Antworten (0/10/15) korrekt.

## Definition of Done

Funktionen-Seite und Startseite (Deutsch/Englisch) und Konto eines Standard-Prüfkontos zeigen auf Staging die neuen Zeilen und Texte; Prod-Selftest läuft fehlerfrei.

## Wie geprüft wird

Automatische Tests prüfen Texte, Zahlen gegen die echten Tarifgrenzen und Nutzertrennung; das Aussehen im Browser prüft nur die Staging-Abnahme.

## Kritische Anmerkungen

- Zusatz zum Ticket: Auch die Startseite und zwei weitere Doku-Dateien werden angepasst; sachlich folgerichtig, ohne Entscheidungsbedarf.
- Free-Nutzer sehen die neue Konto-Zeile bewusst nicht, da sie kein SMS-Kontingent haben.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
