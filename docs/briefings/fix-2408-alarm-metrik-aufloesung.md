---
spec_file: docs/specs/modules/alert_metric_resolution.md
spec_sha256: ebed39c7ae60867dec9321b725ee4be67244d1a55a347b72cc65366a4433c646
spec_frozen_sha256: af7be6347ab6cd300393b01f934db083fe0f083b39d4223ad0858203a6516222
---

# PO-Briefing: fix-2408-alarm-metrik-aufloesung

- **Spec:** docs/specs/modules/alert_metric_resolution.md
- **Issue:** #2408
- **Erstellt:** 2026-11-30

## Was gebaut wird

Alarme gehen auch bei einem unbekannten Messwert-Feld noch raus, statt komplett zu scheitern; Kältealarme behalten ihre richtige Bezeichnung.

## Definition of Done

Alle Tests grün, eine echte Alarm-Mail auf Staging kommt korrekt an, Produktion ist ausgerollt und das Issue geschlossen.

## Wie geprüft wird

Automatische Tests belegen Auslassen unbekannter Felder, Zustellung amtlicher Warnungen und keine leere Mail; jeder Kanal wird nicht einzeln getestet.

## Kritische Anmerkungen

- Unbekannte Ereignisse werden für den Wanderer still ausgelassen und stehen nur im Betreiber-Log (dokumentierte Einschränkung).
- Zusatz zum Ticket: Bleibt nichts Auflösbares übrig, wird bewusst kein Alarm gesendet; amtliche Warnungen kommen separat an.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
