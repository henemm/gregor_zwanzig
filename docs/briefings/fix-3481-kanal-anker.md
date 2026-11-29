---
spec_file: docs/specs/modules/fix_3481_trip_kanal_basis_briefing_tag.md
spec_sha256: 319f9ccc3d444a866f8195c60215945b2ec1b051caabb23e44314cc4007a9476
spec_frozen_sha256: a52166f1eaf5638ee9ef6c24fd99634e31c9b9829817151ab26a3e3f8379c0b6
---

# PO-Briefing: fix-3481-kanal-anker

- **Spec:** docs/specs/modules/fix_3481_trip_kanal_basis_briefing_tag.md
- **Issue:** #3481
- **Erstellt:** 2026-11-29

## Was gebaut wird

Der Trip-Alarm vergleicht an Tagen mit Morgen-Briefing gegen die zuletzt zugestellte Meldung, nicht immer gegen das Briefing.

## Definition of Done

Nach einem zugestellten Alarm meldet der Trip-Alarm denselben Unterschied nicht erneut, und die Referenzzeit im Alarm zeigt die Alarm-Zeit.

## Wie geprüft wird

Tests mit echten Dateien decken alle zehn Kriterien und zwei Nutzer ab; die Zustellung auf jedem einzelnen Kanal prüft erst Staging.

## Kritische Anmerkungen

- Ein Alarm-Merker gilt nur vier Stunden; danach vergleicht der Trip wieder gegen das ältere Briefing, Wiederholung möglich (bisheriges Verhalten).
- Bei mehreren Kanälen gilt der älteste Stand; ein Kanal ohne eigenen Alarm zieht den Vergleich zurück auf das Briefing.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
