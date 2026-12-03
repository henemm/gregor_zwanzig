---
spec_file: docs/specs/modules/fix_3642_gehzeit_label.md
spec_sha256: bbcd38dd092119d7d0e28874961c76e85acad1551de8447a87b3b196949972d2
spec_frozen_sha256: fae3c15eaaceab7a0b32a055188c5d1f015e19b7a93d76d74f341b7361bc39bd
---

# PO-Briefing: fix-3642-gehzeit-label

- **Spec:** docs/specs/modules/fix_3642_gehzeit_label.md
- **Issue:** #3642
- **Erstellt:** 2026-12-03

## Was gebaut wird

Die vier Temperatur-Tageswerte heissen in Editor und Hilfe-Antwort ohne den veralteten Zusatz „(Gehzeit)“, deutsch und englisch.

## Definition of Done

Editor-Metrikliste und SMS/Telegram-Hilfe zeigen in DE und EN die neuen Namen ohne Gehzeit-Zusatz; Etappen-Gehzeit bleibt unverändert.

## Wie geprüft wird

Automatische Tests vergleichen Namen und Hilfetexte mit Sollwerten; die Staging-Abnahme prüft den Editor, gespeicherte Trips bleiben unverändert.

## Kritische Anmerkungen

- Freigabe gilt auch für den Hilfetext: je Sprache vier Zeilen verlieren nur „(Gehzeit)“/„(walking hours)“, z. B. „Tages-Tiefsttemperatur (°C)“.
- Ticket nennt auch Wolken und Feuchte; die Spec ändert nur die vier Temperaturwerte.
- Zusätzlich ein technisches Registerfeld als Ersatz-Anker der Trip-Wache; für Nutzer unsichtbar.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
