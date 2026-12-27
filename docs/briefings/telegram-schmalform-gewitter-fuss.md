---
spec_file: docs/specs/fast/telegram-schmalform-gewitter-fuss-4081.md
spec_sha256: 7ff756e53e8c5fb63e4f3565321eada36077e32ed10cbef942b632969f5578db
spec_frozen_sha256: ec7111d71d3a83f62b1401f32757666d000a5961572a44e1decee9e3cbf95c3a
---

# PO-Briefing: telegram-schmalform-gewitter-fuss

- **Spec:** docs/specs/fast/telegram-schmalform-gewitter-fuss-4081.md
- **Issue:** #4081
- **Erstellt:** 2026-12-27

## Was gebaut wird

Gewitterstufe und Tages-Fußzeile der Telegram-Kurzform werden an der gemeinsamen Anzeigestelle berechnet, der Text bleibt unverändert.

## Definition of Done

Der Telegram-Text ist für alle Gewitter-, Datenlücken- und Hagel-Kombinationen identisch zu vorher, und die Handrechnungen sind aus der Prüfliste verschwunden.

## Wie geprüft wird

Vorher-nachher-Textvergleich je Kombination, Test der neuen Gewitter-Funktion und der Zähl-Test; Mail und SMS laufen nur als bestehende Tests mit.

## Kritische Anmerkungen

- Ursprungsanfrage (Issue-Text) lag nicht vor; Spec konnte nur gegen sich selbst geprüft werden.
- Zielzahlen der Prüfliste hängen vom Zusammenführen mit anderen Änderungen ab (3 oder 0); die Spec nennt beide Fälle.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
