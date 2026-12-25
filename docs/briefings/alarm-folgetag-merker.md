---
spec_file: docs/specs/fast/alarm_folgetag_merker.md
spec_sha256: cbd36abb86eb10464c7c5899327aa4fc987516c4b261cda3736c1bcc9b661392
spec_frozen_sha256: 077e0fd6749996ccf25c088a92e96f38db4503c306121a834fdc8cd736a15c60
---

# PO-Briefing: alarm-folgetag-merker

- **Spec:** docs/specs/fast/alarm_folgetag_merker.md
- **Issue:** #3952
- **Erstellt:** 2026-12-25

## Was gebaut wird

Der Farb-Alarm vergleicht am neuen Etappentag mit dem Briefing-Wert dieses Tages statt mit dem Wert vom Vortag.

## Sichtbare Änderung

- **Heute:** Läuft nur das Abend-Briefing, vergleicht der Alarm am nächsten Tag mit dem Vortagswert und bleibt aus.
- **Danach:** Fällt am Tag 2 die Nacht auf −4 °C, während das Briefing −1 °C nannte, kommt der Alarm.
- **Was wegfällt oder schlechter wird:** Nichts.

## Definition of Done

Im Ablauf Abend-Briefing, Alarm Tag 1, Alarm Tag 2 löst der Alarm am zweiten Tag für Nacht und Böen aus.

## Wie geprüft wird

Automatische Ende-zu-Ende-Tests mit echtem Briefing decken alle fünf Kriterien ab; echter Versand auf Staging steht nur in der Abschlussliste.

## Kritische Anmerkungen

- Der Issue-Text war nicht lesbar; geprüft wurde gegen die im Auftrag genannten Soll-Punkte, die alle gedeckt sind.
- Altmerker ganz ohne Datum gelten weiter wie bisher; dort kann der Fehler einmalig bestehen bleiben.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
