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

## Scope

- **In:** `felderAusAntwort` in `wasStehtWoSpeicherung.ts` (fünf Blockschalter: Etappen-Kennzahlen, Vergleich zu gestern, Nacht-Block, Kurzfassung, Stabilität); Testfall in `rework_3036_bloecke_speicherung.test.ts` (`todo` entfernt).
- **Out:** Renderer, Python-Kern, Go-API, andere Schalter (`email_format`, `telegram_style`, `hourly`).

## Acceptance Criteria

- **AC-1:** Given ein Blockschalter (Etappen-Kennzahlen, Vergleich zu gestern, Nacht-Block, Kurzfassung, Stabilität) steht gespeichert als `null`, When der Reiter Wetter lädt, Then zeigt der Schalter aus, wie die Mail ihn auswertet.
- **AC-2:** Given der Schlüssel fehlt in den Daten, Then gilt weiter die Vorgabe an; `false` bleibt aus, `true` an.

## Definition of Done

- [x] AC-1 und AC-2 durch den Testfall „gespeichertes null gilt als aus, wie in der Mail“ und die bestehenden Startwert-Fälle belegt (Kern-Schicht, ohne Netz, ohne Mocks)
- [x] Der Fall war mit `todo` markiert und am Stand von `origin/main` rot (Rot-Nachweis)
- [ ] Mutations-Gegenprobe ohne überlebende Verfälschung (Adversary VERIFIED)
- [ ] PR mit allen 6 CI-Checks grün; Staging-Abnahme und Livegang in der Mac-Sitzung

## Test Plan

Kern-Schicht, deterministisch: `node --import ./test-lib-loader.mjs --experimental-strip-types --experimental-test-module-mocks --test src/lib/components/shared/wetter-tab/__tests__/rework_3036_bloecke_speicherung.test.ts`.

- AC-1: alle fünf Schalter mit `null` gespeichert ergeben `false`.
- AC-2: fehlender Schlüssel ergibt `true`, `false` ergibt `false`, `true` ergibt `true`.
