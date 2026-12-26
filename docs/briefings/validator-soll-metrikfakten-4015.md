---
spec_file: docs/specs/fast/validator-soll-metrikfakten-4015.md
spec_sha256: b6dffe802d80355bac0de37b088cb4dc42ed3d8117c7c63718637de61cc43416
spec_frozen_sha256: 62ead9e7725d2246a36581cea461a8bb3a9ee8c6600a61ff38d271d7712ec7e8
---

# PO-Briefing: validator-soll-metrikfakten-4015

- **Spec:** docs/specs/fast/validator-soll-metrikfakten-4015.md
- **Issue:** #4015
- **Erstellt:** 2026-12-26

## Was gebaut wird

Die Mail-Prüfwerkzeuge bilden ihr Soll aus eigenen, von Hand gepflegten Werten statt aus dem Produkt.

## Definition of Done

Die beiden Prüfer übernehmen keine Metrik-Fakten mehr aus dem Produkt, die Ausnahmeliste schrumpft, und das Prüfverhalten bleibt unverändert.

## Wie geprüft wird

Ein Abgleichstest vergleicht die Handwerte mit dem Produkt und schlägt bei Abweichung an; echte Staging-Mails werden erst nach dem Deploy geprüft.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
