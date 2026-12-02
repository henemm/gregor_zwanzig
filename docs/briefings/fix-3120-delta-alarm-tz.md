---
spec_file: docs/specs/modules/fix_3120_delta_alarm_ortszeitzone.md
spec_sha256: 4295def33ba8e7cd446df99008d5f78837f5db713fc1a74bccd6531ded009862
spec_frozen_sha256: 5a474adddc322275a0edeac1b458b88eb4780f0d9bce6bae3c26a4725e6da499
---

# PO-Briefing: fix-3120-delta-alarm-tz

- **Spec:** docs/specs/modules/fix_3120_delta_alarm_ortszeitzone.md
- **Issue:** #3120
- **Erstellt:** 2026-11-30

## Was gebaut wird

Der Abweichungs-Alarm im Ortsvergleich zeigt alle Uhrzeiten in der am Ort eingestellten Zeitzone.

## Definition of Done

Ein Ort mit Zeitzone New York zeigt in allen vier Kanälen, Vorschau und Test-Alarm New-York-Uhrzeiten; ohne Einstellung bleibt alles unverändert.

## Wie geprüft wird

Tests erzeugen echte Alarme für zwei Nutzer und Orte und prüfen die Stunden; echter Live-Versand wird nur auf Staging beobachtet.

## Kritische Anmerkungen

- Zusatzwirkung: Gespeicherte Orts-Zeitzonen greifen nun auch bei Radar- und amtlichen Alarmen; dafür gibt es keinen eigenen Test.
- Umfang sprengt die Dateigrenze: sieben Quelldateien statt fünf, weil zwei weitere Ursachen gefunden wurden.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
