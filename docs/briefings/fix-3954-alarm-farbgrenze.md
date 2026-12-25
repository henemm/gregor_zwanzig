---
spec_file: docs/specs/fast/fix-3954-alarm-farbgrenze.md
spec_sha256: f6cebd156ee98faa33a55e27c6593c6e3bb762e1a03218f702f3149d2ae01842
spec_frozen_sha256: fba4a698100b7e13c079ff70f52904c6686c9bdf4bedb08a2ffc957bbc275d08
---

# PO-Briefing: fix-3954-alarm-farbgrenze

- **Spec:** docs/specs/fast/fix-3954-alarm-farbgrenze.md
- **Issue:** #3954
- **Erstellt:** 2026-12-25

## Was gebaut wird

Der Staging-Prüfer für Abweichungs-Alarm-Mails nimmt richtige Mails an Farbgrenzen, über Mitternacht und mit Einzel-Karte „Temp“ an.

## Definition of Done

Die genannten Fehlfälle werden vom Prüfer angenommen, falsche Farben und echte Unordnung weiter abgelehnt, alle Prüfer-Tests grün, Staging-Mail an Farbgrenze bestanden.

## Wie geprüft wird

Automatische Tests gegen das echte Produkt als Referenz belegen alle Fälle; die Abnahme mit echter Staging-Mail folgt erst nachgelagert.

## Kritische Anmerkungen

- Der Prüfer bildet Puffer und Rundung des Produkts nach; ändert sich das Produkt, driftet der Prüfer, nur Tests fangen das.
- Abnahme mit echter Mail an einer Farbgrenze ist nicht Teil der Tests, sondern manuell nachgelagert.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
