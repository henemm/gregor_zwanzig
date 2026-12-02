---
spec_file: docs/specs/modules/feat_3260_s2d_orte_alarm_roh_einfach.md
spec_sha256: 838cb5c8890367b47c7668faf0718716bacfbf025a4a623b1413bd49b2a6a0f3
spec_frozen_sha256: 967408cf20aaf1834436d7fd9fc79744046a82852a997891ed8154eccbd2a49e
---

# PO-Briefing: feat-3260-s2d-orte-alarm-roh-einfach

- **Spec:** docs/specs/modules/feat_3260_s2d_orte_alarm_roh_einfach.md
- **Issue:** #3260
- **Erstellt:** 2026-12-01

## Was gebaut wird

Der Alarm eines Orts-Vergleichs zeigt Wind in den Stundenzeilen als Ampelpunkt oder Zahl, je nach Einstellung für E-Mail bzw. Telegram.

## Definition of Done

Mit Wind auf „Einfach" zeigt die Alarm-Mail den Ampelpunkt, mit „Roh" die Zahl; Telegram folgt seiner eigenen Einstellung, ohne Einstellung bleibt alles unverändert.

## Wie geprüft wird

Automatische Tests lösen echte Alarme aus, prüfen Mail, Telegram, SMS, zwei Nutzer, Vorschau und Trip-Alarm; Staging-Nachweis folgt danach.

## Kritische Anmerkungen

- Überholt bewusst die frühere PO-Entscheidung vom 21.10. („Orts-Alarm immer roh"), laut Ticket ausdrücklich so gewollt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
