---
spec_file: docs/specs/modules/fix_3245_niederschlagsart.md
spec_sha256: 9d9cd06d594d4d2d0bc557d3e8161337647c1d20c0186988f1e5a59618528352
spec_frozen_sha256: 13f8cbefa09fabed7bdbc85bd34b0ec3ecca305e0f81e8f903ebd244142e62a6
---

# PO-Briefing: fix-3245-niederschlagsart

- **Spec:** docs/specs/modules/fix_3245_niederschlagsart.md
- **Issue:** #3245
- **Erstellt:** 2026-11-30

## Was gebaut wird

Briefings zeigen bei Niederschlag in allen vier Kanälen Regen, Schnee oder gefrierenden Regen statt eines Strichs.

## Definition of Done

Auf Staging zeigen Trip- und Ortsvergleich-Briefing mit vorhergesagtem Niederschlag in Mail, Telegram und SMS die Niederschlagsart statt „–“.

## Wie geprüft wird

Automatische Tests mit simulierter Wetterquelle belegen Ableitung und Ausgabe aller Kanäle; echte Wetterdaten prüft nur die Staging-Sichtprobe.

## Kritische Anmerkungen

- Schneeregen wird nie angezeigt, Mischniederschlag erscheint als Regen oder Schnee; das Ticket verlangte Schneeregen nicht ausdrücklich.
- Die Art wird aus dem Wettercode abgeleitet, nicht aus Regen-/Schneemengen; die Frage „Metrik ausblenden“ entfällt.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
