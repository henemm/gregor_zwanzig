---
spec_file: docs/specs/modules/fix_2924_alarm_mail_schriftgroesse.md
spec_sha256: 1096284ce605bca6d9150550dcee425e8c4962eb4c7cd8da45a28c56e0438a33
spec_frozen_sha256: 293ca9619d1bca6cf3fa9a9815686f4da861dbf0eaae808b2385561a8370ccf4
---

# PO-Briefing: fix-2924-alarm-mail-schrift

- **Spec:** docs/specs/modules/fix_2924_alarm_mail_schriftgroesse.md
- **Issue:** #2924
- **Erstellt:** 2026-11-28

## Was gebaut wird

Cooldown-Hinweis und Fußzeile der Regen-Alarm-Mail erscheinen auf dem iPhone in normaler, nicht mehr überdimensionierter Schrift.

## Definition of Done

Hinweiskasten (14 px) und Fußzeile (13 px) tragen feste Größen, Mailtexte, SMS und Telegram bleiben identisch, Staging-Mail ist geprüft.

## Wie geprüft wird

Automatische Tests prüfen die ausgelieferte Mail-Form in Deutsch und Englisch; das tatsächliche Aussehen auf einem iPhone wird nicht getestet.

## Kritische Anmerkungen

- Nur die ausgelieferte Schriftgröße wird geprüft, nicht die Darstellung im iPhone-Mailprogramm; Behebung bleibt bis zu deiner Sichtung unbestätigt.
- Über den gemeldeten Hinweis hinaus werden Fußzeile und iPhone-Autovergrößerung angepasst; die kleinen Datenzeilen bleiben unverändert.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
