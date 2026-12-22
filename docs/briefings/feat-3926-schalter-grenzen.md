---
spec_file: docs/specs/fast/feat-3926-schalter-grenzen.md
spec_sha256: 406245ff3d842ebb8964a87e207961e4abc8924b90a33e074b54835515a0c914
spec_frozen_sha256: 9e2ef4c08d88c06345f22450a02394aa5ca76f634004cdcc2072885a3e3dcd69
---

# PO-Briefing: feat-3926-schalter-grenzen

- **Spec:** docs/specs/fast/feat-3926-schalter-grenzen.md
- **Issue:** #3926
- **Erstellt:** 2026-12-22

## Was gebaut wird

Nullgrad- und Schneefallgrenze erscheinen in deinen Wettermeldungen mit Ampelfarbe, weiterhin als Höhe über dem Meer.

## Definition of Done

Echte Testnachrichten nennen in allen vier Kanälen dieselbe Zahl; Mail und Telegram färben sie, ohne bekannte Höhe jedoch nicht.

## Wie geprüft wird

Automatische Tests und echt verschickte Testnachrichten prüfen Farben und Zahlen; für unveränderte Alarme gibt es keinen eigenen Prüfpunkt.

## Kritische Anmerkungen

- Orte nennen künftig den tiefsten statt mittleren Nullgradwert; Skitouren-SMS warnt mit höchstem statt tiefstem.
- Die Mail-Kachel nennt „Max 04:00“, Telegram für dieselbe Grenze dagegen 9 Uhr.
- Die Vorschau zeigt den Mehrtages-Ausblick nicht, obwohl auch er gefärbt wird.

## Freigabe-Frage

Gibst du die Vorschau frei, mit neuer Kachel Schneefallgrenze und den geänderten Zahlen bei Orten und Skitouren?

## Ampel

Ampel: rot
