---
spec_file: docs/specs/modules/feat_3260_s2c_uv_alarm_orte.md
spec_sha256: b74ed61d31307808d9247589f411bd965a3f7eb1133f7b5674d37a7d3a59f175
spec_frozen_sha256: 130c2a46e07a03712ce800bb6b115561ef640425facaa3b293d742dc92cd9252
---

# PO-Briefing: feat-3260-s2c-uv-alarm-orte

- **Spec:** docs/specs/modules/feat_3260_s2c_uv_alarm_orte.md
- **Issue:** #3260
- **Erstellt:** 2026-11-30

## Was gebaut wird

Bei Orts-Vergleichen löst der UV-Alarm aus, sobald die Ampel „Alarm ab" erreicht ist, genau wie bei Trips.

## Definition of Done

Steigt der UV-Index bei einem Orts-Vergleich von Grün auf Gelb, erhält der Nutzer auf allen seinen Alarm-Kanälen genau einen Alarm.

## Wie geprüft wird

Automatische Tests spielen echte Alarmläufe inklusive zweier getrennter Nutzer durch; der Editor-Hinweis „nicht alarmfähig" bei UV wird nicht angefasst oder geprüft.

## Kritische Anmerkungen

- Der Editor zeigt bei UV weiter „nicht alarmfähig", obwohl der Alarm nun auslöst; Korrektur folgt in einer späteren Scheibe.
- Stundenwerte im Alarm und E-Mail-Schalter beim Anlegen fehlen bewusst (eigene Scheiben laut Auftrag).
- Issue-Text selbst war mir nicht lesbar; Abgleich erfolgte gegen die Zusammenfassung im Kontext-Dokument.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
