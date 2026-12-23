---
spec_file: docs/specs/fast/feat-3926-schalter-grenzen.md
spec_sha256: b23ba00dbf22579f8b22585a1e8437d2e8d8fe7c763f1c0ce020db6d5cf7b9f6
spec_frozen_sha256: 6382b890538166ce5adf652f303affe85e17f7d839fbc05205c4c8a143000083
---

# PO-Briefing: feat-3926-schalter-grenzen

- **Spec:** docs/specs/fast/feat-3926-schalter-grenzen.md
- **Issue:** #3926
- **Erstellt:** 2026-12-23

## Was gebaut wird

Nullgrad- und Schneefallgrenze erscheinen in deinen Wettermeldungen mit Ampelfarbe, weiterhin als Höhe über dem Meer.

## Definition of Done

Echte Nachrichten aus der Testumgebung nennen in allen vier Kanälen dieselbe Zahl; Mail und Telegram färben sie und nennen dieselbe kritische Uhrzeit.

## Wie geprüft wird

Tests vergleichen Farben, Zahlen und Uhrzeiten; echte Zustellung wird erst nach Auslieferung auf die Testumgebung geprüft.

## Kritische Anmerkungen

- Die Ursprungsanfrage lag nicht vor; die Spec wurde nicht gegen sie geprüft.
- An unkritischen Tagen oder ohne bekannte Höhe zeigen beide Mail-Kacheln künftig gar keine Uhrzeit.
- Orte nennen den tiefsten statt mittleren Nullgradwert, die Skitouren-SMS bei Warnung den höchsten.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
