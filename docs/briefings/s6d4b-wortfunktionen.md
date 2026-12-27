---
spec_file: docs/specs/fast/s6d4b-wortfunktionen.md
spec_sha256: 809e98a0baf7788836c01314e5b9ef99f97b81e05d13462e84ac6328aea1cc57
spec_frozen_sha256: 856924aa029f6af3d0bf82c21add17c53a9d83f57f722e182fd979f972a535c8
---

# PO-Briefing: s6d4b-wortfunktionen

- **Spec:** docs/specs/fast/s6d4b-wortfunktionen.md
- **Issue:** #4077
- **Erstellt:** 2026-12-27

## Was gebaut wird

Wetterwörter und Wettersymbole kommen nur noch aus einer zentralen Stelle, die Texte in Mail, SMS und Telegram bleiben gleich.

## Definition of Done

Ratsche und Tests sind grün, die Staging-Mail sieht unverändert aus, die Änderung ist in Produktion und Issue #4077 geschlossen.

## Wie geprüft wird

Alte und neue Ausgaben werden an allen Bandgrenzen verglichen, zusätzlich Mail-Tests und Staging-Mail; SMS und Telegram haben keinen eigenen Test.

## Kritische Anmerkungen

- SMS und Telegram sind als „unverändert“ zugesagt, aber nur indirekt über den gemeinsamen Vergleich abgesichert, nicht durch eigene Tests.
- Die Zahl „17“ passt nicht sichtbar zu zehn Funktionen plus vier Aufrufen; die Zählweise der Ratsche ist ungeklärt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
