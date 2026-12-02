---
spec_file: docs/specs/modules/fix_3362_null_blockschalter.md
spec_sha256: 4d12ae78881c111141cd1a97b947b1ed2bd3ae1d7be6dafe5739ef1168c9cc06
spec_frozen_sha256: 5ce45d28d214713d704864ab72ba7b6280712049c48c8409c7a2ad2c0aca64f7
---

# PO-Briefing: fix-3362-null-blockschalter

- **Spec:** docs/specs/modules/fix_3362_null_blockschalter.md
- **Issue:** #3362
- **Erstellt:** 2026-11-30

## Was gebaut wird

Im Reiter Wetter zeigen die fünf Blockschalter bei gespeichertem „leer“ künftig „aus“, genau wie die Mail es auswertet.

## Definition of Done

Ein gespeicherter leerer Wert zeigt den Schalter aus, ein fehlender Wert bleibt an, ausdrücklich aus bleibt aus, an bleibt an.

## Wie geprüft wird

Ein automatischer Test prüft alle fünf Schalter mit gespeichertem leerem Wert; das Verhalten der Mail selbst wird dabei nicht neu geprüft.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
