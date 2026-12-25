---
spec_file: docs/specs/fast/fix-3918-ausblick-utc-west.md
spec_sha256: 87f9254d7b95c5b11462c863767c46f0a1e7ff9b68d4f8ce6df57cfdab823e31
spec_frozen_sha256: d6d50b733ec6fbe12467c61d8578d51ae5e3c1222e92f377ec654f84bad2b5d4
---

# PO-Briefing: fix-3918-ausblick-utc-west

- **Spec:** docs/specs/fast/fix-3918-ausblick-utc-west.md
- **Issue:** #3918
- **Erstellt:** 2026-12-25

## Was gebaut wird

Die Ausblickzeile einer Etappe zeigt in Zonen westlich von UTC nur noch Wetter des Etappentags, nicht des Vor- oder Folgetags.

## Definition of Done

Ein Gewitter am Folgetag um 12 Uhr erscheint nicht mehr in der Ausblickzeile; Gewitter am Etappentag bleiben, Zonen östlich von UTC unverändert.

## Wie geprüft wird

Automatische Tests mit echten Wetterdaten prüfen Vortag, Folgetag und Etappentag; die Zustellung einer echten Staging-Mail wird erst danach nachgewiesen.

## Kritische Anmerkungen

- Spec bereinigt zusätzlich den Vortag (Regen 18 Uhr), den das Ticket nicht nannte; gleiche Ursache, gleicher Fix.
- Etappen, die über Ortsmitternacht hinausgehen, zeigen in der Ausblickzeile nur den Starttag; die Spec benennt das nicht.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
