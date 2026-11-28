---
spec_file: docs/specs/modules/feat_2799_s7a2_ampel_aktivierung.md
spec_sha256: 0771fd57e8b5d9047de419cc7643eea945b7abc696759b38d13f4ae08299c6df
spec_frozen_sha256: d6b7a5959f25597cdeba2e2e2fc5c29d1b1b7dbf84bf1c2212b5b3f243c3c2b1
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

- Sichtbare SMS-Änderung: Taupunkt und Sonnenstunden zeigen unter Gelb nur „-“ statt Wert, etwa „SU:-“ statt „SU:8“.
- Der 3-Tage-Ausblick färbt die vier Tageswerte ebenfalls mit, ohne dass dies verlangt war.
- Mail-Prüfer führt seine Spalten handgepflegt statt abgeleitet; ein Test fängt Abweichungen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
