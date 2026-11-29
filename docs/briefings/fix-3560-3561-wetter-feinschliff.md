---
spec_file: docs/specs/modules/fix_3560_3561_wetter_feinschliff.md
spec_sha256: ef1a7356e991b9a166d19c3939d3b306a8d0c337f14aa82eda3569a78f3f5713
spec_frozen_sha256: 1170c623f815ea39a343087d0be028c1e3439793db516c74c85416022ea67c05
---

# PO-Briefing: fix-3560-3561-wetter-feinschliff

- **Spec:** docs/specs/modules/fix_3560_3561_wetter_feinschliff.md
- **Issue:** #3560, #3561
- **Erstellt:** 2026-11-29

## Was gebaut wird

Im Wetter-Reiter werden Hinweistexte nicht mehr mitten im Wort getrennt, und Metrik-Karten sowie Kanal-Zeilen sitzen am Handy wie im Mockup.

## Definition of Done

Am Handy und am Desktop zeigen Trip und Orts-Vergleich getrennte Hinweise nur am Leerzeichen, die gemessenen Abstände entsprechen dem Mockup, Produktion ist aktualisiert.

## Wie geprüft wird

Mess-Tests im Browser auf Staging belegen jede Anforderung; die schnellen Tests lesen nur die Gestaltungsregeln und beweisen das Aussehen nicht allein.

## Kritische Anmerkungen

- Beschreibungstexte bleiben bewusst dunkler als im Mockup (Kontrast-Leitprinzip); das ist eine sichtbare, dokumentierte Abweichung.
- "kein Stundenwert" ragt am Handy leicht aus seiner Zelle, wie im Mockup; ohne Wortbruch.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
