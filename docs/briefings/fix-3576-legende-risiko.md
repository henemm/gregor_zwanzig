---
spec_file: docs/specs/modules/fix_3576_legende_risiko.md
spec_sha256: ea6cdd797a545eef6f9127340b0269fc24fb525f22189e3b3a2d38493ce5203b
spec_frozen_sha256: a19503680c86e781e78436b6e268aad18b261ebd64cca51b77a5f387ec75a3ca
---

# PO-Briefing: fix-3576-legende-risiko

- **Spec:** docs/specs/modules/fix_3576_legende_risiko.md
- **Issue:** #3576
- **Erstellt:** 2026-11-29

## Was gebaut wird

Deutsche HTML-Mails zeigen über der Farblegende „Risiko“ statt des englischen „Risk“, bei Trip-Briefing und Ortsvergleich.

## Definition of Done

Deutsche Mails zeigen „Risiko“ in der Legende, englische bleiben unverändert, und der Deutsch-Versand auf Staging sowie der Produktiv-Selbsttest laufen fehlerfrei.

## Wie geprüft wird

Tests rendern beide Mail-Arten auf Deutsch und Englisch und prüfen die Legende; SMS, Telegram und Klartext müssen unverändert bleiben.

## Kritische Anmerkungen

- Rund 22 deutsche Referenz-Mails ändern sich; vor ihrer Freigabe zeigt man dir eine Vorher/Nachher-Vorschau.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
