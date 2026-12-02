---
spec_file: docs/specs/modules/fix_3378_stempel_nach_nachladen.md
spec_sha256: fca43525e75faba2c91481b106f74a8c6ea46f7a134b4b6c4064770e349f2677
spec_frozen_sha256: 3299a3dfed80ab6141a48a850cd157a26f3735591c57739ac56cc57edf5dd1af
---

# PO-Briefing: fix-3378-stempel-nach-nachladen

- **Spec:** docs/specs/modules/fix_3378_stempel_nach_nachladen.md
- **Issue:** #3378
- **Erstellt:** 2026-11-30

## Was gebaut wird

Bricht das Nachladen nach einem Konflikt ab, überschreibt die nächste Eingabe im Reiter Wetter keine fremde Änderung mehr.

## Definition of Done

Nach abgebrochenem Nachladen meldet die nächste Eingabe weiter den Konflikt, und die fremde Ampel bleibt erhalten.

## Wie geprüft wird

Zwei automatische Tests simulieren den Abbruch beim Nachladen; echtes Netz auf Staging wird nicht geprüft.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
