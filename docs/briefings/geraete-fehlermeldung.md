---
spec_file: docs/specs/fast/geraete-fehlermeldung.md
spec_sha256: cb196a727f66c085ddfec0d3d3cb5e9d545be281dd412719956932063dd95603
spec_frozen_sha256: c5b9b87f7adefad4df4e556e99d131f7e2f1e24f134fc9948385e9b0a7ba8685
---

# PO-Briefing: geraete-fehlermeldung

- **Spec:** docs/specs/fast/geraete-fehlermeldung.md
- **Issue:** #4135
- **Erstellt:** 2026-12-28

## Was gebaut wird

Die App meldet Fehler und Hänger des Geräts ohne Inhalte an den eigenen Dienst.

## Definition of Done

Tests und CI sind grün, auf Staging legt ein angemeldeter Aufruf Zeilen unter dem eigenen Nutzer ab, anonym wird abgewiesen, Prod ist ausgeliefert.

## Wie geprüft wird

Automatische Tests belegen Ablage je Nutzer, Ablehnung ungültiger Pakete und fehlende Inhalte; echte Geräte-Hänger prüft nur die Staging-Abnahme.

## Kritische Anmerkungen

- Die Anzeige im Konto und ein Auswertungsskript fehlen bewusst; die Meldungen sind vorerst nur in der Nutzerdatei lesbar.
- Das Löschen der Datei beim Konto-Löschen hat keinen eigenen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
