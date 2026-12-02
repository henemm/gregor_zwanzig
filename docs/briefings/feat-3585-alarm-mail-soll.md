---
spec_file: docs/specs/modules/feat_3585_s1_deviation_alert_validator.md
spec_sha256: 05a628ccea058a60b03beb719f879b9a30a09d7b50766c1672af8684f711ae01
spec_frozen_sha256: 48e7e3bc8605a3b6075b7e25bd5dd47c237d835a518ef7fcc47ea4690290359e
---

# PO-Briefing: feat-3585-alarm-mail-soll

- **Spec:** docs/specs/modules/feat_3585_s1_deviation_alert_validator.md
- **Issue:** #3625 (Teil von Epic #3585)
- **Erstellt:** 2026-12-01

## Was gebaut wird

Ein Prüfer lehnt falsche Abweichungs-Alarm-Mails ab, indem er Form, Ampelfarbe, Stundenzeilen und Ereignisse gegen die Einstellung abgleicht.

## Definition of Done

Der Prüfer weist verfälschte Alarm-Mails ab, besteht gute Mails und besteht bei fremdem Mailtyp oder fehlender Mail nie.

## Wie geprüft wird

Tests mit echten, absichtlich verfälschten Alarm-Mails für Trip und Orte; eine echt zugestellte Staging-Mail wird hier nicht nachgewiesen.

## Kritische Anmerkungen

- Ursprungsanfrage (Issue-Text) lag nicht vor; Abgleich nur gegen das Kontext-Dokument, nicht wörtlich gegen das Ticket.
- Ereignisse folgen jetzt der Ampel-Alarmfähigkeit statt den Alarmregeln; Kontext-Dokument nannte noch Alarmregeln (nach Messung bewusst geändert).
- Orte-Alarm wird nur gegen heutiges Verhalten (immer Roh) geprüft; spätere Roh/Einfach-Wahl (#3260) muss nachgezogen werden.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
