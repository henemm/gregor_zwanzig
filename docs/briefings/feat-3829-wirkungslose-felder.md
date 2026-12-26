---
spec_file: docs/specs/modules/feat_3829_winner_score_entfernen.md
spec_sha256: d45ef274a3dcfc2010c14a0438538e1d87038ea684fb476ad4febc8126b1d711
spec_frozen_sha256: 05e0f170f21694ce06af9f7c4b42a864f8a3b7887ed2c88014d9523a0a9b7626
---

# PO-Briefing: feat-3829-wirkungslose-felder

- **Spec:** docs/specs/modules/feat_3829_winner_score_entfernen.md
- **Issue:** #3829
- **Erstellt:** 2026-12-26

## Was gebaut wird

Die ungenutzten Felder Gewinner und Punktzahl verschwinden samt Berechnung aus der Orts-Vergleichsantwort, ohne dass sich eine Ausgabe ändert.

## Definition of Done

Vergleichsantwort ohne Gewinner und Punktzahl, alle vier Kanäle zeichengleich zu vorher, Staging-Mail ohne Beanstandung, live auf Produktion.

## Wie geprüft wird

Tests belegen fehlende Felder bei zwei Nutzern und identische Kanalausgaben; unbekannte externe Aufrufer schließt nur das 14-Tage-Zugriffsprotokoll aus.

## Kritische Anmerkungen

- Das Ticket verlangte drei Rückbauten; zwei gespeicherte Felder wurden vom Tech Lead in eigene Tickets (#4022, #4023) ausgelagert, nicht vom PO beschlossen.

## Freigabe-Frage

Ist es in Ordnung, die beiden gespeicherten Felder erst in den Folgetickets #4022 und #4023 zu entfernen statt hier?

## Ampel

Ampel: rot
