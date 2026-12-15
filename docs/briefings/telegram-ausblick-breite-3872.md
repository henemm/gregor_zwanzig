---
spec_file: docs/specs/modules/telegram_ausblick_breite_3872.md
spec_sha256: ab0d8bb3854eabebf4a62e1880dd866f8faefe40dcf5bb1b84113145d3ccf0f1
spec_frozen_sha256: b315ac357b5e3271680b0c1c71a28d5597d70327d083657b85234460f41b815f
---

# PO-Briefing: telegram-ausblick-breite-3872

- **Spec:** docs/specs/modules/telegram_ausblick_breite_3872.md
- **Issue:** #3872
- **Erstellt:** 2026-12-15

## Was gebaut wird

Im Telegram-Ausblick bleibt jede Größe auch bei breiten Werten wie -12/-10 eine einzige Zeile, ohne gekürzte Werte.

## Definition of Done

Die zugestellte Staging-Nachricht zeigt bei 393 und 375 Punkten Breite, hell und dunkel, jede Größe einzeilig unter Mi, Do, Fr.

## Wie geprüft wird

Tests beweisen Zeilenform und höchstens 32 Zeichen für alle Größen in DE und EN; echtes iPhone-Aussehen bleibt nachgebildet, nicht fotografiert.

## Kritische Anmerkungen

- Bei Platzmangel heißen Temperatur und Gefühlt "Temp °" und "Gef. °"; Namen werden gekürzt, Werte nie.
- Der Entwurf wurde dir nicht gezeigt; die Wahl liegt laut Spec beim Tech Lead.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
