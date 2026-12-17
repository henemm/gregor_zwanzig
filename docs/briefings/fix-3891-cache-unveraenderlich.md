---
spec_file: docs/specs/modules/fix_3891_cache_unveraenderlich.md
spec_sha256: b0b4f808238cef6747003da45332318393ac357bb57a0daf40122fab91dba1d1
spec_frozen_sha256: 1470c7362e8bbcf1ac66382bf4f3b6a3b245e23f03a220bb3f35399000192c6e
---

# PO-Briefing: fix-3891-cache-unveraenderlich

- **Spec:** docs/specs/modules/fix_3891_cache_unveraenderlich.md
- **Issue:** #3891
- **Erstellt:** 2026-12-16

## Was gebaut wird

Derselbe Ort bekommt bei mehrfachem Versand immer denselben Gewittervermerk, statt von Nachricht zu Nachricht schwächer zu werden.

## Definition of Done

Auf Staging nennen zwei Nachrichten für denselben Ort innerhalb der Zwischenspeicher-Frist denselben Gewittervermerk, danach ist es in Produktion ausgeliefert.

## Wie geprüft wird

Tests versenden denselben Trip mehrfach und vergleichen alle Gewitterwerte; nicht getestet wird, wenn sich die Wetterlage tatsächlich ändert.

## Kritische Anmerkungen

- Die Frage der Anfrage, ob es in Produktion und Europa auftritt, beantwortet die Spec nicht; die Ursache gilt aber für alle Orte.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
