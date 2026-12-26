---
spec_file: docs/specs/fast/orte_nullwerte.md
spec_sha256: 33f599109571e90df3791dfa82a888b7079fe9b80b6ba8966a597ea6b3d4dbe2
spec_frozen_sha256: 51fae60c7ba14562b27dce0e645afd28a100d8d38ebc8fc45789ca34a6e145f7
---

# PO-Briefing: fix-3902-orte-nullwerte

- **Spec:** docs/specs/fast/orte_nullwerte.md
- **Issue:** #3902
- **Erstellt:** 2026-12-25

## Was gebaut wird

Fehlende Sonne- und Neuschneedaten erscheinen als „ohne Wert“ statt als 0, und die Nullgradgrenze zeigt den Tiefstwert.

## Definition of Done

Bei Datenausfall steht in allen Kanälen kein „0.0 h“ und kein „0 cm“, und 2100 bis 2700 m ergeben 2100 m.

## Wie geprüft wird

Tests ohne Netz spielen Ausfall, Teildaten, Neuschnee und Nullgradgrenze durch Orte- und Trip-Bericht; Live-Abnahme nur über den Staging-Mailtest.

## Kritische Anmerkungen

- Neuschnee zeigt bei Open-Meteo vorerst immer „ohne Wert“, auch bei Schneefall; echte Quelle ist ausdrücklich Folgearbeit.
- Die Nullgradgrenze ändert sich bewusst auch im Trip-Bericht (Tiefstwert statt Mittel), passend zum Katalog.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
