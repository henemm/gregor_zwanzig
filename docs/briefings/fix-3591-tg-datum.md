---
spec_file: docs/specs/fast/fix-3591-tg-datum.md
spec_sha256: 71196e7da346e5ee9dccf25e36d03ed83fd37be9e207ac34bf524a758937b7a5
spec_frozen_sha256: 387419f00aa6576214cf939279dcb5a3ec0583edcdefd77ebf53628269944561
---

# PO-Briefing: fix-3591-tg-datum

- **Spec:** docs/specs/fast/fix-3591-tg-datum.md
- **Issue:** #3591
- **Erstellt:** 2026-12-01

## Was gebaut wird

Die englische Telegram-Trip-Nachricht zeigt das Datum im Kopf wie die Orte-Nachricht, nämlich als "29 Oct 2026".

## Definition of Done

Englischer Trip-Kopf lautet "Morning 29 Oct 2026", der deutsche bleibt "Morgen 29.10.2026", und das Datum richtet sich weiter nach der Ortszeit.

## Wie geprüft wird

Tests erzeugen die echte Nachricht auf Englisch und Deutsch, auch kurz vor Mitternacht; andere Kanäle werden nicht geprüft.

## Kritische Anmerkungen

- Warnzeile "Thu 29 Oct" bleibt bewusst unverändert, obwohl das Issue sie als dritte Schreibweise zählt; Tech-Lead-Formatentscheidung, vom PO delegiert.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
