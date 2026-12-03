---
spec_file: docs/specs/modules/feat_3706_telegram_kurzform_zeilen.md
spec_sha256: 54bfadc62455dcedeeb966f0d50733aee679452fb3f0e3987a5dba4b2559d28a
spec_frozen_sha256: 4df7d4b492b244c396dce3d436281bd549cdd0d3da294b7f392e8d36097302ff
---

# PO-Briefing: feat-3706-kurzform-zeilen

- **Spec:** docs/specs/modules/feat_3706_telegram_kurzform_zeilen.md
- **Issue:** #3706
- **Erstellt:** 2026-12-03

## Was gebaut wird

Die Telegram-Kurzform zeigt denselben Inhalt wie die SMS, aber ein Wertepaar je Zeile und je Ort ein Block.

## Definition of Done

Alle Telegram-Kurzform-Nachrichten erscheinen mehrzeilig, und ohne Umbrüche gelesen entsprechen sie der SMS Zeichen für Zeichen, während SMS, E-Mail und Langform unverändert bleiben.

## Wie geprüft wird

Automatische Tests vergleichen für jede Nachrichtenart Telegram-Kurzform und SMS und prüfen die Zeilenregeln; die Optik selbst beurteilen sie nicht.

## Kritische Anmerkungen

- Vor Freigabe der neuen Telegram-Beispieltexte legt Claude dir je Teilauslieferung eine Vorher/Nachher-Vorschau vor; das ist ein späterer Entscheidungspunkt.
- Im Trip-Briefing gibt es nur einen Kopf, also keine Leerzeilen-Blöcke; Blöcke entstehen nur bei Orten und Alarmen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
