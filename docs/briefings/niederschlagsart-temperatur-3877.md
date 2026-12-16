---
spec_file: docs/specs/modules/fix_3877_niederschlagsart_temperatur.md
spec_sha256: 17abdfe65ac6d28e3dacb528cc7528cecd93707e05f9b84a58365783fef2504b
spec_frozen_sha256: dc1b153bc7f583285cbab5062c66d035b822709d7bc92dd4bd3101af841688dc
---

# PO-Briefing: niederschlagsart-temperatur-3877

- **Spec:** docs/specs/modules/fix_3877_niederschlagsart_temperatur.md
- **Issue:** #3877
- **Erstellt:** 2026-12-16

## Was gebaut wird

Briefings zeigen bei Frost nie mehr Regen und bei Wärme nie mehr Schnee; Wort, Kürzel und Symbol passen zur Temperatur.

## Definition of Done

Ein echt zugestelltes Staging-Briefing eines Frostorts nennt in Mail und Telegram nie Regen als Art, alle zehn Kriterien sind durch Tests belegt.

## Wie geprüft wird

Automatische Tests mit echtem Abruf prüfen Schwellen, Gewitter, gefrierenden Regen und alle vier Kanäle; die Quelldaten selbst werden nicht neu gemessen.

## Kritische Anmerkungen

- Gewitter bei Frost behält das Gewittersymbol, nur die Art wird Schnee (kein Schneegewitter-Symbol vorhanden).
- Der Wettercode in Wetterausgabe und Vergleich ist künftig angeglichen, nicht mehr der Rohwert der Quelle.
- Gefrierender Regen bleibt bei jeder Temperatur unverändert, auch bei absurden Werten wie -50 °C.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
