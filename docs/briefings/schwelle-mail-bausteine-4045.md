---
spec_file: docs/specs/fast/schwelle-mail-bausteine-4045.md
spec_sha256: 77c5422627bc5f84ae2fbf2fa1029e11caaa85d4b51048030502c9d7d0affc46
spec_frozen_sha256: 40f1f0ed395e0f986d3e36aa0941e5b6cee0fb8cbe24f03df206ca74f92c6b3f
---

# PO-Briefing: schwelle-mail-bausteine-4045

- **Spec:** docs/specs/fast/schwelle-mail-bausteine-4045.md
- **Issue:** #4045
- **Erstellt:** 2026-12-27

## Was gebaut wird

Vier feste Grenzen in den Mail-Bausteinen (Konfidenz-Stufen, Sichtweiten-Anzeige) wandern in den zentralen Katalog, ohne sichtbare Änderung.

## Definition of Done

Konfidenz-Punkte, Verlässlichkeits-Hinweis und Sicht-Zelle liefern an jeder Grenze dieselben Ergebnisse wie vorher, die Ausnahmeliste ist um vier Einträge kleiner und ausgeliefert.

## Wie geprüft wird

Echte Tests prüfen jede Grenze knapp darunter, genau darauf und knapp darüber, plus Katalogänderung wirkt; Mail-Prüfer gegen die Staging-Mail.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
