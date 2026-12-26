---
spec_file: docs/specs/fast/fix-4023-sms-threshold.md
spec_sha256: 4293ced698e7b6ea732b819b4e3d6789521c0cd7f890c88786b8149a2517fafa
spec_frozen_sha256: 0a1e8dacfabdb05a7c93d3da1cf7b34da782732ba36fba8249b8eebd0c2b9ac1
---

# PO-Briefing: fix-4023-sms-threshold

- **Spec:** docs/specs/fast/fix-4023-sms-threshold.md
- **Issue:** #4023
- **Erstellt:** 2026-12-26

## Was gebaut wird

Ein totes, nicht mehr wirkendes Metrik-Feld wird aus Programm und gespeicherten Daten entfernt, ohne sichtbare Änderung.

## Definition of Done

Das Feld ist nirgends mehr gespeichert, Staging und Produktion sind mit Sicherung bereinigt, die Nachzählung meldet Erfolg, alle vier Kanaltexte bleiben gleich.

## Wie geprüft wird

Tests belegen Entfernen beim Speichern, im Frontend, im Zwei-Nutzer-Datenlauf und gleiche Kanaltexte; der echte Produktionslauf wird nur durch Nachzählung belegt.

## Kritische Anmerkungen

- Produktions-Datenlauf (3 Einträge, ein Nutzer) ist nicht automatisch testbar; Nachweis sind Nachzählung und Zahlen im Issue.
- Welche Frontend-Datei geändert wird, lässt die Spec offen; der Umfang bleibt klein.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
