---
spec_file: docs/specs/fast/fix-4022-top-ort-letzter-versand.md
spec_sha256: 667e3ec130ae95df237b39ff0251f92b4162ac00151e59b99178aac33853cb2b
spec_frozen_sha256: c20d60a922fedf9c32c3254a8e365341d6bcbd0a0ca5e8e21f8647c94108a6b5
---

# PO-Briefing: fix-4022-top-ort-letzter-versand

- **Spec:** docs/specs/fast/fix-4022-top-ort-letzter-versand.md
- **Issue:** #4022
- **Erstellt:** 2026-12-26

## Was gebaut wird

Ein ungenutztes gespeichertes Feld der Orte-Abos wird nicht mehr geschrieben und aus allen bestehenden Abos mit Sicherung entfernt.

## Definition of Done

Neue Versände speichern das Feld nicht mehr, Testumgebung und Live sind mit Sicherung bereinigt, die Nachzählung meldet nichts übrig, Zahlen stehen im Issue.

## Wie geprüft wird

Tests belegen Versand, Bereinigung mit zwei Nutzern, Server-Verhalten und unveränderte Kanal-Ausgaben; die Bereinigung auf Testumgebung und Live wird per Nachzählung belegt.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
