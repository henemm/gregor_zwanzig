---
spec_file: docs/specs/modules/feat_2799_s7b2d1_orte.md
spec_sha256: 2b08925ff80715dd7b76f4cfc3459c1a00601e3aad57d91c62f9173acabb6577
spec_frozen_sha256: ea44d3295aacb7875a06d2d788e473ff76be0a77729c330d6681b8b342293127
---

# PO-Briefing: feat-2799-s7b2d1-orte

- **Spec:** docs/specs/modules/feat_2799_s7b2d1_orte.md
- **Issue:** #2799
- **Erstellt:** 2026-12-03

## Was gebaut wird

Orte-Ausgaben zeigen Nullgrad- und Schneefallgrenze relativ zur Ortshöhe; Orte ohne Höhe erhalten einen Hinweis statt Farbe.

## Definition of Done

Nach Aktivierung zeigen Mail, Telegram, Kompakt-Mail und SMS dieselbe Stufe; bis dahin bleiben alle Ausgaben unverändert.

## Wie geprüft wird

Automatische Tests mit echten Ausgaben decken alle zehn Kriterien ab; sichtbare Wirkung für Nutzer entsteht erst mit der späteren Aktivierung.

## Kritische Anmerkungen

- Übersicht zeigt künftig den schärfsten Stundenwert statt des Tagesmittels; Werte können strenger aussehen als bisher.
- Kompakt-Mail wird länger; bei vielen Orten fallen früher Orte weg.
- HTML-Mail folgt erst im nächsten Teil, bis dahin uneinheitlich.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
