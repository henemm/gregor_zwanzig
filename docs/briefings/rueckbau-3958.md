---
spec_file: docs/specs/fast/rueckbau-3958.md
spec_sha256: 61b79a9bd0f868a2fcad130e6c97fd85a8e1e6d947d6a6b1a65baad00dea5085
spec_frozen_sha256: 77a048fc17bd36bdbed8b953f1ad52d10455f16652f989d016dca4646a02dc10
---

# PO-Briefing: rueckbau-3958

- **Spec:** docs/specs/fast/rueckbau-3958.md
- **Issue:** #3958
- **Erstellt:** 2026-12-26

## Was gebaut wird

Zwei ungenutzte Alarm-Hilfsfunktionen werden samt zugehörigen Tests und Verweisen entfernt; für Nutzer ändert sich nichts.

## Definition of Done

Im Programmcode gibt es beide Funktionen nicht mehr, alle betroffenen Tests und die Prüfungen auf GitHub sind grün, das Issue ist kommentiert.

## Wie geprüft wird

Bestehende Tests belegen, dass Vorboten-Werte weiter keinen Alarm auslösen und Wind, Niederschlag, Schneefallgrenze erkannt werden; das Fehlen selbst prüft nur eine Textsuche.

## Kritische Anmerkungen

- Die Spec ergänzt eine Notiz in einer Architekturentscheidung (ADR-0010) und der Modulspezifikation; im Ticket nicht ausdrücklich verlangt, aber Verweis-Nachzug.
- Gelöschte Tests der entfernten Methoden werden nicht ersetzt; Abdeckung bleibt über die umgestellten Tests.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
