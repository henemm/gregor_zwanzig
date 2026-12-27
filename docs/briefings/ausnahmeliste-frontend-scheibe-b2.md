---
spec_file: docs/specs/modules/ausnahmeliste_frontend_scheibe_b2.md
spec_sha256: 186da2b3cb71139e3e5eeb171aabb04bcbe7205f531906d6aedfbf2033d56d47
spec_frozen_sha256: 3976b4fd14b2c463b8b044bbf118274fa602134fa8e2384abef5b77c7e8aac75
---

# PO-Briefing: ausnahmeliste-frontend-scheibe-b2

- **Spec:** docs/specs/modules/ausnahmeliste_frontend_scheibe_b2.md
- **Issue:** #4020
- **Erstellt:** 2026-12-27

## Was gebaut wird

Die Regeln, welche Kind-Messwerte zu welchem Hauptwert gehören, kommen aus der API statt aus einer Kopie im Frontend.

## Definition of Done

Die Ausnahmeliste zeigt 11 statt 17 Funde, und Temperatur samt Kindern verhält sich im Trip-Reiter Wetter auf Staging unverändert.

## Wie geprüft wird

Neue und bestehende Tests belegen API-Feld, Regelbildung und unveränderte Ableitung; das Nutzerverhalten prüft zusätzlich eine Abnahme auf Staging.

## Kritische Anmerkungen

- Ticket #4020 bleibt bewusst offen: Diese Scheibe senkt nur von 17 auf 11, Null erreicht erst Scheibe C.
- Fällt der Katalog beim Laden aus, leitet der Trip-Reiter keine Kinder ab (dokumentiert, nutzerunsichtbar im Normalbetrieb).

## Freigabe-Frage

Keine – Ampel gruen.

## Ampel

Ampel: gruen
