---
spec_file: docs/specs/fast/feat-3951-alarm-mail-pruefer.md
spec_sha256: 703e2f8f20dc58e8754d678eb6e4279292684cf7ae2d3614fb5f9c494918a984
spec_frozen_sha256: 19424846f9af0f802bda93b4ab682135229bbbbb7c492f84dd3b31d9cbc6948c
---

# PO-Briefing: feat-3951-alarm-mail-pruefer

- **Spec:** docs/specs/fast/feat-3951-alarm-mail-pruefer.md
- **Issue:** #3951
- **Erstellt:** 2026-12-23

## Was gebaut wird

Der automatische Prüfer für Alarm-Mails lernt Schneehöhe und Nacht-Tiefsttemperatur; für dich sichtbar ändert sich nichts.

## Definition of Done

Der Prüfer nimmt richtige Alarm-Mails an, lehnt falsche ab und besteht die gemeinsame Abnahme mit echt zugestellten Test-Mails.

## Wie geprüft wird

Automatische Tests prüfen Annahme und Ablehnung ohne Netz; echt zugestellte Mails prüft erst die gemeinsame Abnahme danach.

## Kritische Anmerkungen

- Fehlen Anzeige-Einstellungen ganz, kann die Nacht trotz fehlender Auswahl aktiv sein, abgeleitet aus der Temperatur.
- Diese Ableitung und die Wintersport-Voreinstellung für Schneehöhe haben kein eigenes Abnahmekriterium.
- Falsche Grenzen werden nur über Alarmfarbe und Wertevergleich mit dem Produkt erkannt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
