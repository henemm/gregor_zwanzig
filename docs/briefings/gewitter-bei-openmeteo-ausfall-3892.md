---
spec_file: docs/specs/modules/fix_3892_gewitter_openmeteo_ausfall.md
spec_sha256: 5bdf8440619c674777d91d14d3a44467518c4b5de8cdb96a7aaa2888a488aa03
spec_frozen_sha256: 8106b440a986e9dbe461240287ad8c33df16a118b96087638bd79648da3f547e
---

# PO-Briefing: gewitter-bei-openmeteo-ausfall-3892

- **Spec:** docs/specs/modules/fix_3892_gewitter_openmeteo_ausfall.md
- **Issue:** #3892
- **Erstellt:** 2026-12-16

## Was gebaut wird

Fällt Open-Meteo komplett aus, liefert Gregor trotzdem Gewitterwerte, nutzt eine Ersatzquelle oder meldet „Gewitterdaten fehlen“.

## Definition of Done

Bei simuliertem Open-Meteo-Ausfall zeigen Berlin und Korsika Gewitterwerte, Ersatzquellen-Hinweis oder Fehlt-Hinweis, und alle Prüfungen sind grün.

## Wie geprüft wird

Sieben automatische Tests gegen lokale Wetterserver prüfen Werte, Hinweise, Abrufzahlen und Hänger; echte Produktionsausfälle werden nicht nachgestellt.

## Kritische Anmerkungen

- Ticket verlangte „nur setzen, wenn selbst angereichert“; Spec entfernt die Markierung ganz und verlässt sich auf einen Füll-Wächter.
- Hängt die französische Quelle, verlängert sich der Abruf im Doppelausfall um bis zu 70 Sekunden.
- Tote französische Quelle wird zweimal angefragt (zusätzliche Netzabrufe).

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
