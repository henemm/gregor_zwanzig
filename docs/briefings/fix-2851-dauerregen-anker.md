---
spec_file: docs/specs/modules/fix_2851_dauerregen_ein_alarm.md
spec_sha256: 09e82e96ed7e37b7890b8659f53d3d2d114e7fc39244f9e737a8fb152a100c84
spec_frozen_sha256: 2c2d07fb3dd56ed0235b2e79b8505d2bd819747257d2c20e1576d2b07cb00099
---

# PO-Briefing: fix-2851-dauerregen-anker

- **Spec:** docs/specs/modules/fix_2851_dauerregen_ein_alarm.md
- **Issue:** #2851
- **Erstellt:** 2026-11-30

## Was gebaut wird

Bei Dauerregen über drei Stunden kommt nur noch ein Radar-Alarm, in Trip und Ortsvergleich, auf allen Kanälen.

## Definition of Done

Vier Stunden Dauerregen lösen in Trip und Ortsvergleich genau einen Alarm aus; Neubeginn nach über drei Stunden Pause und Verschärfung alarmieren weiterhin.

## Wie geprüft wird

Echte Testläufe zählen die gesendeten Alarme in Trip und Ortsvergleich je Anforderung; die einzelnen Kanäle werden nicht separat getestet.

## Kritische Anmerkungen

- Bei selbst gewählter Sperrzeit ab drei Stunden kann weiterhin ein zweiter Alarm kommen; bewusst ausgeklammert und dokumentiert.
- Nach einem Briefing kann derselbe Dauerregen erneut gemeldet werden; bestehendes Verhalten, nicht Teil dieser Änderung.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
