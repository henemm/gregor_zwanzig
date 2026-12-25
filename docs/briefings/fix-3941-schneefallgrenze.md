---
spec_file: docs/specs/fast/fix-3941-schneefallgrenze.md
spec_sha256: 80639db90319941ee305cce62e4dedcaca9e7cc30a9652c9008207497fd5e94c
spec_frozen_sha256: edcf052465d5cb167f531d9dd54a3262b567e72cc67f0b037e09f4a1504bdbbf
---

# PO-Briefing: fix-3941-schneefallgrenze

- **Spec:** docs/specs/fast/fix-3941-schneefallgrenze.md
- **Issue:** #3941
- **Erstellt:** 2026-12-25

## Was gebaut wird

Wer die Schneefallgrenze wählt, sieht in Nachrichten für Alpen und Korsika endlich eine Höhe statt „–“.

## Definition of Done

Auf Staging zeigen E-Mail, Telegram, SMS und Premium-SMS für Trip und Orte-Vergleich eine Höhe in Metern, die Ampelfarbe ist in der Mail sichtbar.

## Wie geprüft wird

Automatische Tests mit aufgezeichneten Wetterantworten belegen Wert, Nachfüllen und Randfälle; die echten Nachrichten in vier Kanälen werden erst auf Staging belegt.

## Kritische Anmerkungen

- Wo nur das ECMWF-Modell liefert (außerhalb der Abdeckung des Deutschen Wetterdienstes), bleibt „–“, die Auswahl wird trotzdem angeboten.
- Ihre Quelle ist der Deutsche Wetterdienst statt GeoSphere; Trip-Mails zeigen dann dessen Werte.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
