---
spec_file: docs/specs/modules/feat_3842_dwd_warnungen_direkt.md
spec_sha256: d0598687e772d6ee398bb4ada59e516c8f058c331654cea95d6578693a5d90b1
spec_frozen_sha256: 7fe2d7c63b9377d81268e7e9a5d2f4b2962526020eb2dfba3f96b315bf68c35d
---

# PO-Briefing: dwd-warnungen-direkt

- **Spec:** docs/specs/modules/feat_3842_dwd_warnungen_direkt.md
- **Issue:** #3842
- **Erstellt:** 2026-12-13

## Was gebaut wird

Deutsche amtliche Warnungen kommen direkt vom Deutschen Wetterdienst statt über den unzuverlässigen MeteoAlarm-Feed, andere Länder bleiben unverändert.

## Definition of Done

Auf Staging und Produktion zeigen Briefings und Alarme für deutsche Orte die Herkunft „DWD“, der MeteoAlarm-Deutschlandfeed wird nicht mehr abgerufen, das neue ADR steht.

## Wie geprüft wird

Tests mit aufgezeichneten Daten belegen Gleichwertigkeit zu MeteoAlarm, getrennte Ausfall-Zustände, Entwarnungen und alle vier Kanäle; echte Live-Abrufe prüft erst die Staging-Verifikation.

## Kritische Anmerkungen

- Warnungen, die schon vor dem Umstieg gemeldet wurden, erhalten bei vorzeitigem Rückzug keine Entwarnung; sie laufen still bis zum Ablauf.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
