---
spec_file: docs/specs/modules/feat_3184_sms_km_bereich.md
spec_sha256: 3f0041f8979001a6b54222f5d5508c4c837df02da07af7efad029e72ca26042a
spec_frozen_sha256: 2bac642367ad622b39f016d059b0b8b0c44d76ea5dcec9b51d8e664a6dbc807e
---

# PO-Briefing: feat-3184-sms-km-bereich

- **Spec:** docs/specs/modules/feat_3184_sms_km_bereich.md
- **Issue:** #3184
- **Erstellt:** 2026-12-03

## Was gebaut wird

Die Trip-SMS behält den km-Bereich im Etappennamen, etwa „GR221 Mall km0-11“, statt ihn abzuschneiden.

## Definition of Done

Eine Trip-SMS mit Etappe „GR221 Mallorca km0-11“ beginnt mit „GR221 Mall km0-11“, Namen ohne km-Angabe werden weiter auf 10 Zeichen gekürzt.

## Wie geprüft wird

Automatische Tests bauen die SMS über den echten Versandweg und prüfen drei Fälle; Premium-SMS und Telegram-Kurzform werden nicht eigens getestet.

## Kritische Anmerkungen

- Der Geltungsbereich nennt Premium-SMS und Telegram-Kurzform, der Testplan prüft nur den SMS-Formatierer; das Issue verlangt nichts davon.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
