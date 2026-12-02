---
spec_file: docs/specs/fast/fix-3643-probe-utc-tag.md
spec_sha256: 966c81cd441fe29acea6acc4650e8aa66358e6b158a1347a95bf946c3e178d94
spec_frozen_sha256: 6525bee735672347d6476de18386192b5b45f4a400fdd5980e579457f899a0a1
---

# PO-Briefing: fix-3643-probe-utc-tag

- **Spec:** docs/specs/fast/fix-3643-probe-utc-tag.md
- **Issue:** #3643
- **Erstellt:** 2026-12-01

## Was gebaut wird

Ein Test in der Testsuite wird repariert, damit er nachts nicht mehr zufällig rot wird; Nutzer merken nichts.

## Definition of Done

Der Test ist grün, sowohl in der Standard-Zeitzone als auch in einer Zeitzone, die einen Kalendertag hinter der Weltzeit liegt.

## Wie geprüft wird

Der Test läuft in beiden Zeitzonen-Einstellungen; er weist nicht nach, dass die CI künftig nachts stabil bleibt, nur für diesen Test.

## Kritische Anmerkungen

- Das Issue vermutete einen Wettlauf; die Spec belegt stattdessen einen Zeitzonenfehler im Test. Der Wetterabruf bleibt unverändert.
- Der zweite genannte Fehllauf scheiterte an anderen Tests (Telegram) und wird hier nicht behoben.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
