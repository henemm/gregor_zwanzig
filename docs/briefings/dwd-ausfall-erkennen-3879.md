---
spec_file: docs/specs/modules/fix_3879_dwd_totalausfall.md
spec_sha256: 9ade65c6318f3145f155ebc9a6e268b37bdc2be74ce5e29a46162ee6e4a3994d
spec_frozen_sha256: 885475fef7292d3bb4fd3e7420500855b6039725feccad573b0e6c8f0f2c7978
---

# PO-Briefing: dwd-ausfall-erkennen-3879

- **Spec:** docs/specs/modules/fix_3879_dwd_totalausfall.md
- **Issue:** #3879
- **Erstellt:** 2026-12-16

## Was gebaut wird

Ein Totalausfall der Gewitterquelle wird erkannt, löst die Ersatzquelle aus, erscheint im Bericht und im Betriebsstatus.

## Definition of Done

Bei totem DWD springt die Ersatzquelle ein oder der Bericht nennt fehlende Gewitterdaten, und der Betriebsstatus zeigt, seit wann.

## Wie geprüft wird

Tests spielen Totalausfälle und Gegenfälle ohne Fehlalarm nach; der 48-Stunden-Alarm wird nur in einem anderen Repository getestet.

## Kritische Anmerkungen

- Der 48-Stunden-Alarm hängt an einem separaten Infrastruktur-Ticket und muss vor dem Gregor-Deploy ausgeliefert sein.
- Fenster, die nur der jüngste Modelllauf erreicht, gelten bei dessen Fehlen nicht als Ausfall; Hinweis kommt dann nur früher.
- Ein Totalausfall verlängert den Abruf um bis zu 25 Sekunden; Umfang rund zehn Dateien.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
