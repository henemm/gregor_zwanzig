---
spec_file: docs/specs/modules/fix_3515_gewitter_roh_ampelpunkt.md
spec_sha256: bd761033fc12669410098c2724620a319fd2019a47157d4ff6fdffac46ae8d53
spec_frozen_sha256: 914633364229281a1aa63302e91111e6d350595ee8ba30b325647dc9f8e3ec4f
---

# PO-Briefing: fix-3515-gewitter-roh-ampel

- **Spec:** docs/specs/modules/fix_3515_gewitter_roh_ampelpunkt.md
- **Issue:** #3515
- **Erstellt:** 2026-11-30

## Was gebaut wird

Gewitter zeigt in der HTML-Mail auch bei Roh einen Ampelpunkt statt des Stufenworts, wie bei Einfach.

## Definition of Done

Eine Roh-Mail für Trip und Orts-Vergleich zeigt in allen Gewitter-Zellen Punkte, Texte behalten das Stufenwort, und beide Prüf-Ausnahmen sind entfallen.

## Wie geprüft wird

Tests rendern echte Mails beider Nutzerarten in Roh und Einfach und vergleichen Zellen; Aussehen der Farben im Postfach prüfen sie nicht.

## Kritische Anmerkungen

- Der Zusatz "CAPE, Blitzdichte" und der Hagel-Text entfallen in der Roh-HTML-Zelle; Hagel bleibt als Doppelring am Punkt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
