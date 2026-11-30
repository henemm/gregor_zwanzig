---
spec_file: docs/specs/modules/feat_3260_s2a_orte_zustellbilanz.md
spec_sha256: 7c72a0789a440302f772e1e0011f7a455e44127a8965c59d537c85ccdf1f5882
spec_frozen_sha256: 9da62f222d04ddd787e0e529b8b4546a1848101246b3999ec7d1da59a69a90bd
---

# PO-Briefing: feat-3260-s2a-orte-zustellbilanz

- **Spec:** docs/specs/modules/feat_3260_s2a_orte_zustellbilanz.md
- **Issue:** #3260
- **Erstellt:** 2026-11-30

## Was gebaut wird

Fällt beim Orts-Briefing der Mailversand aus, kommen Telegram, SMS und Premium-SMS trotzdem an.

## Definition of Done

Bei kaputtem Mailversand erhalten die übrigen Kanäle das Briefing, der Mail-Ausfall ist im Ergebnis sichtbar, und andere Nutzer bleiben unberührt.

## Wie geprüft wird

Acht automatisierte Tests mit echten Versandnähten und zwei Nutzern belegen das; der Mailausfall selbst wird auf Staging nicht nachgestellt.

## Kritische Anmerkungen

- Die Mail wird bei Teilausfall noch nicht nachgeholt; das folgt später als eigene Scheibe B, gemäss deinem Entscheid.
- Der Staging-Nachweis prüft nur den Normalfall ohne Mailausfall.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
