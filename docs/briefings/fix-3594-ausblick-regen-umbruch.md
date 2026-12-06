---
spec_file: docs/specs/modules/fix_3594_ausblick_regen_umbruch.md
spec_sha256: 823a2cefffe4d7efe730fd23a9d6c72c0c3e4ef09ade347fd7f13aa31a515755
spec_frozen_sha256: 30505ece614a35b07d9f81bb7bb7cc2ae517648cd777f935b7570b88fd1093ba
---

# PO-Briefing: fix-3594-ausblick-regen-umbruch

- **Spec:** docs/specs/modules/fix_3594_ausblick_regen_umbruch.md
- **Issue:** #3594
- **Erstellt:** 2026-12-04

## Was gebaut wird

Im Telegram-Ausblick steht Regen immer mit R-Kürzel, und der Gewitter-Zusatz wird nie mitten im Text umbrochen.

## Definition of Done

Auf Staging zeigt eine echte Orte-Nachricht Regen überall als R-Wert, und der Gewitter-Zusatz steht unzerrissen in einer Zeile.

## Wie geprüft wird

Automatische Tests mit echtem Nachrichtenbau, zwei Nutzern, Deutsch und Englisch weisen Schreibweise und Umbruch nach; Windspalte bleibt ungeprüft.

## Kritische Anmerkungen

- Auch der Trip-Ausblick ändert sich (2.5mm wird R2.5), obwohl das Ticket Orte nennt; passt zur Parität.
- Windspalte hat dieselbe Mischform, bleibt bewusst unberührt (Folge-Issue #3784).

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
