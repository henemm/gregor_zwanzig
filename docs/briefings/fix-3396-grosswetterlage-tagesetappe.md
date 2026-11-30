---
spec_file: docs/specs/modules/fix_3396_grosswetterlage_tagesetappe.md
spec_sha256: 9f900a951b97344c76ded4a160adaf66f8c816db6862630283773f38b683f449
spec_frozen_sha256: f72d9dd4884f98faec5ad6b05c7fdd9786ee913ab049d8b272e14d3272307633
---

# PO-Briefing: fix-3396-grosswetterlage-tagesetappe

- **Spec:** docs/specs/modules/fix_3396_grosswetterlage_tagesetappe.md
- **Issue:** #3396
- **Erstellt:** 2026-11-30

## Was gebaut wird

Die Trip-Mail zeigt die Großwetterlage bei eingeschaltetem Schalter auch bei normalen Tagesetappen, sofern Folge-Etappen existieren.

## Definition of Done

In einer echt zugestellten Staging-Mail einer Tagesetappe erscheint der Wetterlage-Block auf Deutsch und Englisch, alle Prüfungen sind grün, Produktion läuft fehlerfrei.

## Wie geprüft wird

Automatische Tests belegen jede Anforderung samt Randfällen; die Mail-Darstellung selbst prüft nur die Staging-Mail, nicht die Tests.

## Kritische Anmerkungen

- Bei ausgeschaltetem Ausblick kostet die Wetterlage bis zu 3 zusätzliche Wetterabrufe; die frühere Vorgabe "keine Abrufe" entfällt dort.
- Weit entfernte Tage haben niedrigere Sicherheit; WECHSELHAFT und FRAGIL erscheinen künftig häufiger. Gewollt und dokumentiert.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
