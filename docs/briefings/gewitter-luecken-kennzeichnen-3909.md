---
spec_file: docs/specs/modules/feat_3909_gewitter_teilausfall_kennzeichnen.md
spec_sha256: 79f0a7baa0d8bee120943e07a294065d9d1467c2d85bbfd2c72f6580f6989dc9
spec_frozen_sha256: 8ce5c9a00eed120770348c4542bc952d7a3c6be2ecd15b6d0cc52802c721c1bf
---

# PO-Briefing: gewitter-luecken-kennzeichnen-3909

- **Spec:** docs/specs/modules/feat_3909_gewitter_teilausfall_kennzeichnen.md
- **Issue:** #3909
- **Erstellt:** 2026-12-18

## Was gebaut wird

Fehlen Gewitterdaten nur für einzelne Stunden oder Tage, zeigt der Bericht dort ein Fragezeichen, in Mail und Telegram zusätzlich einen Hinweissatz.

## Definition of Done

Auf Staging zeigen echte Trip- und Orte-Mails bei erzwungenem Teilausfall genau an den betroffenen Stunden ein Fragezeichen samt Satz, alle Kanäle gleich.

## Wie geprüft wird

Tests je Anforderung über die echten Anbieter und Ausgaben, dazu Staging-Mail-Prüfung; nicht geprüft wird die Reichweite des Modells (#3908).

## Kritische Anmerkungen

- Zusatz: Das Betriebsjournal bucht Teilausfall als eigenen Ausgang „partial“; er löst keinen Ausfall-Alarm aus, auch in der Go-Auswertung nicht.
- SMS und Premium-SMS zeigen nur das Fragezeichen, nie den Hinweissatz; Folgetage nur als Wochentagskürzel.
- Ankunftsstunde: Fragezeichen nur, wenn beide zusammengeführten Stunden Lücke sind; so festgelegt und getestet.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
