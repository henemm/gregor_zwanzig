---
spec_file: docs/specs/modules/katalog_spalten_gewitter_4093.md
spec_sha256: 8c2f6c6c2b6ab874bf85bc9041743aab287d6de5e01081f0e78d0a7d1f51c55c
spec_frozen_sha256: 4583cc37ec7b1ccf342a931a048427b41c47e7da166d985c48eae9064f5c5bc7
---

# PO-Briefing: spalten-gewitter-katalog-4093

- **Spec:** docs/specs/modules/katalog_spalten_gewitter_4093.md
- **Issue:** #4093
- **Erstellt:** 2026-12-27

## Was gebaut wird

Zehn fest eingebaute Metrik-Listen und Gewitter-Sonderfälle der Mails werden aus dem Katalog abgeleitet, ohne sichtbare Änderung.

## Definition of Done

Mails, SMS und Telegram sehen unverändert aus, der Scan meldet in den fünf Dateien null Funde und die Ausnahmeliste ist kleiner.

## Wie geprüft wird

Handgeführte Vergleichstabellen und bestehende Mail-Tests belegen identische Ausgabe; ob echt zugestellte Mails stimmen, zeigt erst die Prüfung auf Staging nach Deploy.

## Kritische Anmerkungen

- Sieben statt vier bis fünf Dateien; Aufteilung nur, falls das Zeilenlimit reißt.
- AC-6 (Staging-Validatoren) ist erst nach Deploy prüfbar, nicht vor dem Merge.
- Keine Abweichung vom Ticket gefunden; kein Wegfall sichtbarer Inhalte.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
