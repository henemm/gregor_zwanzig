---
spec_file: docs/specs/modules/feat_3260_s3b1_etappen_pille_vier_stufen.md
spec_sha256: d8abf94345a8e4f6314476dc94b97c677ba487afaf60268db006bb9010d36e2c
spec_frozen_sha256: 1251c9f0ffc8710bcc7da3311a1ceaf95f3fe16a205c2178908a2317f7244360
---

# PO-Briefing: feat-3260-s3b-etappen-pille

- **Spec:** docs/specs/modules/feat_3260_s3b1_etappen_pille_vier_stufen.md
- **Issue:** #3260
- **Erstellt:** 2026-12-02

## Was gebaut wird

Die Etappen-Pille in der App zeigt eine vierte Stufe: Orange mit dem Wort „Kritisch“ (Englisch „Critical“).

## Definition of Done

Eine Etappe mit Stufe Orange zeigt in allen Etappenansichten „Kritisch“ in gut lesbarem Orange, die drei bisherigen Stufen bleiben unverändert.

## Wie geprüft wird

Automatische Tests prüfen Wort, Farbton und Lesbarkeit der Pille; dass echte Wetterdaten Orange auslösen, wird hier nicht nachgewiesen.

## Kritische Anmerkungen

- Nutzer sehen Orange erst mit der Folgescheibe (Bewertung aus der Abo-Ampel); bis dahin ändert sich nichts Sichtbares.
- Trip-Übersicht und Editor-Panel sind nur indirekt getestet, nicht als Gesamtansicht.
- Die Ticket-Nachträge P1 bis P3 konnte ich nicht einsehen; laut Kontext betreffen sie die Folgescheibe.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
