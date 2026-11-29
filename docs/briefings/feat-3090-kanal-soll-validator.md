---
spec_file: docs/specs/modules/feat_3571_kanal_pruefung_s1.md
spec_sha256: 74d6cc1c94d3dbd911de1274c018076627fb10bfba27c9cd22fc8928135a35ed
spec_frozen_sha256: f5af62c3cc745ed18c7dfe04549907f0074dff4c0b9901a44f2f4ba24a853f3b
---

# PO-Briefing: feat-3090-kanal-soll-validator

- **Spec:** docs/specs/modules/feat_3571_kanal_pruefung_s1.md
- **Issue:** #3571
- **Erstellt:** 2026-11-29

## Was gebaut wird

Auf Staging werden ausgehende Kurznachrichten mitgeschrieben, und SMS sowie Premium-SMS eines Trips werden automatisch gegen die gespeicherte Konfiguration geprüft.

## Definition of Done

Prüflauf auf Staging für deutsches und englisches Konto, SMS und Premium-SMS, endet erfolgreich; Testnutzer sind entfernt, auf Produktion entsteht keine Mitschrift.

## Wie geprüft wird

Tests belegen Mitschrift und Prüfregeln mit echten Beispieltexten; die Zustellung bei seven.io selbst und Wetterwerte werden nicht nachgewiesen.

## Kritische Anmerkungen

- Orte-Vergleich und Telegram-Prüfung fehlen bewusst; sie folgen in drei späteren Teil-Tickets.
- Premium-Grenze wird in der alten Spec von 160 auf 153 Zeichen korrigiert (bereits entschieden).

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
