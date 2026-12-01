---
spec_file: docs/specs/modules/feat_2799_s7b1a_bezug.md
spec_sha256: bf5bdc9016458e201aa638f3e004920ff9bbaf4c92cbe0e85cf82342be44260d
spec_frozen_sha256: 6359ceee96b4fe6f55580dbabf98e43ec4f5306be934b46cad1032321c4a3eaa
---

# PO-Briefing: feat-2799-s7b1-bezug

- **Spec:** docs/specs/modules/feat_2799_s7b1a_bezug.md
- **Issue:** #2799
- **Erstellt:** 2026-12-01

## Was gebaut wird

Intern wird die Bezugshöhe berechnet und im Trip-Briefing durchgereicht; für Nutzer ändert sich noch nichts sichtbar.

## Definition of Done

Alle Ausgaben in E-Mail, Telegram, SMS und Premium-SMS bleiben identisch zu vorher, und alle Tests sind grün.

## Wie geprüft wird

Tests belegen Umrechnung, Durchreichung und unveränderte Ausgaben; die Wirkung auf Ampelfarben wird erst bei der späteren Aktivierung prüfbar.

## Kritische Anmerkungen

- Orte sowie Klartext- und Kompakt-Mail folgen erst im Teil S7b1b; die Aufteilung ist durch den PO-Auftrag gedeckt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
