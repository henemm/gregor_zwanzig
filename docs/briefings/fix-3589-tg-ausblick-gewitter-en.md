---
spec_file: docs/specs/modules/i18n_tg_ausblick_gewitter_3589.md
spec_sha256: 25379114aaffbcce0722296bf3b7d45a0e8bf6d06c372215e177e6aea6e30f57
spec_frozen_sha256: 175822e7910f07e040e57fa46e818387daa4fa0d0f49fe8e747835410bb368e2
---

# PO-Briefing: fix-3589-tg-ausblick-gewitter-en

- **Spec:** docs/specs/modules/i18n_tg_ausblick_gewitter_3589.md
- **Issue:** #3589
- **Erstellt:** 2026-11-30

## Was gebaut wird

Englische Telegram-Nachrichten zeigen im 3-Tages-Ausblick das Gewitter auf Englisch („medium", „Lightning density") statt auf Deutsch.

## Definition of Done

Die englische Orte-Nachricht zeigt im Ausblick „⚡medium@13 · CAPE, Lightning density", deutsche Nachrichten und SMS bleiben unverändert, und der Fix ist auf Produktion.

## Wie geprüft wird

Tests rendern echte Orte- und Trip-Nachrichten auf Englisch und Deutsch; die Staging-Prüfung mit englischem Konto ist nicht automatisiert.

## Kritische Anmerkungen

- Zusatz: Auch die Trip-Telegram-Nachricht wird englisch, obwohl das Issue nur Orte nennt; gleicher Code, ADR-0104-konform.
- Orte-Mail ist geprüft und nicht betroffen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
