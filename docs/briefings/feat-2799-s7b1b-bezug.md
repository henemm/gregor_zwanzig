---
spec_file: docs/specs/modules/feat_2799_s7b1b_bezug.md
spec_sha256: cde919e84e1aefd2dde034448b701335af9a62c8fd309b726207a8e3e6ab0067
spec_frozen_sha256: 4482b8c0fd1c5a4b70366b93be5c861786484904eceb78cf646cf05871cfdbd9
---

# PO-Briefing: feat-2799-s7b1b-bezug

- **Spec:** docs/specs/modules/feat_2799_s7b1b_bezug.md
- **Issue:** #2799
- **Erstellt:** 2026-12-01

## Was gebaut wird

Trip-Mails übernehmen die höhenbezogene Ampel nun auch in Klartext und Kompakt-Version; für Nutzer ändert sich noch nichts.

## Definition of Done

Alle Trip-Mails, Telegram und SMS sehen weiterhin exakt gleich aus, und alle Prüfungen sowie der Staging-Lauf sind grün.

## Wie geprüft wird

Tests belegen, dass Klartext und Kompakt die Höhengrenzen anwenden und bisherige Ausgaben unverändert bleiben; Orte-Mails sind nicht Teil davon.

## Kritische Anmerkungen

- Orte-Mails folgen erst im Folge-Teil S7b1c; bis dahin nutzen sie die alte Ampel, heute ohne Wirkung.
- Sichtbarer Nutzen entsteht erst mit der späteren Aktivierung der Nullgrad- und Schneefallgrenze (S7b2).

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
