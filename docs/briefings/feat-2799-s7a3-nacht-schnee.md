---
spec_file: docs/specs/modules/feat_2799_s7a3a_schneehoehe.md
spec_sha256: 3d52e090b95e66356208b569f18f05e7c49d46e215d715fcddb1bf152ad214cc
spec_frozen_sha256: 4c552704ac54bc372ff00b52cc342ff2c1cc20ff3bf2e20c533f3a38b0d53eca
---

# PO-Briefing: feat-2799-s7a3-nacht-schnee

- **Spec:** docs/specs/modules/feat_2799_s7a3a_schneehoehe.md
- **Issue:** #2799
- **Erstellt:** 2026-11-28

## Was gebaut wird

Die Schneehöhe wird nach der Vorlagen-Ampel gefärbt, in E-Mail, Telegram, SMS und Premium-SMS gleich.

## Definition of Done

In Skitouren-Vorlage erscheinen 25 cm Schnee in allen vier Kanälen orange, in der Vorlage Allgemein bleibt die Schneehöhe neutral.

## Wie geprüft wird

Automatische Tests je Kanal und mit zwei Nutzern, dazu Mail-Prüfer auf Staging; Alarme bei Schnee sind bewusst nicht enthalten.

## Kritische Anmerkungen

- Nacht-Tiefsttemperatur fehlt hier: Aufnahme folgt später, braucht Ihre Entscheidung zu einer neuen Pille; Issue bleibt offen.
- SMS zeigt bei Skitouren und Wintersport bei grüner Schneehöhe nur noch "SD-" statt des Werts (Formatentscheid delegiert).
- Nacht-Tiefsttemperatur ist im Orte-Vergleich gar nicht wählbar; die Gesamt-Spec behauptete das Gegenteil.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
