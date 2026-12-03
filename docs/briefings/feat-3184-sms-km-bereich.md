---
spec_file: docs/specs/modules/feat_3184_sms_km_bereich.md
spec_sha256: 0aba8ba27505383602f545a0175c6ea46cfb43d133599edba4b0deb98b231341
spec_frozen_sha256: 2e18f6f10c464b70f268b6f00da3f1672c168e774d2e35e17cc91da72fd9b486
---

# PO-Briefing: feat-3184-sms-km-bereich

- **Spec:** docs/specs/modules/feat_3184_sms_km_bereich.md
- **Issue:** #3184
- **Erstellt:** 2026-11-30

## Was gebaut wird

Trip-SMS behält den km-Bereich: statt „GR221 Mall“ steht wieder „GR221 Mall km0-11“.

## Definition of Done

Die SMS zur Etappe „GR221 Mallorca km0-11“ beginnt mit „GR221 Mall km0-11“; Namen ohne km-Bereich werden weiter nach zehn Zeichen gekürzt.

## Wie geprüft wird

Tests bauen die SMS über den echten Versandweg und prüfen den Anfang für drei Namensfälle; Gesamtlänge der SMS und Live-Versand nicht.

## Kritische Anmerkungen

- Issue-Text lag nicht vor; die Spec konnte gegen keine Ursprungsanfrage geprüft werden.
- Kein Test, dass die SMS mit dem längeren Etappenkopf weiter unter 160 Zeichen bleibt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
