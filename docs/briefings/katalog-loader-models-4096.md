---
spec_file: docs/specs/fast/katalog-loader-models-4096.md
spec_sha256: a3ef6fdcbb980cb8adbe030f0a5a8373149fde2ebdfe995faebac9898fd94da3
spec_frozen_sha256: 96d5fb186ca5b97427da9d3fd4a1acdf7deecb660f91009748a73f1e50695299
---

# PO-Briefing: katalog-loader-models-4096

- **Spec:** docs/specs/fast/katalog-loader-models-4096.md
- **Issue:** #4096
- **Erstellt:** 2026-12-27

## Was gebaut wird

Metrik-Kennungen für Alarm-Grundauswahl, Alt-Schlüssel und Tag/Nacht-Größen kommen aus dem zentralen Katalog statt aus Lader und Modell.

## Definition of Done

Der Ratschen-Test ist grün, Lader und Modell stehen nicht mehr auf der Ausnahmeliste, der Höchststand ist um 9 gesenkt, Mail und Telegram bleiben unverändert.

## Wie geprüft wird

Neue Katalog-Tests, der Ratschen-Test und die bestehenden Tests belegen Gleichheit; Mail beider Sprachen und Telegram werden auf Staging geprüft.

## Kritische Anmerkungen

- Der Höchststand 187 → 178 hängt von parallelen #4019-Teilen ab; die Spec verlangt Neuberechnung vor dem Merge.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
