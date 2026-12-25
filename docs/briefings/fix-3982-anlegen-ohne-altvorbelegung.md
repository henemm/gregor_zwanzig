---
spec_file: docs/specs/fast/fix-3982-anlegen-ohne-altvorbelegung.md
spec_sha256: 9583f9dcd913802245cd5b83bcede232e88522b09daf69152009e7661f7b36c2
spec_frozen_sha256: e5e579e0df91d3ee3eb8fce782a674b398acd8b51d9368eed4eb7a62c1cd5842
---

# PO-Briefing: fix-3982-anlegen-ohne-altvorbelegung

- **Spec:** docs/specs/fast/fix-3982-anlegen-ohne-altvorbelegung.md
- **Issue:** #3982
- **Erstellt:** 2026-12-25

## Was gebaut wird

Neu angelegte Trips und Orte speichern keine alten, wirkungslosen Bewertungswerte mehr; sichtbar ändert sich nichts.

## Definition of Done

Live geprüft: Neu Angelegtes enthält außer bei Kopien keine Altwerte, Auswahl und Ampel bleiben wie bisher.

## Wie geprüft wird

Automatische Durchläufe prüfen, was beim Anlegen gespeichert wird und dass Altwerte bestehender Einträge erhalten bleiben.

## Kritische Anmerkungen

- Kopien bestehender Orte übernehmen Altwerte weiterhin, wie gewünscht unverändert; alte Einträge werden nicht bereinigt.
- Der Zwei-Nutzer-Test sichert die Trennung; fehlende Altwerte sollen die übrigen Anlege-Tests nachweisen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
