---
spec_file: docs/specs/modules/fix_3546_ortstag_statt_utc.md
spec_sha256: 83e2a8b89eca351d8bc16ed76a5cf88b90f883fd0bf7fa3893cc9d8e468a366b
spec_frozen_sha256: 5da605397fec8ba1714a6fae7e8b44546990ba1d468a6ee9e0c26b970d2f607b
---

# PO-Briefing: fix-3546-ortstag-statt-utc

- **Spec:** docs/specs/modules/fix_3546_ortstag_statt_utc.md
- **Issue:** #3546
- **Erstellt:** 2026-12-03

## Was gebaut wird

Befehle und Tag/Nacht-Anzeige der Etappen richten sich nach dem Kalendertag am Ort statt nach UTC.

## Definition of Done

Ein Ortsvergleich in Los Angeles gilt am Abend seines letzten Tages noch als aktiv, und Neuseeland-Etappen behalten ihre Morgenstunden.

## Wie geprüft wird

Automatische Tests mit Auckland, Los Angeles, Wien und Korsika an Tagesgrenzen sowie Staging-Prüfung; jede Anforderung hat einen Test.

## Kritische Anmerkungen

- Dritte Stelle des Tickets war schon behoben; der Alarmpfad rechnet weiter mit dem Wiener Tag, bewusst unverändert.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
