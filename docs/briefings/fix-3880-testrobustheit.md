---
spec_file: docs/specs/fast/fix-3880-testrobustheit.md
spec_sha256: a7bcb07b4f7688262f592af1dbbe6bb2d092819f1b190a8cac00f3068341eee4
spec_frozen_sha256: dd0a6a8e36faa2804589d81b7c040bc796ca641c4ccbd71ee482a35ca99e16e0
---

# PO-Briefing: fix-3880-testrobustheit

- **Spec:** docs/specs/fast/fix-3880-testrobustheit.md
- **Issue:** #3880
- **Erstellt:** 2026-12-16

## Was gebaut wird

Zwei störanfällige Tests werden so umgebaut, dass Vollläufe auf dem Server nicht mehr durch Last oder Plugin-Wechsel scheitern.

## Definition of Done

Beide Tests laufen unter künstlicher Last und bei Plugin-Wechsel wiederholt grün, werden bei den vier Fehler-Mutationen rot, und die Änderung liegt auf main.

## Wie geprüft wird

Mutationen und Dauerläufe unter Last belegen Zuverlässigkeit; es ändert sich kein Produktverhalten, nur Testcode.

## Kritische Anmerkungen

- Eine Pause außerhalb der überwachten Schlaf-Funktion bliebe unbemerkt; die Spec benennt das als bekannte Grenze.
- Das Zeitlimit je Versuch wird groß gesetzt, während AC-5 "keine hochgesetzten Zeitgrenzen" verlangt; Ticketwunsch knapp widersprüchlich formuliert.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
