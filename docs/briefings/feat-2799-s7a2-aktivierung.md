---
spec_file: docs/specs/modules/feat_2799_s7a2_ampel_aktivierung.md
spec_sha256: f9e84c0bfb8e9628fc0da13115ec56c9cbef37ff896e5502fc1638540a1eb807
spec_frozen_sha256: ffb20ab6c26cc7e336e7579eab82676deecbc6e8083174a765b25ddecae0dd1c
---

# PO-Briefing: feat-2799-s7a2-aktivierung

- **Spec:** docs/specs/modules/feat_2799_s7a2_ampel_aktivierung.md
- **Issue:** #2799
- **Erstellt:** 2026-11-28

## Was gebaut wird

Bewölkung, tiefe Wolken, Taupunkt und Sonnenstunden werden in E-Mail, Telegram, SMS und Premium-SMS nach Ampelgrenzen gefärbt.

## Definition of Done

In allen vier Kanälen zeigen die vier Werte dieselbe Ampelfarbe, Sonnenstunden nur als Tageswert, und es entsteht kein Alarm.

## Wie geprüft wird

Automatische Tests über die echten Ausgaben aller Kanäle, Zwei-Nutzer-Test und Alarm-Lauf; Staging-Mail wird zusätzlich geprüft, Lesbarkeit durch Menschen nicht.

## Kritische Anmerkungen

- Sichtbare SMS-Änderung (#2799): Taupunkt und Sonnenstunden zeigen unter Gelb nur „-“ statt Wert, etwa „SU:-“ statt „SU:8“.
- Bewölkung und tiefe Wolken behalten die bisherige Kurzform; Zeitangabe nennt nun die erste gelbe Stunde.
- Der 3-Tage-Ausblick färbt die vier Tageswerte ebenfalls mit, ohne dass dies verlangt war.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
