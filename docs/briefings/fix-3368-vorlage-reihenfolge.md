# PO-Briefing: fix-3368-vorlage-reihenfolge

- **Spec:** docs/specs/modules/fix_3368_vorlage_reihenfolge.md
- **Issue:** #3368
- **Erstellt:** 2026-11-30

## Was gebaut wird

„Vorlage übernehmen“ im Hub übernimmt auch die Reihenfolge der Größen aus der Vorlage, bei Trips und Orts-Vergleichen.

## Definition of Done

Nach „Vorlage übernehmen“ und Speichern stehen die Größen in Speicherung und Mail in Vorlagen-Reihenfolge, auch bei eigener Liste.

## Wie geprüft wird

Automatische Tests prüfen Trip und Orts-Vergleich samt Mail-Reihenfolge; „Zurücksetzen“ ist nicht eigens getestet, Anzeige im Browser ebenfalls nicht.

## Kritische Anmerkungen

- Zusatz: „Zurücksetzen“ ändert die Reihenfolge ebenfalls; die PO-Entscheidung nennt nur „Vorlage übernehmen“, kein Kriterium, kein Test.
- Orts-Vergleich: Bei Vorlagenwechsel ändert sich die gespeicherte Folge; eine Testreferenz wurde von Hand angepasst, ohne eigenes Kriterium.

## Freigabe-Frage

Soll auch „Zurücksetzen“ die Reihenfolge der Vorlage wiederherstellen, obwohl nur „Vorlage übernehmen“ entschieden wurde?

## Ampel

Ampel: rot
