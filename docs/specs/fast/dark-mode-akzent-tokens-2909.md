---
entity_id: dark_mode_akzent_tokens_2909
type: fast
created: 2026-12-26
status: draft
workflow: dark-mode-akzent-tokens-2909
supersedes: []
---

# Mini-Spec: Restliche Hell-Akzent-rgba-Literale auf Tokens (#2909)

**Issue #2909**, Nebenbefund aus #2400. Die Ratsche `harte_farben_waechter` führt sechs Dateien
mit hart kodiertem `rgba(196,90,42,…)` in der Ausnahmeliste; im Dunkelmodus bleibt dort die helle
Tönung stehen. Ziel: Ausnahmeliste für diese Dateien leer.

## Lösung

Hellmodus bleibt pixelgleich. Vorhandene Tokens (mit Hell- und Dunkelwert in `app.css`) plus zwei neue Tönungs-Tokens `--g-accent-tint-faint` (hell 0,03 / dunkel 0,07) und `--g-accent-tint-soft` (hell 0,05 / dunkel 0,10):

- `BrandSidebar.svelte`: aktiver Link `rgba(196,90,42,0.10)` → `var(--g-sidebar-active-bg)`;
  aktiver Zähler-Chip `rgba(196,90,42,0.12)` → `var(--g-nav-active)`.
- `ElevSparkline.svelte`: Standard-`fill` → `var(--g-sidebar-active-bg)` (hell 0,10 wie bisher).
- `TripStageRow.svelte`: aktiv → `var(--g-accent-tint-soft)`; `WaypointCard.svelte`: Hover → `--g-accent-tint-faint`, aktiv → `--g-accent-tint-soft`.
- `AnlegeReiter.svelte`: `rgba(196,90,42,0.1)` → `var(--g-sidebar-active-bg)`.
- `routes/admin/+page.svelte`: `rgba(196,90,42,0.12)` → `var(--g-nav-active)`.
- `harte_farben_waechter.test.ts`: Einträge dieser sechs Dateien aus `AUSNAHMEN` entfernt
  (Obergrenze 0). Sonstige Ausnahmen (Scrims, Schatten, Switch) bleiben.
- Neuer Kontrasttest: Akzentschrift `--g-accent-deep` auf den verwendeten Tönungen
  über Karte/Papier ≥ 4,5:1 in Hell und Dunkel.

Hell-Änderung: keine (alle Hell-Werte identisch zu heute). Nur im Dunkelmodus ändern sich die Tönungen.

## Acceptance Criteria

- **AC-1:** Given die sechs Dateien, When die Ratsche läuft, Then zählt sie dort 0 harte Akzentfarben und die Ausnahmeliste enthält keinen dieser Einträge mehr.
- **AC-2:** Given Hell- oder Dunkelmodus, When Akzentschrift auf einer der verwendeten Tönungen (Seitenleiste, Zähler-Chip, Admin, Anlege-Reiter) über Karte oder Papier steht, Then hat sie mindestens 4,5:1 Kontrast.
- **AC-3:** Given der Dunkelmodus, When Seitenleiste, Wegpunkt-Karte, Etappenzeile, Höhenprofil, Anlege-Reiter und Admin-Seite dargestellt werden, Then liefern die verwendeten Tönungs-Tokens im Dunkelblock andere Werte als im Hellblock (automatisch geprüft), und die Ratsche belegt, dass keine helle Festfarbe mehr in den Dateien steht.
- **AC-4:** Given die bisherigen Frontend-Tests zu Seitenleisten-Kontrast und Farb-Ratsche, When sie nach der Änderung laufen, Then bleiben sie grün.

- **AC-5:** Given der Hellmodus, When die sechs Stellen dargestellt werden, Then sind die aufgelösten Tönungswerte identisch zu den bisherigen Festfarben (kein sichtbarer Unterschied im Hellen).
## Scope

Sechs Svelte-Dateien (siehe Lösung), `harte_farben_waechter.test.ts`, ein neuer Kontrasttest, `app.css`. Zwei neue Tönungs-Tokens in `app.css`, keine neuen Texte, keine Abhängigkeiten, kein Backend. Rund 15 Zeilen App-Code.

## Test Plan

Frontend-Tests (node:test, gezielt), Zuordnung:

- AC-1: `harte_farben_waechter.test.ts` (rot vor der Änderung, weil die Obergrenzen der sechs Dateien auf 0 sinken; danach grün).
- AC-2, AC-3, AC-5: neuer `akzent_toenung_kontrast.test.ts` (liest `app.css`): Kontrast Akzentschrift auf den Tönungen hell und dunkel ≥ 4,5:1 (AC-2); die Tönungs-Tokens haben im Dunkelblock andere Werte als im Hellblock (AC-3); die Hell-Werte der Tokens entsprechen den bisherigen Festfarben 0,03 / 0,05 / 0,10 / 0,12 (AC-5).
- AC-4: `sidebar_aktiv_kontrast.test.ts` und die Ratsche laufen unverändert grün.

Danach Sichtprüfung auf Staging im Dunkelmodus.

## Definition of Done

Ratsche mit Obergrenze 0 für die sechs Dateien grün, Kontrasttest grün, `svelte-check` ohne neue Fehler, alle sechs CI-Checks grün, auf Staging und Produktion ausgeliefert, Issue geschlossen.


## Klarstellungen

- **Tech-Lead-Entscheidung (2026-12-26):** `--g-nav-active` dunkel (0,18) erreicht über `--g-card` nur 4,33:1 (AC-2). Zähler-Chip (BrandSidebar) und Admin-Antrag nutzen stattdessen ein drittes neues Token `--g-accent-tint-strong` (hell 0,12 = bisherige Festfarbe, dunkel 0,12 über 224,122,74 → 4,78:1). `--g-nav-active` bleibt unverändert (Mobil-Kapsel außerhalb des Scopes).
- **Ratsche BrandSidebar:** bleibt bei `n: 1` für das fremde `rgba(26,26,24,0.05)` (kein Akzent); alle Akzent-Literale der sechs Dateien sind weg.
- **Nebenbefund außerhalb des Scopes:** BrandSidebar-Schriftfarbe im Dunkeln auf `--g-paper-deep` (4,06:1) wird als eigenes Issue erfasst.
