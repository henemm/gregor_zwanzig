---
entity_id: fix_2901_hell_warn_kontrast
type: fast
created: 2026-12-18
status: implemented
workflow: fix-2901-hell-warn-kontrast
supersedes: []
---

# Mini-Spec: Hellmodus-Kontrast für Warn-Kapsel, Warn-Toast und AvatarStack (#2901)

**Issue #2901**, Nebenbefund aus #2400 (Dark Mode). Leitprinzip ADR-0008 / CLAUDE.md:
hoher Kontrast gewinnt (WCAG-AA, Text ≥ 4,5:1).

## Problem

Im Hellmodus liegen drei Textflächen unter 4,5:1:

1. Pill `tone="warn"`: Schrift `--g-warn-deep` (#8a6210) auf 12 % Amber über `--g-paper` = 4,46:1.
   Im Kontrasttest `pill_toene_kontrast.test.ts` als `BEKANNT`-todo geführt.
2. `mobile/Toast.svelte` `kind="warn"`: Weiß (`--g-on-accent`) auf `--g-warning` (#c08a1a) ≈ 2,9:1.
3. `atoms/AvatarStack.svelte`: Weiß auf Standard-Pastell `hsl(n·70 30% 65%)` ≈ 1,9–2,9:1.

Toast-warn und AvatarStack erscheinen heute nur auf `/_design-system`; die Pill warn auch
im Produkt (z. B. Step2Orte nutzt `--g-warn-deep` als Schrift — wird dadurch nur dunkler).

## Lösung

- `app.css` (Hell-Block): `--g-warn-deep` #8a6210 → **#805a0e** (5,05:1 auf paper, 5,5:1 auf card).
  Dunkel-Block unverändert (#e0a83a).
- `Toast.svelte`: warn-Fläche `var(--g-warning)` → `var(--g-warn-deep)`, Schrift bleibt
  `--g-on-accent` (hell Weiß auf #805a0e ≈ 6,6:1; dunkel #141412 auf #e0a83a ≈ 8,6:1).
- `app.css`: neues Token `--g-on-pastel: #1a1a18` (nur im Hell-Block definiert, gilt in beiden Modi);
  `AvatarStack.svelte` Initialen-Schrift `var(--g-on-accent)` → `var(--g-on-pastel)`
  (≥ 6:1 auf allen Standard-Pastellen, in beiden Modi, weil die Pastellfläche modusunabhängig ist).
- `pill_toene_kontrast.test.ts`: `BEKANNT`-Eintrag entfernt (Liste leer).
- Neuer Kontrasttest für Toast (alle kinds, hell + dunkel, Werte aus app.css und Toast-Map) und
  AvatarStack (Standard-Pastelle, hell + dunkel).

## Scope

Dateien: `frontend/src/app.css`, `frontend/src/lib/components/mobile/Toast.svelte`,
`frontend/src/lib/components/atoms/AvatarStack.svelte`, Tests.

## Acceptance Criteria

- **AC-1:** Given der Hellmodus, When eine Pill mit `tone="warn"` auf `--g-paper` oder `--g-card` dargestellt wird, Then hat ihre Schrift mindestens 4,5:1 Kontrast und der Kontrasttest führt keinen Bekannt-Eintrag mehr.
- **AC-2:** Given Hell- oder Dunkelmodus, When ein Toast mit `kind="warn"` (und jeder andere kind) angezeigt wird, Then hat die Schrift auf der Toast-Fläche mindestens 4,5:1 Kontrast.
- **AC-3:** Given Hell- oder Dunkelmodus, When der AvatarStack Nutzer ohne eigene Farbe zeigt, Then haben die Initialen auf jeder Standard-Pastellfläche mindestens 4,5:1 Kontrast.
- **AC-4:** Given der Dunkelmodus, When Pill warn, Toast und AvatarStack dargestellt werden, Then bleiben alle bisherigen Dunkel-Kontrasttests grün (keine Verschlechterung im Dunklen).

## Test Plan

- `pill_toene_kontrast.test.ts` ohne `BEKANNT`-Eintrag: alle Pill-Töne hell + dunkel ≥ 4,5:1 (AC-1, AC-4).
- Neuer `toast_avatar_kontrast.test.ts`: liest Token-Werte aus `app.css` (hell/dunkel) und die
  Farb-Zuordnung aus `Toast.svelte`/`AvatarStack.svelte`, rechnet WCAG-Kontrast je kind bzw. Pastell (AC-2, AC-3, AC-4).
- Gegenprobe: alte Werte (#8a6210, `--g-warning`, `--g-on-accent`) machen die Tests rot.
- `dark_palette_kontrast.test.ts`, `harte_farben_waechter.test.ts` bleiben grün.

## Definition of Done

- Alle oben genannten Tests grün, Frontend-Testlauf und svelte-check grün.
- Auf Staging `/_design-system` hell: Warn-Pill, Warn-Toast und AvatarStack gemessen ≥ 4,5:1.
- Issue #2901 mit Beleg geschlossen.

## Out of Scope

Weitere Hellmodus-Farben außer den drei genannten; Umgestaltung von Toast oder AvatarStack.
