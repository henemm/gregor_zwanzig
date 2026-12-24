---
spec_file: docs/specs/fast/feat-3962-anlegen-ohne-alarme-baustein.md
spec_sha256: 269f25002320c216129e6c5524be1793d53e0876870aa32dec20f894a0aeb058
spec_frozen_sha256: 565d0645953d3a0f0070b6d761538ca397f0a8ad50d2c6971ff4b90a203b530e
---

# PO-Briefing: feat-3962-anlegen-ohne-alarme-baustein

- **Spec:** docs/specs/fast/feat-3962-anlegen-ohne-alarme-baustein.md
- **Issue:** #3962
- **Erstellt:** 2026-12-24

## Was gebaut wird

Beim Anlegen von Trips und Orten verschwindet der alte Alarme-Block unter der Zustellung.

## Definition of Done

Die Zustellung endet am Computer und Handy mit „Stille Stunden“, und alle gewählten Einstellungen werden weiterhin gespeichert.

## Wie geprüft wird

Geprüft werden Anzeige, gespeicherte Einstellungen und Trennung zweier Nutzer; der tatsächliche Alarmversand wird nicht erneut geprüft.

## Kritische Anmerkungen

- Kanalwahl je Wettergröße entfällt auch beim Anlegen; das war für die Zustellung bereits beschlossen.
- Bei Orten entfällt zudem der Hinweis, welche Wettergrößen keinen Alarm auslösen können.
- Der unbenutzte alte Baustein wird erst in einem eigenen Folge-Auftrag gelöscht.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
