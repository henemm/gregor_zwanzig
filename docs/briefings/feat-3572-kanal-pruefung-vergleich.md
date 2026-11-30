---
spec_file: docs/specs/modules/feat_3572_kanal_pruefung_vergleich.md
spec_sha256: 59682ab8f91a4c98497fbe216b61cea2e8ee5279bbb7cc3d902d147ba30017b4
spec_frozen_sha256: a96d65ba0c3c5759097207e1502d4fbea94c046e5c0cc2845407d82763e66fcc
---

# PO-Briefing: feat-3572-kanal-pruefung-vergleich

- **Spec:** docs/specs/modules/feat_3572_kanal_pruefung_vergleich.md
- **Issue:** #3572
- **Erstellt:** 2026-11-30

## Was gebaut wird

Die automatische Prüfung der SMS und Premium-SMS umfasst künftig auch den Orts-Vergleich, nicht nur den Trip.

## Definition of Done

Der Prüflauf gegen Staging für Trip und Orts-Vergleich endet fehlerfrei, räumt seine Testdaten weg, und jede Regel ist durch Tests belegt.

## Wie geprüft wird

Fest vorgegebene Beispieltexte belegen jede Regel einzeln; amtliche Warnungen sind nur so belegt, der Live-Lauf kann sie selten nachweisen.

## Kritische Anmerkungen

- Wolken stehen in der Orts-SMS immer als Zahl (deine Entscheidung E2); die Trip-SMS zeigt noch Stufen, Umstellung folgt separat in #3260.
- Warn-Regeln erscheinen im Live-Lauf meist als "nicht vorgekommen", nicht als bestanden.

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
