---
spec_file: docs/specs/modules/fix_3833_meteoalarm_de_timeout.md
spec_sha256: c8e88e8b7961a6d8fbeebf119fbb5813b42388d72d3c20c0d09678ec31fb5147
spec_frozen_sha256: a8315210516bc747a21703c0db11880c34698bb7dc7f92cde9b629764c561b44
---

# PO-Briefing: fix-3833-meteoalarm-de-timeout

- **Spec:** docs/specs/modules/fix_3833_meteoalarm_de_timeout.md
- **Issue:** #3833
- **Erstellt:** 2026-12-12

## Was gebaut wird

Deutsche amtliche Warnungen werden wieder zuverlässig geladen, weil Deutschland beim Abruf mehr Wartezeit bekommt als die übrigen Länder.

## Definition of Done

Auf Staging gelingt ein echter Deutschland-Abruf, und nach dem Produktiv-Start zeigen 24 Stunden keinen Deutschland-Timeout, der Heartbeat „Wetterquellen“ bleibt grün.

## Wie geprüft wird

Automatische Tests mit einem künstlich langsamen Testserver belegen Deutschland-Erfolg, unveränderte Frist anderer Länder und Zeitbudget; die echte Antwortzeit zeigt nur der 24-Stunden-Nachweis.

## Kritische Anmerkungen

- Eine einzelne Antwort über 50 Sekunden scheitert weiterhin; dann wären Zwischenspeicher oder Vorwärmer nötig (bekannte Grenze, dokumentiert).
- Ein hängender Deutschland-Abruf verlängert einen Alarmlauf um bis zu 35 Sekunden, bleibt aber innerhalb des Budgets.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
