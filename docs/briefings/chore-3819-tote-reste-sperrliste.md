---
spec_file: docs/specs/modules/feat_3260_s6c_tote_reste_sperrliste.md
spec_sha256: 418fa9ec0d01a8c708092b28aacc00635bbb1ff73a6de34f0bbdc9613464d40b
spec_frozen_sha256: 612ff967e7a1031959b6350ae46b8b2ad5a4a98bbf668add5b3ea6aa680e17fd
---

# PO-Briefing: chore-3819-tote-reste-sperrliste

- **Spec:** docs/specs/modules/feat_3260_s6c_tote_reste_sperrliste.md
- **Issue:** #3819
- **Erstellt:** 2026-12-06

## Was gebaut wird

Interne Aufräumarbeit: ungenutzte Code-Reste entfallen, und gesperrte Metriken kommen aus einer einzigen Quelle; Nutzer sehen keine Änderung.

## Definition of Done

Alle vier Kanäle liefern zeichengleiche Ausgaben, die Prüfungen samt Validatoren gegen echte Staging-Mail sind grün, und die Zähler-Ratsche sinkt.

## Wie geprüft wird

Bestehende Gleichheitstests und neue Tests belegen identische Ausgaben und Katalog-Sperren; das Aussehen der Oberfläche prüfen nur angepasste Frontend-Tests.

## Kritische Anmerkungen

- Bewusst weggelassen: Entfernen ungenutzter gespeicherter Felder und der Vergleichs-Punktzahl; Folgeticket 3829 übernimmt das.
- Zusätzlich entfallen: Begründungstexte der Stundenauswahl samt zwei Antwortfeldern; sie werden nirgends angezeigt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
