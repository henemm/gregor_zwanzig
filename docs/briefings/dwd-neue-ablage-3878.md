---
spec_file: docs/specs/modules/fix_3878_dwd_neue_ablage.md
spec_sha256: 464dd75bfb4b4668c7217b0ca8b572b3dc09043393bd6eeea3920be954e6d820
spec_frozen_sha256: 07906d4deff0d131825daceef85ed4284d7b0363c0975d0c9c1e2454546e737a
---

# PO-Briefing: dwd-neue-ablage-3878

- **Spec:** docs/specs/modules/fix_3878_dwd_neue_ablage.md
- **Issue:** #3878
- **Erstellt:** 2026-12-16

## Was gebaut wird

Gregor holt Gewittersignale und die Notfall-Wettervorhersage wieder vom DWD, nun aus dessen neuer Datenablage, für Deutschland, Alpen und Europa.

## Definition of Done

Staging-Bericht kommt echt mit Gewitterdaten an, fünf Orte weichen höchstens 3 °C von Open-Meteo ab, und im Produktions-Log stehen keine 404.

## Wie geprüft wird

Tests mit echten DWD-Aufzeichnungen belegen Werte, Randfälle und Fehler; ein Livetest vergleicht fünf Orte, der Produktions-Log-Check folgt erst nach Livegang.

## Kritische Anmerkungen

- Fällt die Koordinatendatei des DWD aus, fehlen alle DWD-Werte; Erkennung als Ausfall bleibt bewusst bei Ticket 3879.
- Neue Abfrage-Technik und neue Architektur-Entscheidung (ADR) kommen dazu, im Ticket nicht verlangt, aber ohne neue Software-Abhängigkeit.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
