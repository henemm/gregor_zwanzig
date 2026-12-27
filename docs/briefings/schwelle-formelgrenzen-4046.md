---
spec_file: docs/specs/fast/schwelle-formelgrenzen-4046.md
spec_sha256: 5218ec082a04570d76ea57fcb02d5d39762af64c52ac241e5a014fe1fa125858
spec_frozen_sha256: f84b7b75826f77198d382bcf5163f6e4000f80b2953e57b005eae0642106c3fe
---

# PO-Briefing: schwelle-formelgrenzen-4046

- **Spec:** docs/specs/fast/schwelle-formelgrenzen-4046.md
- **Issue:** #4046
- **Erstellt:** 2026-12-27

## Was gebaut wird

Die letzten zehn festen Grenzen im Code (Windchill-Gültigkeit, Wanderzeit, Stundenprüfung) wandern in den Katalog oder werden umgebaut, ohne sichtbare Änderung.

## Definition of Done

Gefühlte Temperatur, Niederschlag, Wanderzeit und Eingabeprüfungen liefern an jeder Grenze dieselben Werte wie vorher, die Ausnahmeliste ist um zehn Einträge kleiner und ausgeliefert.

## Wie geprüft wird

Echte Tests prüfen jede Grenze knapp darunter, darauf und darüber, plus Katalogänderung wirkt; die Ratsche und der Staging-Prüfer laufen mit.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
