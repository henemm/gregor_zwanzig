---
spec_file: docs/specs/fast/fix-3910-risikopunkt-gewitterausfall.md
spec_sha256: 171634a810e9b2bb80e7dcd2dac9b78963a5000971550131d45e8d5f52b1b6fb
spec_frozen_sha256: 9c5a16d3ca0409d63564533349f06edda18ef9f72410af55e52f0160a834c762
---

# PO-Briefing: fix-3910-risikopunkt-gewitterausfall

- **Spec:** docs/specs/fast/fix-3910-risikopunkt-gewitterausfall.md
- **Issue:** #3910
- **Erstellt:** 2026-12-18

## Was gebaut wird

Fehlen wegen eines Ausfalls die Gewitterdaten einer Stunde, zeigt die Trip-Mail den Risiko-Punkt grau statt fälschlich grün.

## Definition of Done

In der Staging-Trip-Mail sind Stunden mit Gewitter-Fragezeichen grau, echte Gelb-, Orange- und Rotwerte bleiben, alle anderen Kanäle bleiben unverändert.

## Wie geprüft wird

Automatische Tests mit echten Renderern prüfen Totalausfall, Teilausfall, Rot-Erhalt, Nicht-Ausfall und unveränderte Kanäle; die Optik prüft nur die Staging-Mail.

## Kritische Anmerkungen

- Keine — Spec deckt die Anfrage ab, jede Anforderung hat einen Test.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
