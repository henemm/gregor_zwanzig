---
spec_file: docs/specs/fast/telegram-schmalform-gewitter-fuss-4081.md
spec_sha256: bdf5234924530cfb8a976f4911a8b44a36b396bbc7e0094d070590146e33ceb9
spec_frozen_sha256: 6dee2bd2d7c126668928de42690e9a5c9975fc35c0d9ce4f41764cac221ad5c7
---

# PO-Briefing: telegram-schmalform-gewitter-fuss

- **Spec:** docs/specs/fast/telegram-schmalform-gewitter-fuss-4081.md
- **Issue:** #4081
- **Erstellt:** 2026-12-27

## Was gebaut wird

Gewitter-Stufe und Tages-Fußzeile der Telegram-Kurzform rechnen über die gemeinsame Anzeige-Logik, der Text bleibt unverändert.

## Definition of Done

Der Telegram-Text ist für alle Gewitter-, Datenlücken- und Hagel-Kombinationen identisch zu vorher, und die Handrechnungen in der Telegram-Kurzform sind aus der Prüfliste verschwunden.

## Wie geprüft wird

Vorher-nachher-Vergleich des Telegram-Textes je Kombination, Tests der neuen Stelle und der Zähl-Test; Mail und SMS laufen nur als bestehende Tests mit.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
