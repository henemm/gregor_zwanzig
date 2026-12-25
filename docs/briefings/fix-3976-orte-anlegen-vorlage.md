---
spec_file: docs/specs/fast/fix-3976-orte-anlegen-vorlage.md
spec_sha256: 29c65724ef1b7f9d9d50153069d44cbc04f931c19867ea35e43ce21ef1632fe3
spec_frozen_sha256: fd056d442aa86c3353369d91dd9e39ad60346a992cd3963d2ce75785641d4858
---

# PO-Briefing: fix-3976-orte-anlegen-vorlage

- **Spec:** docs/specs/fast/fix-3976-orte-anlegen-vorlage.md
- **Issue:** #3976
- **Erstellt:** 2026-12-25

## Was gebaut wird

Neu angelegte Orte starten beim Wetter mit der gewählten Vorlage statt mit allen Wettergrößen.

## Sichtbare Änderung

- **Heute:** Beim Anlegen von Orten sind alle Wettergrößen eingeschaltet; die Vorlage „Allgemein“ meldet sofort „15 Abweichungen“.
- **Danach:** „Allgemein“ zeigt „unverändert“. Auch „Mit Standardwerten speichern“ speichert genau diese Auswahl. Bestehende Orte bleiben, wie sie sind.
- **Was wegfällt oder schlechter wird:** Neue Orte haben nicht mehr automatisch alle Größen eingeschaltet. Lässt sich die Vorlage beim Speichern nicht laden, wird nichts angelegt, ohne sichtbare Fehlermeldung.

## Definition of Done

Neue Orte zeigen bei „Allgemein“ „unverändert“ und werden mit genau dieser Auswahl gespeichert, am Handy und Computer.

## Wie geprüft wird

Tests prüfen Anzeige, Speichern, eigene Auswahl und Kopien; die Trennung zweier Nutzer wird auf der Testumgebung geprüft.

## Kritische Anmerkungen

- Eingeschaltet werden nur Vorlagengrößen, die ein Orte-Briefing ausgeben kann, nicht zwingend alle.
- Beim Ladefehler nennt der Testplan nicht, dass Eingaben stehen bleiben und erneutes Speichern klappt.
- Wirkungslose Vorbelegungen aus dem Issue bleiben vorerst; Einordnung als eigenes Issue erfolgt später.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
