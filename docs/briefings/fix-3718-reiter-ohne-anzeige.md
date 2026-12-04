---
spec_file: docs/specs/modules/fix_3718_reiter_grundauswahl_ohne_anzeige.md
spec_sha256: f5c46c1c71b598a54ea53b678cb3d14bcfd258042af712a5578a3c78f3261775
spec_frozen_sha256: 11a0a259f9db3fbc09026aea3f49ebf815656389710b607be3f26a861a509262
---

# PO-Briefing: fix-3718-reiter-ohne-anzeige

- **Spec:** docs/specs/modules/fix_3718_reiter_grundauswahl_ohne_anzeige.md
- **Issue:** #3718
- **Erstellt:** 2026-12-04

## Was gebaut wird

Trips ohne eigene Anzeige-Einstellung zeigen im Reiter Wetter dieselben Größen wie in Karte und Mail.

## Definition of Done

Reiter, Karte und Mail zeigen für solche Trips gleiche Größen, Öffnen speichert nichts, die Testausnahme ist entfernt, Staging-Abnahme und Prod-Selbsttest bestanden.

## Wie geprüft wird

Automatische Tests vergleichen Reiter und Mail je Fall, prüfen Speichern und Nutzertrennung; die Anzeige auf Staging wird nur manuell abgenommen.

## Kritische Anmerkungen

- Zusatz zum Ticket: Speichern im Reiter ändert nur eine Größe, und der Reiter fällt bei Serverfehler nicht auf Standard zurück.
- Bekannte Lücke #3776: Profil "summer_trekking" fällt still auf "allgemein"; Reiter bleibt trotzdem gleich zur Mail.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
