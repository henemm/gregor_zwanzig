---
spec_file: docs/specs/modules/fix_3510_wsw_umbruch_griffe.md
spec_sha256: 6465ef8664e5ac097ffef4a7d3906f6743f4ecad8b94f421433ee4a45ecbd7e0
spec_frozen_sha256: 7703bf30ca6e88d9de36f6e9cb08c5ad89e1a974dc7cefb91a5f703422749c33
---

# PO-Briefing: fix-3510-wsw-umbruch-griffe

- **Spec:** docs/specs/modules/fix_3510_wsw_umbruch_griffe.md
- **Issue:** #3510
- **Erstellt:** 2026-11-28

## Was gebaut wird

Lange Beispieltexte in "Was steht wo" brechen sauber an Silben um statt mitten im Wort, Ziehgriffe wirken kräftiger.

## Definition of Done

Auf Staging brechen lange Beispieltexte nur an Silben um, Ziehgriffe sind so kräftig wie im Mockup, der Bildprüfer meldet keinen offenen Befund.

## Wie geprüft wird

Browser-Tests messen Zeilenumbrüche und Griff-Pixel in Deutsch und Englisch; nicht nachgewiesen wird, ob jede Trennstelle sprachlich schön ist.

## Kritische Anmerkungen

- Der kräftigere Griff ändert auch Etappen-Liste, Orte-Tab und Etappen-Leiste, nicht nur diese Karte.
- Trennstellen bestimmt der Browser; das Aussehen kann je Browser leicht abweichen.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
