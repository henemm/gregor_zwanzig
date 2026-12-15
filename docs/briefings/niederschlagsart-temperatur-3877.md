---
spec_file: docs/specs/modules/fix_3877_niederschlagsart_temperatur.md
spec_sha256: a2a9ca2ad00006674c96c7b7f5f7d866d1e2c7db78af7b20d8add8fde12b57d7
spec_frozen_sha256: 1ed1103a4630621f3377e4a74291ed4dbe49dbba951ce57df3aeb32b8bd7c3d7
---

# PO-Briefing: niederschlagsart-temperatur-3877

- **Spec:** docs/specs/modules/fix_3877_niederschlagsart_temperatur.md
- **Issue:** #3877
- **Erstellt:** 2026-12-15

## Was gebaut wird

Briefings in allen Kanälen zeigen bei Frost nie mehr Regen und bei Wärme nie mehr Schnee.

## Definition of Done

Ein echt zugestelltes Frostort-Briefing zeigt in Mail und Telegram nie „Regen“, und alle Tests laufen grün.

## Wie geprüft wird

Tests über den echten Wetterabruf und alle Kanäle belegen Regel und Grenzwerte; echte Bergorte wurden bereits vorab gemessen.

## Kritische Anmerkungen

- Auch das Wettersymbol, die Wetter-Schnittstelle und Wärme-Schnee ändern sich, über die Anfrage hinaus, aber gleiche Ursache.
- Schwellen -2 und +5 °C gewählt; im Zwischenbereich gilt bewusst die Quelle.
- Gefrierender Regen bleibt immer erhalten, auch bei absurder Temperatur.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
