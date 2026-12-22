---
spec_file: docs/specs/fast/feat-3925-orte-absolut.md
spec_sha256: fcab29b9a225e3f01bb7498f802682d587082c3c25a30ec46deacf16579e588b
spec_frozen_sha256: 575a0eb5a5990be888b98e2230c018ad6230ffdbb3e72047da45adab0a48bf92
---

# PO-Briefing: feat-3925-orte-absolut

- **Spec:** docs/specs/fast/feat-3925-orte-absolut.md
- **Issue:** #3925
- **Erstellt:** 2026-12-22

## Was gebaut wird

Orte-Mail und Orte-Telegram nennen Nullgrad- und Schneefallgrenze künftig in Metern über Meer, vorerst abgeschaltet.

## Definition of Done

Im Probebetrieb steht nur die Höhe wie „2280 m“, ohne Abstandstext; heutige Nachrichten bleiben unverändert.

## Wie geprüft wird

Automatische Tests prüfen Zahlen und Farbstufen; echte Testnachrichten zeigen nur, dass sich heute nichts ändert.

## Kritische Anmerkungen

- Skitouren mit Warnung: Mail und Telegram nennen später den Höchstwert, SMS den Tiefstwert.
- Abweichung vom Ticket: An unkritischen Tagen zählt statt der schärfsten Stunde dieselbe Zahl wie in SMS.
- Ob die Farbe zur Ortshöhe passt, kontrolliert die Mail-Prüfung erst ab dem Einschalten.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
