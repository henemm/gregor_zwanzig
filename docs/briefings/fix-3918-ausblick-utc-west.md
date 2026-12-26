---
spec_file: docs/specs/fast/fix-3918-ausblick-utc-west.md
spec_sha256: 892c4946ddbb919f61770a27ae51a31d882760c7256abf37043bc4168a8aa121
spec_frozen_sha256: f72e77f61d5e9fb183f1c791d10ccb31ae45d34024a114edc5bf86f1300c1666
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
