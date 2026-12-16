---
spec_file: docs/specs/modules/fix_3874_schnee_zusatzabruf_frist.md
spec_sha256: 0cc07184bfce56edd2047caa175b64633f41e8df2e30ceb57d98932d5623c7c3
spec_frozen_sha256: 7e1dcbf273fc886f85048c2a97fe480695f886bbae225bbbc42c5dc2fb0e064c
---

# PO-Briefing: fix-3874-schnee-zusatzabruf-frist

- **Spec:** docs/specs/modules/fix_3874_schnee_zusatzabruf_frist.md
- **Issue:** #3874
- **Erstellt:** 2026-12-16

## Was gebaut wird

Hängt der österreichische Schneedienst, wartet der Versand höchstens kurz und lässt die Schneehöhe weg, statt minutenlang zu blockieren.

## Definition of Done

Bei hängendem Schneedienst kommt die Vorhersage ohne Schneehöhe nach höchstens 12 Sekunden, und ein Orte-Versand mit Alpen-Ort wird auf Staging zugestellt.

## Wie geprüft wird

Automatische Tests mit lokalem, hängendem oder antwortendem Testserver belegen Frist, Pause und Normalfall; den echten Schneedienst prüfen sie nicht.

## Kritische Anmerkungen

- Zusatz: Das Staging-Prüfwerkzeug wartet künftig 330 statt 60 Sekunden; im Ticket nicht verlangt, ohne Wirkung auf Nutzer.
- Der dritte Zeitüberschreitungs-Fall ist laut Ticket nicht einzeln belegt; die Ursache bleibt dort Annahme.
- Nach einem Ausfall fehlt die Schneehöhe bis zu 60 Sekunden länger.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
