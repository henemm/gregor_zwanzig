---
spec_file: docs/specs/fast/fix-3708-deviation-pruefaufruf.md
spec_sha256: 744d1109b1d0d4f0e3a7d2538733e8b0f49cbeba0b72a4bf64d9bfa138d5eed0
spec_frozen_sha256: 196e1ab5f1c3cf7976079179a7dd91d4357bf7e68e3ac55172016554c582830e
---

# PO-Briefing: fix-3708-deviation-pruefaufruf

- **Spec:** docs/specs/fast/fix-3708-deviation-pruefaufruf.md
- **Issue:** #3708
- **Erstellt:** 2026-12-02

## Was gebaut wird

Die Testmail-Abnahme für Abweichungs-Alarme druckt je Fall einen eindeutigen Prüfaufruf, der genau die eigene Mail trifft.

## Definition of Done

Alle vier gedruckten Prüfaufrufe enden auf Staging mit Exit 0, und die Abnahme-Anleitung nennt dieselben fallgenauen Filter.

## Wie geprüft wird

Ein Test mit echt gerenderten Mails (Deutsch und Englisch) belegt, dass jeder Aufruf genau seine Mail trifft; die Anleitung wird nur gelesen.

## Kritische Anmerkungen

- Die Änderung der Abnahme-Anleitung (AC-3) hat keinen automatischen Test, nur Sichtprüfung.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
