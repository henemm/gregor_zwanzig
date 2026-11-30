---
spec_file: docs/specs/modules/feat_3585_s1_deviation_alert_validator.md
spec_sha256: fe17eeebc827c7fbb15a76e96247bf4429fe91cdc6214c6a2b6d5dfb396f5b90
spec_frozen_sha256: b3cea928e12ab048869bc6385d126792b004dfb25f4627a65d9ae19d51ea29e2
---

# PO-Briefing: feat-3585-alarm-mail-soll

- **Spec:** docs/specs/modules/feat_3585_s1_deviation_alert_validator.md
- **Issue:** #3585 (Scheibe #3625)
- **Erstellt:** 2026-11-30

## Was gebaut wird

Ein Prüfer, der Abweichungs-Alarm-Mails automatisch gegen die Einstellung des Nutzers prüft: Form, Ampelfarbe, Stundenzeilen und enthaltene Ereignisse.

## Definition of Done

Der Prüfer lehnt Alarm-Mails mit falscher Form, Farbe, Struktur oder fremdem Ereignis ab, besteht gute Mails und besteht nie stillschweigend bei fremdem Mailtyp.

## Wie geprüft wird

Tests mit echten, absichtlich verfälschten Alarm-Mails für Trip und Orte; nicht nachgewiesen wird hier eine echt zugestellte Staging-Mail.

## Kritische Anmerkungen

- Orte-Alarm wird nur gegen heutiges Verhalten (immer Roh) geprüft; die geplante Roh/Einfach-Wahl (#3260) muss später nachgezogen werden.
- Echte Staging-Zustellung, Radar-/Warn-Mails und Renderer-Gate folgen erst in den Scheiben S2 bis S4.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
