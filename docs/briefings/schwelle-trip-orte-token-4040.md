---
spec_file: docs/specs/fast/schwelle-trip-orte-token-4040.md
spec_sha256: f1909a043087816b45f58356e8456e3656666a6b4d3ec6c4e5241cdb2bd804c0
spec_frozen_sha256: af3d5f5391fda89b86416347267f2496a4ead624267e0dbe8c31ef57021e5914
---

# PO-Briefing: schwelle-trip-orte-token-4040

- **Spec:** docs/specs/fast/schwelle-trip-orte-token-4040.md
- **Issue:** #4040
- **Erstellt:** 2026-12-26

## Was gebaut wird

Die Null-Regeln für Trip-Detailzeilen, Orte-SMS und Token-Texte wandern in den zentralen Metrik-Katalog.

## Definition of Done

Trip-Zeilen, Orte-SMS und Token-Texte sind für feste Testfälle Zeichen für Zeichen unverändert, und die Altlasten-Prüfung meldet für die drei Dateien keinen Fund mehr.

## Wie geprüft wird

Vorher-Nachher-Vergleiche der Texte und die Altlasten-Prüfung belegen es; der Produktionsnachweis nach der Auslieferung ist vorab nicht testbar.

## Kritische Anmerkungen

- Schneefallgrenze kommt zusätzlich in die Null-Regel-Liste (14 statt 13); Ausgaben bleiben gleich, da die Trip-SMS sie nicht abfragt.
- Taupunkt unter null verhält sich weiter wie heute; bewusst nicht angefasst.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
