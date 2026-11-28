---
spec_file: docs/specs/modules/feat_3260_s1d_validator_eine_form.md
spec_sha256: da1bc2ce6dcf1a349e67bfd8625bc64cd6c678848744cf3e2210a855ca5aa2aa
spec_frozen_sha256: c41e5cf2ea323f82f48a458c4b4c4976b8a49a3bf6f737396890fa58704de035
---

# PO-Briefing: feat-3260-s1d-validator-form

- **Spec:** docs/specs/modules/feat_3260_s1d_validator_eine_form.md
- **Issue:** #3260
- **Erstellt:** 2026-11-28

## Was gebaut wird

Die Mail-Prüfer akzeptieren pro Zelle genau eine Darstellung und prüfen erstmals auch den Stundenverlauf im Ortsvergleich.

## Definition of Done

Eine Testmail mit absichtlich falscher Zellform, in HTML oder Klartext, lässt den Prüfer scheitern, eine korrekte Mail besteht.

## Wie geprüft wird

Automatische Tests mit echt erzeugten Mails und je einer verfälschten Gegenprobe; die Ampelfarbe selbst wird hier noch nicht geprüft.

## Kritische Anmerkungen

- Ampelfarbe, Prüfkatalog-Feld und Renderer-Gate aus Schritt 1 fehlen bewusst und folgen in den Scheiben D2 und D3.
- Bestehende Staging-Mails, deren Darstellung von der Soll-Tabelle abweicht, werden rot, sofern keine benannte Ausnahme besteht.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
