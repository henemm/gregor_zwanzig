---
spec_file: docs/specs/fast/schwelle-symbolgrenzen-4042.md
spec_sha256: 02ccf1729912416f19c737b20afca56584cd7f65c1806cd407ccece08689aee9
spec_frozen_sha256: 368b3cadc993da32d1ccbebd63d9d30f86481b20454392f8f751472d396f6862
---

# PO-Briefing: schwelle-symbolgrenzen-4042

- **Spec:** docs/specs/fast/schwelle-symbolgrenzen-4042.md
- **Issue:** #4042
- **Erstellt:** 2026-12-26

## Was gebaut wird

Die Grenzen für Nacht-, Tag- und Wettersymbole stehen zentral im Katalog; die angezeigten Symbole bleiben für jeden Wert gleich.

## Definition of Done

Dieselben Werte ergeben dieselben Symbole, die Ausnahmeliste für diese Datei steht auf null und alles läuft in Produktion.

## Wie geprüft wird

Tests belegen gleiche Symbole an jeder Grenze und eine gesenkte Ausnahmeliste, nicht aber, ob die Grenzwerte fachlich sinnvoll sind.

## Kritische Anmerkungen

- Ticket nennt 9 Funde, gebaut werden 8: Nach der Vorarbeit aus #4041 sind nur noch 8 übrig.
- Zusätzlich wandern Niederschlags- und Frostgrenze des Altwegs in den Katalog; Werte bleiben unverändert.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
