---
spec_file: docs/specs/modules/feat_3909_gewitter_teilausfall_kennzeichnen.md
spec_sha256: 79b2646b6f061d758e16f1d0bdca55aff76df00a99a9860ca9e03c87c8130ac9
spec_frozen_sha256: 2989d750d8810d10839bb1077a19789d6dc707328d8a31c40b674c76e6a5c24a
---

# PO-Briefing: gewitter-luecken-kennzeichnen-3909

- **Spec:** docs/specs/modules/feat_3909_gewitter_teilausfall_kennzeichnen.md
- **Issue:** #3909
- **Erstellt:** 2026-12-18

## Was gebaut wird

Fehlen Gewitterdaten nur für einzelne Stunden oder Tage, zeigt der Bericht dort ein Fragezeichen und, in Mail und Telegram, einen Hinweissatz.

## Definition of Done

Auf Staging zeigen echte Trip- und Orte-Mails bei erzwungenem Teilausfall genau an den betroffenen Stunden ein Fragezeichen samt Satz, alle Kanäle gleich.

## Wie geprüft wird

Tests je Anforderung über die echten Anbieter und Ausgaben, dazu Staging-Mail-Prüfung; nicht geprüft wird die Reichweite des Modells (#3908).

## Kritische Anmerkungen

- Zusatz: Das Betriebsjournal bucht Teilausfall als eigenen Ausgang „partial“, ohne neuen Alarm.
- Folgetage zeigen nur das Wochentagskürzel, keine Uhrzeiten.
- Ankunftsstunde: Fragezeichen nur, wenn beide zusammengeführten Stunden Lücke sind; so festgelegt und getestet.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
