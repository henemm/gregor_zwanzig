---
spec_file: docs/specs/modules/fix_3515_gewitter_roh_ampelpunkt.md
spec_sha256: c4f6c6c3641f6ac2f72960ff8a92d085fb783b092e709309a9b8eb7bea78859f
spec_frozen_sha256: 37c113a3fb61e6a7fba8c1955070adc91e1366880ae233ec59a63ee5b5101cc3
---

# PO-Briefing: fix-3515-gewitter-roh-ampel

- **Spec:** docs/specs/modules/fix_3515_gewitter_roh_ampelpunkt.md
- **Issue:** #3515
- **Erstellt:** 2026-11-30

## Was gebaut wird

Gewitter erscheint in der HTML-Mail auch bei Roh als Ampelpunkt, in Trip- und Orts-Vergleichstabellen, nicht mehr als Stufenwort.

## Definition of Done

In Roh und Einfach zeigt die HTML-Mail identische Gewitter-Ampelpunkte, Textkanäle behalten das Stufenwort, und beide Prüf-Ausnahmen sind entfallen.

## Wie geprüft wird

Tests rendern echte Mails für Trip, Orts-Vergleich und zwei Nutzer; die Optik auf Staging wird erst nach dem Bau manuell abgenommen.

## Kritische Anmerkungen

- In der Roh-HTML-Zelle entfallen Zusatztexte "CAPE, Blitzdichte" und "Hagel: ja"; Hagel bleibt nur als Doppelring sichtbar.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
