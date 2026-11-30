---
entity_id: fix_3362_null_blockschalter
type: bugfix
created: 2026-11-30
updated: 2026-11-30
status: approved
version: "1.0"
workflow: fix-3362-null-blockschalter
tags: [wetter, was-steht-wo, null]
---

# Gespeichertes null: Blockschalter zeigt aus, wie die Mail (Issue #3362)

## Approval

- [x] Approved (Auftrag Epic #2791, Haupt-Sitzung 2026-11-30; Bug-Issue mit Fertig-Kriterium)

## Purpose

`felderAusAntwort` las `null` bei den Blockschaltern als an, der Renderer wertet None als aus. Die Anzeige widersprach der Mail (#3047 AC-26 E8).

## Source

- **File:** `frontend/src/lib/components/shared/wetter-tab/wasStehtWoSpeicherung.ts` (`felderAusAntwort`)

> **Schicht:** reines Frontend. **Mandantentrennung:** keine Datenpfade. **Kanäle:** unverändert.

## Estimated Scope

- **LoC:** ca. +6. **Effort:** low

## Acceptance Criteria

- **AC-1:** Given ein Blockschalter (Etappen-Kennzahlen, Vergleich zu gestern, Nacht-Block, Kurzfassung, Stabilität) steht gespeichert als `null`, When der Reiter Wetter lädt, Then zeigt der Schalter aus, wie die Mail ihn auswertet.
- **AC-2:** Given der Schlüssel fehlt in den Daten, Then gilt weiter die Vorgabe an; `false` bleibt aus, `true` an.
