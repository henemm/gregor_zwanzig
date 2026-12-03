---
spec_file: docs/specs/modules/feat_3706_telegram_kurzform_zeilen.md
spec_sha256: 0e948c212cfe35293d013825e7671929a1a253dd872dfd16304dbc0e50949f73
spec_frozen_sha256: b650c947cd87b4840a6b407ae8f8e1bb652c63df7a2dc7e713b4c288cddc384b
---

# PO-Briefing: feat-3706-kurzform-zeilen

- **Spec:** docs/specs/modules/feat_3706_telegram_kurzform_zeilen.md
- **Issue:** #3706
- **Erstellt:** 2026-12-03

## Was gebaut wird

Die Telegram-Kurzform des Trip-Briefings zeigt jedes Wertepaar in eigener Zeile, inhaltlich identisch zur SMS.

## Definition of Done

Das Trip-Briefing erscheint in der Telegram-Kurzform mehrzeilig und ergibt nach Zusammenziehen der Umbrüche exakt den SMS-Text; alle SMS bleiben unverändert.

## Wie geprüft wird

Echte Briefing-Läufe prüfen Gleichheit mit der SMS, Zeilenaufteilung und Kürzung; Orte-Briefing, Alarme und amtliche Warnungen werden hier nicht geprüft.

## Kritische Anmerkungen

- Ticket verlangt alle Textarten; geliefert wird nur das Trip-Briefing, der Rest folgt in drei Folge-Tickets.
- Die neue Telegram-Optik braucht noch deine Vorher-nachher-Vorschau-Freigabe, bevor sie ausgeliefert wird.

## Freigabe-Frage

Soll #3706 nur das Trip-Briefing liefern, während Orte-Briefing, Alarme und amtliche Warnungen als #3758, #3759, #3760 folgen?

## Ampel

Ampel: rot
