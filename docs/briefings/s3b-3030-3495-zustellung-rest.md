---
spec_file: docs/specs/modules/rework_3030_3495_zustellung_rest.md
spec_sha256: b209d1e0a28c55108d79f5ee87679f2c72514dbda7cf623f0b2353cb7b3a8547
spec_frozen_sha256: 7d22a467bdcd98e334c4ad76415dd4aae2db55ed96c89afecd591ec5ef2eb00b
---

# PO-Briefing: s3b-3030-3495-zustellung-rest

- **Spec:** docs/specs/modules/rework_3030_3495_zustellung_rest.md
- **Issue:** #3030, #3495 (Sammel-Issue #2795)
- **Erstellt:** 2026-11-28

## Was gebaut wird

Zustellung-Reiter am Handy mit richtigem Seitenrand und Uhrzeit ohne Lücke; toter Altcode im Orts-Vergleich entfernt.

## Definition of Done

Auf Handy-Bildern von Trip und Orts-Vergleich stehen 16 Pixel Rand und „07:00“ ohne Lücke; Speichern im Orts-Vergleich funktioniert wie zuvor.

## Wie geprüft wird

Automatische Tests messen Rand, Uhrzeitfeld und Speicherreihenfolge; das Aussehen auf dem Handy belegen nur Staging-Bilder, nicht die Tests.

## Kritische Anmerkungen

- Vier der sieben Befunde bleiben bewusst unverändert, darunter der überstehende „Gespeichert“-Hinweis (deine Entscheidung vom 17.11. bleibt gültig).
- Die neue Uhrzeit-Darstellung ändert alle Zeitfelder der App gleichzeitig, nicht nur Zustellung.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
