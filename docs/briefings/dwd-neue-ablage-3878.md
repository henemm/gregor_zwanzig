---
spec_file: docs/specs/modules/fix_3878_dwd_neue_ablage.md
spec_sha256: 4bd11d7bf040410474377fc2a487b6ae668efdb507a8c4589e302c88a75f7c27
spec_frozen_sha256: 8515b160361e97c57682909337043cf9920e3b74f50a2577c7fe328519f1a992
---

# PO-Briefing: dwd-neue-ablage-3878

- **Spec:** docs/specs/modules/fix_3878_dwd_neue_ablage.md
- **Issue:** #3878
- **Erstellt:** 2026-12-16

## Was gebaut wird

Gregor holt Gewittersignale und die Notfall-Vorhersage wieder direkt vom DWD, nun aus dessen neuer Datenablage.

## Definition of Done

Fünf Orte weichen live höchstens 3 °C von Open-Meteo ab, ein Staging-Bericht enthält Gewitterdaten, und das Produktions-Log zeigt keine 404.

## Wie geprüft wird

Tests mit echten DWD-Aufzeichnungen belegen Werte, Randfälle und Fehler; Livetest und Produktions-Log-Prüfung laufen erst nach Auslieferung.

## Kritische Anmerkungen

- Fällt die Koordinatendatei des DWD aus, fehlen alle DWD-Werte; die Ausfall-Erkennung bleibt bewusst bei Ticket 3879.
- Neue Lesetechnik samt neuem Architektur-Beschluss ist im Ticket nicht verlangt, kommt aber ohne neue Software-Abhängigkeit.
- Einzelne Zellen weichen von Open-Meteo ab (München 6,5 gegen 8,1 °C); der Vergleich gilt nur bei gleicher Höhe.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
