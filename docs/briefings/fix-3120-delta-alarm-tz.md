---
spec_file: docs/specs/modules/fix_3120_delta_alarm_ortszeitzone.md
spec_sha256: 6e073bdeb18ce1e9e7de7ba27fd26040c094bbd0d17b774c9f9f77c803904dc1
spec_frozen_sha256: e794e44619db3e8bfe598fe87d28504b93f547d7b9a866d1af4f8eff6b3f3c60
---

# PO-Briefing: fix-3120-delta-alarm-tz

- **Spec:** docs/specs/modules/fix_3120_delta_alarm_ortszeitzone.md
- **Issue:** #3120
- **Erstellt:** 2026-11-30

## Was gebaut wird

Der Abweichungs-Alarm des Ortsvergleichs zeigt Uhrzeiten in der am Ort eingestellten Zeitzone statt der aus den Koordinaten errechneten.

## Definition of Done

Ein Ort mit eingestellter Zeitzone zeigt in Versand, Vorschau und Test-Alarm auf allen vier Kanälen dieselbe Ortszeit; Orte ohne Einstellung bleiben unverändert.

## Wie geprüft wird

Automatische Tests prüfen die zugestellten Alarmtexte aller vier Kanäle sowie Vorschau, Test-Alarm, Rückfall und Trip-Alarm; die amtlichen Alarme bleiben ungeprüft.

## Kritische Anmerkungen

- Zusatz zum Ticket: Auch der Test-Alarm wird angeglichen, damit er dem echten Alarm entspricht.
- Das Testziel für „Vergleichsbasis" gilt nur, wo der Kanal sie führt; die Anforderung nennt alle Kanäle.
- Das Tagesfenster der amtlichen Ortsvergleich-Alarme nutzt weiter Koordinaten; als Nebenbefund gemeldet, nicht Teil dieses Fixes.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
