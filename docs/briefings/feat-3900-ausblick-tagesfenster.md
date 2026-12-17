---
spec_file: docs/specs/modules/orte_ausblick_tagesfenster_vollstaendig.md
spec_sha256: ca94cb05ed396072544edd95be6df679b5ee6628318c9e1895044cbf1462ba86
spec_frozen_sha256: d14f33bfa3ecd38a15d589a8506b3eba9d153babda6ddb9c5bee402006113ddc
---

# PO-Briefing: feat-3900-ausblick-tagesfenster

- **Spec:** docs/specs/modules/orte_ausblick_tagesfenster_vollstaendig.md
- **Issue:** #3900 und #3901
- **Erstellt:** 2026-12-17

## Was gebaut wird

Der 3-Tages-Ausblick im Orte-Bericht rechnet nur im eingestellten Tagesfenster und zeigt keine angebrochenen Tage mehr als vollständig.

## Definition of Done

Abendgewitter erscheint, Nachtwerte verfälschen nichts, fehlende Stunden kommen aus einem anderen Modell, belegt per echt zugestelltem Telegram- und Mail-Bild.

## Wie geprüft wird

Automatische Tests über alle vier Darstellungen und den Wetterabruf sowie ein Staging-Bild; der 18-Uhr-Versand wird nicht gesondert untersucht.

## Kritische Anmerkungen

- Ticket verlangt PO-Vorlage, falls keine Ergänzung möglich ist; die Spec lässt den Tag stattdessen einfach entfallen, ohne PO-Entscheidung.
- Die offene Frage im Ticket, ob der 18-Uhr-Versand betroffen ist, bleibt ungeklärt.

## Freigabe-Frage

Soll ein nicht ergänzbarer, angebrochener Tag ganz entfallen, oder lieber mit Kennzeichnung (zum Beispiel "bis 7 Uhr") angezeigt werden?

## Ampel

Ampel: rot
