---
spec_file: docs/specs/modules/feat_3903_gewitter_ausfall_sichtbar.md
spec_sha256: a8b0960b0eec0a78bfceea6361fd4147d6b0452fbd2f36a345733a45e7cffd18
spec_frozen_sha256: 224b475fbc8373c0bac3d8b17a13f60913036b5f37e9ef76b379661a226a4892
---

# PO-Briefing: feat-3903-gewitter-luecken-sichtbar

- **Spec:** docs/specs/modules/feat_3903_gewitter_ausfall_sichtbar.md
- **Issue:** #3903
- **Erstellt:** 2026-12-17

## Was gebaut wird

Fällt die Gewitterquelle ganz aus, zeigen Berichte ein Fragezeichen am Gewitterwert und einen sichtbaren Hinweissatz direkt darunter.

## Definition of Done

Bei erzwungenem Gewitterausfall zeigen echte Mail und Telegram für Trip und Orte Fragezeichen und Satz, und Normalberichte bleiben unverändert.

## Wie geprüft wird

Automatische Tests über die echten Berichtserzeuger belegen alle 14 Kriterien; das Aussehen auf echten Geräten prüft nur der Staging-Nachweis manuell.

## Kritische Anmerkungen

- Teilausfälle einzelner Stunden (#3909) und fehlende Reichweite für Tag 2/3 (#3908) bleiben bewusst draußen, wie von Ihnen entschieden.
- Zusätzlich: Die Orte-Kompakt-Mail bekommt erstmals einen Gewitterhinweis; bei abgewähltem Gewitter verschwindet der bisherige Ausfallsatz.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
