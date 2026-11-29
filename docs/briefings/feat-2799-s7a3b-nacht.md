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
