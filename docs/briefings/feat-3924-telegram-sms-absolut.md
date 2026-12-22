---
spec_file: docs/specs/fast/feat-3924-telegram-sms-absolut.md
spec_sha256: e14665f4635cb2779ccacafb47a24a1b3bc9b10b333fdaaaf1c434340fb78dbe
spec_frozen_sha256: 9411387c6ae2e4a4b684fd65f2ad2b9422c658f0858cd971736b4794f290ed8f
---

# PO-Briefing: feat-3924-telegram-sms-absolut

- **Spec:** docs/specs/fast/feat-3924-telegram-sms-absolut.md
- **Issue:** #3924
- **Erstellt:** 2026-12-22

## Was gebaut wird

SMS, Premium-SMS und Telegram nennen Nullgrad- und Schneefallgrenze künftig in Metern über Meer.

## Definition of Done

Mit probeweise eingeschalteter Neuerung nennen alle drei Kanäle dieselben Höhen; ohne sie bleiben heutige Nachrichten unverändert.

## Wie geprüft wird

Automatische Tests prüfen beide Zustände; auf dem Testsystem wird nur bestätigt, dass SMS und Telegram heute unverändert bleiben.

## Kritische Anmerkungen

- Nach dem späteren Einschalten zeigt Telegram bei der Nullgradgrenze den Tagestiefstwert statt Mittelwert, wie die SMS.
- Auch die SMS des Ortsvergleichs wird mit umgestellt, obwohl das Ticket nur Trips nennt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
