---
spec_file: docs/specs/modules/fix_3631_ampel_satz_ampelwort.md
spec_sha256: afe01469b0aae39c0702e863e4562d4d955f8d82918a93d6d03025783d9ffa77
spec_frozen_sha256: 100abee9a2b257cc6443891af3ce28aab8f0adaf2cdd41360095786079bab026
---

# PO-Briefing: fix-3631-ampel-satz-richtung

- **Spec:** docs/specs/modules/fix_3631_ampel_satz_ampelwort.md
- **Issue:** #3631
- **Erstellt:** 2026-12-03

## Was gebaut wird

Abweichungs-Alarme sagen bei Ampelwechseln „verschärft“ beziehungsweise „entspannt“ statt „gestiegen“, auch wenn der Wert gefallen ist.

## Definition of Done

Eine echte Staging-Mail zum Tagestief zeigt „verschärft“ bzw. „entspannt“, in Deutsch und Englisch, in Mail und Telegram, und die Mailprüfung besteht.

## Wie geprüft wird

Tests rendern Tagestief, Sicht und Böen über echte Kanal-Ausgänge in beiden Sprachen; sie belegen nicht das Minuszeichen-Problem.

## Kritische Anmerkungen

- Minuszeichen-Nebenbefund aus dem Ticket bleibt ungelöst, verschoben auf #3744.
- SMS, Premium-SMS und Telegram-Kurzform zeigen weiter nur das Kürzel ohne Wort, also nicht wortgleich.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
