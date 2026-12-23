---
spec_file: docs/specs/fast/feat-3926-schalter-grenzen.md
spec_sha256: 867d18bee9c2762377e54c896525860f2928ef94b935a6680c9fc5aa7defba3f
spec_frozen_sha256: 1e4fc542072ad79ccff594e63dd30327b55eebb40197540ed5087286984ea43b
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
