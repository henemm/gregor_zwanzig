---
spec_file: docs/specs/fast/validator-soll-metrikfakten-4015.md
spec_sha256: af76d7bd2c584f65a435b4f73477d6e024858e76ef0107eec2cc4feaf8b8cf5a
spec_frozen_sha256: d301842334a223f440175fe062a478e96744bffc69fd41a2b8a14e8eba3517bf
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
