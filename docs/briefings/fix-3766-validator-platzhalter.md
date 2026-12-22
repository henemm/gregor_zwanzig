---
spec_file: docs/specs/fast/fix-3766-validator-platzhalter.md
spec_sha256: 4cb0f9e86d1e3af03a872e26a21b2a05072049dca8a2f36fd3c79afb4c5ffffe
spec_frozen_sha256: 0eccf88ae5811405bedc6cedaebd521418a7278b405533631368c9c2c0852263
---

# PO-Briefing: fix-3766-validator-platzhalter

- **Spec:** docs/specs/fast/fix-3766-validator-platzhalter.md
- **Issue:** #3766
- **Erstellt:** 2026-12-04

## Was gebaut wird

Die Prüfung der Ortsvergleichs-Mail meldet keine überflüssigen Platzhalter-Warnungen mehr, und ein irreführender Testname wird korrigiert.

## Definition of Done

Die Prüfung läuft ohne Platzhalter-Warnungen, liefert dieselben Ergebnisse wie vorher, und der Test trägt einen ehrlichen Namen.

## Wie geprüft wird

Ein neuer Test weist Warnungsfreiheit und unveränderte Werte in Deutsch und Englisch nach; Nutzersicht und Mailinhalt sind nicht betroffen.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
