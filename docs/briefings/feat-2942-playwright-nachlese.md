---
spec_file: docs/specs/modules/feat_2942_playwright_nachlese.md
spec_sha256: ce3b98c3bfccf17b44becb107bd0e0c82d0ff0ca3cee027a2592bd608cf6ddc6
spec_frozen_sha256: f5feab0ed22ff3533b630a010e65e7df63355cc6abe190d5d6134e276f90a268
---

# PO-Briefing: feat-2942-playwright-nachlese

- **Spec:** docs/specs/modules/feat_2942_playwright_nachlese.md
- **Issue:** #2942
- **Erstellt:** 2026-12-01

## Was gebaut wird

Tote und defekte Browser-Testfälle werden bereinigt; die Zusammenlegung der Test-Konfigurationen folgt separat.

## Definition of Done

Bereinigte Testdateien liegen vor, der neue Prüftest ist grün, die Auflistung der Browser-Tests läuft fehlerfrei, Folge-Ticket ist verlinkt.

## Wie geprüft wird

Ein Dateiprüftest belegt die Entfernung der toten Stellen; ob die Browserfälle gegen Staging laufen, wird nicht nachgewiesen, nur ihre Auflistung.

## Kritische Anmerkungen

- Punkt 1 des Tickets (Config-Zusammenlegung) ist nach #3663 ausgelagert; der PO hat das nicht entschieden.
- Prüfungen sind überwiegend Dateiinhalt-Checks, kein Lauf der bereinigten Browserfälle.

## Freigabe-Frage

Darf die Config-Zusammenlegung aus #2942 in das Folge-Ticket #3663 wandern, sodass hier nur Punkte 2 bis 4 geliefert werden?

## Ampel

Ampel: rot
