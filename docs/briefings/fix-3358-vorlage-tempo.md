---
spec_file: docs/specs/modules/fix_3358_vorlage_folgt_fortbewegung.md
spec_sha256: 357f2e3ba7d00fd7425a98ee0464a1122017a143bbc08e9d4e826a671532929e
spec_frozen_sha256: e1acc826c61b8e754f3640fda47785d84e9315a997b278cd9093d4b5d9c437a2
---

# PO-Briefing: fix-3358-vorlage-tempo

- **Spec:** docs/specs/modules/fix_3358_vorlage_folgt_fortbewegung.md
- **Issue:** #3358
- **Erstellt:** 2026-11-30

## Was gebaut wird

Beim Anlegen eines Trips wählt der Reiter Wetter automatisch die zur Fortbewegung passende Vorlage vor, etwa Radtour bei MTB.

## Definition of Done

Wählt man beim Anlegen MTB, steht im Reiter Wetter Radtour; eigene Metrikwahl und das Bearbeiten bestehender Trips bleiben unverändert.

## Wie geprüft wird

Automatische Tests weisen alle vier Fortbewegungen, den Schutz eigener Wahl und das unveränderte Bearbeiten nach; echte Bedienung im Browser prüfen sie nicht.

## Kritische Anmerkungen

- Der Neuaufbau beim Wechsel Desktop/Mobil wird im Test nur nachgestellt, nicht echt ausprobiert.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
