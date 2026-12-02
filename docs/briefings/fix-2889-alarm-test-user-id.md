---
spec_file: docs/specs/fast/fix-2889-alarm-test-user-id.md
spec_sha256: 380411146e067b4bd1f9caa73bfe586089f642a61e58cff69d41957268e41d3c
spec_frozen_sha256: 82fad41d5e4c746914fd98d8685fa66f99ef20ca1d8c1c1a1dc612b6c433d2ae
---

# PO-Briefing: fix-2889-alarm-test-user-id

- **Spec:** docs/specs/fast/fix-2889-alarm-test-user-id.md
- **Issue:** #2889 (mit #3655)
- **Erstellt:** 2026-12-01

## Was gebaut wird

Zwei bisher fehlschlagende Live-Prüfungen für den Wetterabruf-Zähler werden repariert; für Nutzer ändert sich nichts.

## Definition of Done

Alle sechs Tests der Zähler-Datei und der Sammeltest laufen im Live-Lauf grün durch, ohne Fehler und ohne Zeitabbruch.

## Wie geprüft wird

Die reparierten Live-Tests selbst laufen vorher rot, nachher grün; der Standardlauf bleibt grün. Produktionsverhalten wird nicht berührt.

## Kritische Anmerkungen

- Zeitlimit wird für diese Tests auf 180 bis 600 Sekunden erhöht statt Gewitterquelle umzulenken; Live-Läufe dauern dadurch länger.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
