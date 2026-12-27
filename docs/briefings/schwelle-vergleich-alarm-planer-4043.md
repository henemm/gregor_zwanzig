---
spec_file: docs/specs/fast/schwelle-vergleich-alarm-planer-4043.md
spec_sha256: 526c1a361b929c124d3cdc687221f864e48cc81b7cf5eb3307aa01c5ff601fbe
spec_frozen_sha256: de1de6d0229bde26e2a54439052236900573671e3c2abb9e879e844386fed715
---

# PO-Briefing: schwelle-vergleich-alarm-planer-4043

- **Spec:** docs/specs/fast/schwelle-vergleich-alarm-planer-4043.md
- **Issue:** #4043
- **Erstellt:** 2026-12-27

## Was gebaut wird

Sieben feste Wetter-Grenzen im Tagesvergleich, Regen-Alarm und Report-Hinweis wandern in den zentralen Katalog, ohne sichtbare Änderung.

## Definition of Done

Vortags-Zeile, Regen-Alarm und Trend-Hinweis liefern an jeder Grenze dieselben Ergebnisse wie vorher, die Ausnahmeliste ist um sieben Einträge kleiner und ausgeliefert.

## Wie geprüft wird

Echte Tests prüfen jede Grenze knapp darunter, genau darauf und knapp darüber, plus Katalogänderung wirkt; die Ausnahmeliste wird automatisch geprüft.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
