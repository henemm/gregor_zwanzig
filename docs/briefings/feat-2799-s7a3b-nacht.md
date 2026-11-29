---
spec_file: docs/specs/modules/feat_2799_s7a3b_nacht.md
spec_sha256: 0e0ed6e0c9a9da1504178978c2673e95e0abe4b581f23ce9dbf5e937e2b95cae
spec_frozen_sha256: bf2e4ff3dd2f5f81139230350ac64bcb5b6167bde1261e6f91e5c8a6a1d62ab9
---

# PO-Briefing: feat-2799-s7a3b-nacht

- **Spec:** docs/specs/modules/feat_2799_s7a3b_nacht.md
- **Issue:** #2799
- **Erstellt:** 2026-11-29

## Was gebaut wird

Die Abend-Mail zeigt im Tagesüberblick ein Kästchen „Nacht −3°“, das nach der Ampel der Vorlage eingefärbt ist.

## Definition of Done

Eine echte Abend-Mail zeigt das Nacht-Kästchen in Deutsch und Englisch in der richtigen Farbe, die SMS nennt den Nachtwert immer mit Zahl.

## Wie geprüft wird

Automatische Tests prüfen Farben, Sprachen, SMS und zwei Nutzer; sie beweisen nicht, dass SMS und Telegram etwas einfärben, denn das geht dort nicht.

## Kritische Anmerkungen

- Im Morgen-Briefing erscheint das Nacht-Kästchen bewusst nicht; das haben Sie nicht entschieden.
- SMS, Premium-SMS und Telegram zeigen keine Ampel-Hervorhebung des Nachtwerts, nur die Zahl.

## Freigabe-Frage

Soll das Nacht-Kästchen nur im Abend-Briefing erscheinen und im Morgen-Briefing fehlen?

## Ampel

Ampel: rot
