---
spec_file: docs/specs/modules/feat_2799_s7b2f1_vorarbeit.md
spec_sha256: f12ce6ee9398456c721d598d30fe7782342ca9e36f144f66b03f11f74dd9b122
spec_frozen_sha256: 7256e4d7b256ec660da9c28e002dd695edc42ebf21b17cb4e0be32dbc2b18dbd
---

# PO-Briefing: feat-2799-s7b2f-aktivierung

- **Spec:** docs/specs/modules/feat_2799_s7b2f1_vorarbeit.md
- **Issue:** #2799
- **Erstellt:** 2026-12-04

## Was gebaut wird

Vorschau und Versand der Orte-SMS zeigen dasselbe Höhen-Token, und der Telegram-Fuß behält die Nullgradgrenze auch ohne Stundenwerte.

## Definition of Done

Alle sechs Kriterien sind grün, alle bisherigen Ausgaben bleiben unverändert, und keine Referenzdatei oder Freigabe-Eintragung ändert sich.

## Wie geprüft wird

Echte Renderer-Tests mit testweise aktivierter Höhenbewertung belegen beide Korrekturen; sichtbare Wirkung für Nutzer entsteht erst im Folgeteil.

## Kritische Anmerkungen

- Ursprungsanfrage nur über den Kontext-Auszug geprüft; Issue-Text selbst war nicht abrufbar. Spec entspricht dem dort beschriebenen Teilplan.
- Für Nutzer unsichtbar: Die Korrekturen wirken erst, wenn der Folgeteil den Schalter umlegt.
- Schneefallgrenze im Telegram-Fuß bleibt ohne Stundenwerte weiterhin leer; dokumentierte Einschränkung.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
