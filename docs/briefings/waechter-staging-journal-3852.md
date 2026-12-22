---
spec_file: docs/specs/modules/warnquellen_zonenabdeckung.md
spec_sha256: 34fc8ba2a3c92f40a6a3dfb0b51c04e3142c87767052b5f19fe617f8a665637a
spec_frozen_sha256: 0be9ff0467b2973746b461cedd6d5acf8843d1ef61062e0d152bec7dae184f94
---

# PO-Briefing: waechter-staging-journal-3852

- **Spec:** docs/specs/modules/warnquellen_zonenabdeckung.md
- **Issue:** #3852
- **Erstellt:** 2026-12-13

## Was gebaut wird

Vor der Auslieferung prüfen ein Test und eine Live-Abfrage des DWD-Warnfeeds, ob alle Warnzonen bekannt sind.

## Definition of Done

Die Live-Abfrage meldet gegen den echten DWD-Feed keinen Fehler, und eine unbekannte Warnzone verhindert nachweislich die Auslieferung.

## Wie geprüft wird

Tests belegen Erkennung und Blockade an echter Aufzeichnung; nicht belegt ist Schutz für andere Warnquellen, deren Server Staging sperrt.

## Kritische Anmerkungen

- Abweichung: Ticket verlangt Auswertung des Staging-Journals; Spec verwirft das, weil Staging echte Warnquellen sperrt, und baut Test plus Live-Abfrage.
- Bei Netzfehler der Live-Abfrage wird nur gewarnt, nicht blockiert.

## Freigabe-Frage

Soll statt der verlangten Staging-Journal-Auswertung die Kombination aus Offline-Test und Live-Abfrage des DWD-Feeds umgesetzt werden?

## Ampel

Ampel: rot
