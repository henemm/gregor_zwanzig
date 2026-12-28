# Frontend Components Reference

**Updated:** 2026-11-26 (Issue #3384 — Waisen-Scheibe S4: Einträge der Wegpunkt-Pin-Marke und der Ortsvergleich-Kartenvorschau entfernt, Bausteine gelöscht); 2026-11-18 (Issue #3007 — Zweitzeilen-Regel und Pausentag-/Gehzeit-Fälle der Etappen-Listenzeile ergänzt); 2026-11-17 (Issue #3007 — Listenzeile-Baustein `molecules/Listenzeile` für die Reiter Etappen und Orte, `CompareLocationRow` gelöscht); 2026-11-17 (Issue #3006 — Bereichskopf-Baustein `molecules/Bereichskopf` ersetzt `ZustellungKopf` und `wt-kopf`); 2026-09-27 (Issue #2277 Scheibe S2a — `/trips/new` bekommt den Reiter „Wertebereiche", geteilter `CorridorEditor` mit `createMode`; Anlege-Editoren-Abschnitt zusätzlich korrigiert: kein Auto-Save, sondern EIN finaler `POST`); 2026-09-21 (Issue #1895 — Alert-Rules-Editor kennt nur noch den Änderungs-Modus; `ModeCard` gelöscht, Modus-Toggle und Absolut-Feld aus `AlertRuleRow` entfernt); 2026-09-19 (Mobile-Shell S2 — `TopAppBar`, `topAppBarStore` und Hamburger-Drawer entfernt; Konto-Kreis + `KontoSheet`, `PageHeader back`, `EditorStickyFooter`, Safe-Area oben); 2026-08-03 (Issue #1196 S1 — Wordmark-Props + 10 real existierende Komponenten ergänzt: MapCanvas, WaypointPin, ProfileEditor, StageCard, WaypointCard, PauseStageView, AlertRulesEditor, AlertRuleRow, ModeCard, LocationPreviewMap); 2026-07-21 (Doku-Audit #1341 — Wizard-Sektionen und Datei-Inventar entfernt, Anlege-Editoren dokumentiert); 2026-05-25 (Issue #316 — briefing-history/ + trip-new/ Kategorien ergänzt, verwaiste Cockpit-Molekül-Referenz entfernt); 2026-07-15 (Issue #1256 Scheibe S8d — TopAppBar per-page fill pattern via `topAppBar.svelte.ts`, additive `title`/`backHref` props); 2026-06-08 (Issue #647 — Home-Screen Fidelity: homeCompareTimeline Helper); 2026-05-31; 2026-07-19 (Epic #1301 Scheibe F2b — `CompareEditor.svelte` gelöscht, TopAppBar-Referenzimplementierung entsprechend aktualisiert)  
**Version:** 1.13

## Overview

Gregor Frontend uses a component-based architecture with SvelteKit (Svelte 5 Runes) and Tailwind CSS. This document describes the available component library: both shadcn-svelte imports and custom Gregor atoms.

## Component Organization

```
frontend/src/lib/components/
├── ui/                    # UI component library
│   ├── button/           # shadcn: standard form button
│   ├── card/             # shadcn: content container
│   ├── dialog/           # shadcn: modal
│   ├── badge/            # shadcn: label/tag
│   │
│   ├── btn/              # GREGOR atom (Issue #144)
│   ├── g-card/           # GREGOR atom (Issue #144)
│   ├── pill/             # GREGOR atom (Issue #144)
│   ├── eyebrow/          # GREGOR atom (Issue #144)
│   ├── dot/              # GREGOR atom (Issue #144)
│   ├── topo/             # GREGOR atom (Issue #143)
│   ├── elev-sparkline/   # GREGOR atom (Issue #146)
│   │
│   └── sidebar/
│       ├── BottomNav.svelte    # Schwebende Glas-Bottom-Nav + Konto-Kreis (mobile-only)
│       ├── KontoSheet.svelte   # Konto-Sheet (Mobile-Shell S2, ersetzt den Drawer)
│       └── Sidebar.svelte      # Main navigation (Issue #145)
│
├── trip-new/             # Progressiver Anlege-Editor /trips/new (TripNewEditor, #622)
├── compare-new/          # Progressiver Anlege-Editor /compare/new (CompareNewEditor, #1301 F2)
├── shared/               # Geteilte Tab-Organismen (context="route"|"vergleich"):
│                         #   WeatherMetricsTab, layout-tab/, versand-tab/, alarme-tab/,
│                         #   wetter-tab/ (Logikmodule; Corridor-Editor-Oberfläche seit
│                         #   #2794 S3a Teil-PR 4a entfernt), dnd/ (OutputLayoutEditor seit #3020 R2 gelöscht)
├── trip-detail/          # Trip-Detail-Ansicht + Wegpunkt-Editor
├── compare/              # Vergleichs-Screen (CompareTabs, CompareDetail, CompareMatrix, …)
├── edit/                 # Trip-Bearbeitungs-Sektionen
├── organisms/            # Barrel: lib/components/organisms/index.ts (Exporte = Wahrheit)
├── atoms/ · molecules/ · mobile/  # Atomic-Design-Bibliothek (Epic #368, s.u.)
└── alerts-tab/ · briefings-tab/ · email-preview/  # preview/ (SmsPhoneFrame, EmailIframe) entfiel mit #1743
```

**Wizards existieren nicht mehr.** `trip-wizard/` und `CompareWizard.svelte` wurden
ersatzlos entfernt (#622, Epic #1273/#1301); Anlegen läuft über die progressiven
Tab-Editoren `TripNewEditor`/`CompareNewEditor` mit Auto-Save. Absicherung:
`shared/__tests__/legacy_wizard_removed.test.ts`.

## Gregor Atoms (Epic #133)

All Gregor atoms follow a consistent pattern:
- Svelte 5 Runes (`$props()`, `$bindable()`, `$derived()`)
- `data-slot`, `data-variant`, `data-tone` attributes for CSS-based styling
- Token-based colors from `--g-*` CSS custom properties
- `WithElementRef` type from `bits-ui` for `bind:this={ref}`
- Pure function rendering without side effects

### Import Pattern

```typescript
import { Btn } from '$lib/components/ui/btn';
import { GCard } from '$lib/components/ui/g-card';
import { Pill } from '$lib/components/ui/pill';
import { Eyebrow } from '$lib/components/ui/eyebrow';
import { Dot } from '$lib/components/ui/dot';
import { TopoBg } from '$lib/components/ui/topo';
import { ElevSparkline } from '$lib/components/ui/elev-sparkline';
```

### Btn Component

**File:** `frontend/src/lib/components/ui/btn/Btn.svelte`

Interactive button with three variants.

**Props:**
```typescript
interface BtnProps extends WithElementRef<HTMLButtonAttributes> {
  variant?: 'accent' | 'ghost' | 'outline';  // default: 'accent'
  size?: 'sm' | 'md' | 'lg';                 // default: 'md'
  class?: string;
  children?: Snippet;
}
```

**Example:**
```svelte
<Btn variant="accent" size="md" on:click={handleSave}>
  Speichern
</Btn>
```

**Styling:** Global `[data-slot="btn"]` selectors in `app.css` (`@layer components`)

**Variants:**
- `accent`: burnt orange background (`--g-accent`), white text
- `ghost`: transparent, ink-colored text
- `outline`: transparent, ink-colored border + text

**Sizes:**
- `sm`: 0.25rem padding, 0.75rem horizontal, 0.75rem font-size
- `md`: 0.5rem padding, 1rem horizontal, 0.875rem font-size
- `lg`: 0.75rem padding, 1.5rem horizontal, 1rem font-size

---

### GCard Component

**File:** `frontend/src/lib/components/ui/g-card/GCard.svelte`

Surface container with elevation and hover effects.

**Props:**
```typescript
interface GCardProps {
  class?: string;
  children?: Snippet;
}
```

**Example:**
```svelte
<GCard>
  <h3>Trip Overview</h3>
  <p>Content here</p>
</GCard>
```

**Styling:**
- Background: `--g-surface-1`
- Border-radius: `--g-radius-lg`
- Elevation: `--g-elev-1` (resting), `--g-elev-2` (hover)

---

### Pill Component

**File:** `frontend/src/lib/components/ui/pill/Pill.svelte`

Compact inline label with semantic color tones.

**Props:**
```typescript
interface PillProps {
  tone?: 'default' | 'success' | 'warning' | 'danger' | 'info' | 'accent';
  class?: string;
  children?: Snippet;
}
```

**Example:**
```svelte
<Pill tone="success">OK</Pill>
<Pill tone="danger">Error</Pill>
<Pill tone="warning">Caution</Pill>
```

**Tones & Colors:**
- `default`: surface-2 background, ink text
- `success`: `--g-success` background, white text
- `warning`: `--g-warning` background, white text
- `danger`: `--g-danger` background, white text
- `info`: `--g-info` background, white text
- `accent`: `--g-accent` background, paper text

---

### Eyebrow Component

**File:** `frontend/src/lib/components/ui/eyebrow/Eyebrow.svelte`

All-caps label text for metadata or section headers.

**Props:**
```typescript
interface EyebrowProps {
  class?: string;
  children?: Snippet;
}
```

**Example:**
```svelte
<Eyebrow>Wetter</Eyebrow>
<Eyebrow>Alarme</Eyebrow>
```

**Styling:**
- Font: `--g-font-data` (JetBrains Mono)
- Size: 0.625rem
- Weight: 400
- Letter-spacing: 0.1em (uppercase)
- Color: `--g-ink-faint`

---

### Dot Component

**File:** `frontend/src/lib/components/ui/dot/Dot.svelte`

Circular indicator for weather conditions or semantic status.

**Props:**
```typescript
interface DotProps {
  size?: 'xs' | 'sm' | 'md';     // default: 'md'
  tone?: string;  // Weather (rain, sun, wind, snow, thunder, fog) or Semantic (success, warning, danger, info)
  class?: string;
}
```

**Example:**
```svelte
<Dot tone="rain" size="md" />
<Dot tone="sun" size="sm" />
<Dot tone="thunder" size="xs" />
<Dot tone="success" size="md" />
```

**Weather Tones & Colors:**
- `rain`: `--g-wx-rain` (#4a7fb5)
- `sun`: `--g-wx-sun` (#e8a820)
- `wind`: `--g-wx-wind` (#6b8a8a)
- `snow`: `--g-wx-snow` (#a8c8e8)
- `thunder`: `--g-wx-thunder`
- `fog`: `--g-wx-fog`

**Semantic Tones:** `success`, `warning`, `danger`, `info` (same as Pill tones)

**Sizes:**
- `xs`: 6px × 6px
- `sm`: 8px × 8px
- `md`: 10px × 10px

---

### TopoBg Component

**File:** `frontend/src/lib/components/ui/topo/TopoBg.svelte`

Background pattern (topographic map grid). Renders a concentric-striped radial gradient via the `.g-topo` utility.

**Props:**
```typescript
interface TopoBgProps {
  opacity?: number;  // default: 0.04
  children?: Snippet;
}
```

**Example:**
```svelte
<TopoBg opacity={0.06}>
  <section>
    <p>Content over topo pattern</p>
  </section>
</TopoBg>
```

**Implementation:**
- Wrapper div with `position: relative`
- Inner div with `.g-topo` class (utility from `app.css`)
- `--g-topo-opacity` CSS custom property set via `style` attribute
- Absolute positioning + `pointer-events: none` prevents pattern from blocking interactions
- Children rendered in a separate positioned-relative div above the pattern

**Styling:** `.g-topo` is defined in `app.css` `@layer components`:
```css
.g-topo {
  background-image:
    radial-gradient(...),
    radial-gradient(...);
  background-size: 60px 60px;
  opacity: var(--g-topo-opacity, 0.04);
  pointer-events: none;
}
```

---

### ElevSparkline Component

**File:** `frontend/src/lib/components/ui/elev-sparkline/ElevSparkline.svelte`

Inline SVG sparkline for elevation profiles or metric trends.

**Props:**
```typescript
interface ElevSparklineProps {
  data: number[];
  width?: number;      // default: 120
  height?: number;     // default: 24
  active?: boolean;    // default: false
}
```

**Example:**
```svelte
<ElevSparkline data={[800, 1200, 950, 1500, 1100]} width={200} height={40} />
<ElevSparkline data={[]} width={120} height={24} />
<ElevSparkline data={[1500]} width={120} height={24} />
```

**Behavior:**
- **Non-empty array:** Renders `<polyline>` with one point per data value
- **Empty array:** Renders SVG container without `<polyline>` (no crash)
- **Single value:** Renders horizontal line at midpoint (no division by zero)
- **Identical values:** Renders horizontal line (range = 1 fallback)

**Y-Scaling:**
- Maps min/max data values to pixel coordinates
- Preserves relative height differences
- Padding: 2px top + bottom

**Styling:**
- Stroke color: `currentColor` — set via parent CSS `color` property
- Stroke-width: 1.5px
- Line-join: round, line-cap: round

**SVG Attributes:**
- `data-slot="elev-sparkline"` (for testing)
- `data-active={active}` (for conditional styling if needed)
- `viewBox="0 0 {width} {height}"` — responsive scaling
- `aria-hidden="true"` — decorative, not announced

---

### Wordmark Component

**File:** `frontend/src/lib/components/ui/wordmark/Wordmark.svelte` (thin
wrapper, delegiert an `lib/brand/BrandWordmark.svelte` — die kanonische
Brand-Bibliothek, Issue #370). Rendert das Gregor-Zwanzig-Logo: Desktop in
der Sidebar, mobil als erste Zeile der Übersicht (`size="sm"`, nur auf `/`,
Mobile-Shell S2 — kein fixer Balken mehr).

**Props:**
```typescript
interface WordmarkProps {
  size?: 'sm' | 'md' | 'lg';  // default: 'md' — 'sm' zeigt keinen Untertitel
  href?: string;              // default: '/'
}
```

**Example:**
```svelte
<Wordmark size="sm" href="/" />
```

---

## Gregor Molecules (Epic #368/372)

Molecules are composite components built from atoms and `ui/` primitives. They encapsulate common UI patterns and free consumers from direct `ui/` imports.

All molecules export from the barrel `$lib/components/molecules/index.ts`.

### Import Pattern

```typescript
import { ConfirmDialog, DetailRow, ChannelRow, AlertRow, Stat } from '$lib/components/molecules';
```

### Infobox (#2521 S1, 2026-10-12)

- `molecules/Infobox.svelte` (`<aside>`): immer sichtbar, nicht wegklickbar, „Kannst du überspringen — Standard: …" (Texte `info.*`). Nur auf den Anlege-Seiten `/trips/new` und `/compare/new` über Prop `showInfobox`; Schlüsselauswahl über `shared/infoboxKeys.ts`. Bearbeiten-Hubs zeigen keine Infobox. Die ⓘ-Sprechblase `BegriffErklaerung` (samt `ui/popover/` und Texten `tip.*`) ist mit #3969 gelöscht.
- Sichtbar gemountet ist seit #3962 nur noch die Infobox des Reiters Wegpunkte in `/trips/new`.
- SSR-Testharness `frontend/test-svelte-ssr-hooks.mjs` kompiliert zusätzlich `node_modules/**/*.svelte.js` (bits-ui-Runen).

### Bereichskopf (#3006, 2026-11-17)

**File:** `frontend/src/lib/components/molecules/Bereichskopf.svelte`

Kopf jedes Reiters der Einstellungen (Trip und Orte): Überschrift, Erklärsatz und optional eine Aktion rechts (z. B. „+ Ort hinzufügen“ im Reiter Orte). Ersetzt die frühere Einzelkopie `ZustellungKopf` und den Wetter-Eigenkopf `wt-kopf`; alle acht Reiter (Übersicht, Etappen bzw. Orte, Wetter, Zustellung) nutzen denselben Baustein.

**Props:** `titel`, `erklaerung` (beide aus dem i18n-Katalog des Aufrufers), `testid` (Präfix: ergibt `<präfix>-titel` und `<präfix>-erklaer`), optional `aktion` (Snippet).

**Marker:** Root trägt `data-abschnitt="abschnittskopf"`; Überschrift, Erklärsatz und Aktion sind direkte Kinder des Roots in dieser Reihenfolge (Elementlisten-Abgleich, Struktur-Test #2980).

**Regeln:** Der Kopf steht vor jeder Lade-, Fehler- und Sperr-Weiche des Reiters, nie darin. Pro Reiter genau ein Marker. `atoms/SectionH` bleibt davon unberührt (anderes Muster).

```svelte
<Bereichskopf titel={...} erklaerung={...} testid="hub-orte">
  {#snippet aktion()}
    <Btn variant="ghost" size="sm" data-testid="hub-orte-add" onclick={toggleAddPanel}>+ Ort hinzufügen</Btn>
  {/snippet}
</Bereichskopf>
```

**Spec:** `docs/specs/modules/feat_3006_bereichskoepfe.md`

### Einstellungszeile (#2913 Teil 2, erweitert #3007)

**File:** `frontend/src/lib/components/molecules/Einstellungszeile.svelte`

Generische Zeile (Mockup `.lrow`): links Titel und optionaler Hinweis, rechts das Bedienelement (Snippet `children`).

**Klickbar (#3007, AC-2):** Mit `onclick` wird die Zeile zum Knopf: `role="button"`, `tabindex="0"`, `aria-expanded` (über `offen`), Enter und Leertaste lösen den Klick aus. Optional ein Element vor dem Text über das Snippet `vorne` (z. B. Ziehgriff). Ohne `onclick` ist die Zeile unverändert.

Wird von `Listenzeile`, `AlarmAbKopf`, `WarnungenRadarKarte`, `AnpassenKarte` und `StilleStunden` genutzt.

### Listenzeile (#3007, 2026-11-17)

**File:** `frontend/src/lib/components/molecules/Listenzeile.svelte`

EINE Listenzeile für die Reiter Etappen (Trip) und Orte (Orts-Briefing): links Titel (fett) und Zweitzeile, rechts Meta (Mono) vor der Aktion. Setzt auf `molecules/Einstellungszeile` auf (kein zweites Zeilenmuster). Ersetzt die frühere Orte-Zeile `CompareLocationRow` (gelöscht) und die Eigenzeilen der Etappenliste.

**Props:** `titel`, optional `zweitzeile`, `meta`, `testid`, `onclick` (Zeile klickbar), `offen` (→ `aria-expanded`), `griff` (Snippet für den Ziehgriff), `children` (Aktion rechts), `data-*` werden durchgereicht. Texte kommen fertig aus dem Katalog des Aufrufers.

**Marker:** Zeile trägt `data-listenzeile`; der Listen-Container jedes Reiters trägt genau einmal `data-abschnitt="liste"` (Elementlisten-Abgleich). Stand: Orte in `compare/CompareTabs.svelte`, Etappen in `edit/EditStagesPanelNew.svelte`.

**Orte (Orts-Briefing):** Zweitzeile „Gruppe · Höhe m“ (fehlt eine der beiden Angaben, nur die andere), Aktion „entfernen“ als Textknopf, Ziehgriff (`DragHandle`, beschriftet) zum Umsortieren. Kein Rang-Badge.

**Inhalte Etappen:** `edit/etappenListe.ts` (reine Funktionen): Titel „E{n} · Start → Ziel“, Zweitzeile „x km · ↑y m“, Meta „Gehzeit h:mm“ aus derselben Rechnung wie die Ankunftszeiten der Wegpunkte. Die Karte „Fortbewegung · Grundtempo“ (#3196, `shared/TempoKarte.svelte` als Hülle um `organisms/tempo-karte/TempoKarteInhalt.svelte`, ADR-0108) steht oben im Reiter, vor der Liste; sie speichert mit dem Etappen-Autosave. Die Gehzeit (Meta) folgt dem Grundtempo nach DAV.

**Tempo je Etappe (#3197, ADR-0108):** Jede Etappe mit Wegpunkten hat den Knopf „Tempo ändern“. Er öffnet dieselbe Karte `TempoKarteInhalt` mit Prop `nurGrundtempo` (nur Grundtempo-Feld und „Trip-Tempo verwenden“, Fortbewegung bleibt trip-weit); Desktop im Reiter, mobil in `mobile/StageCardM.svelte`. Eine Etappe mit eigenem Tempo ist gekennzeichnet; ihre Gehzeit (Meta) und die Ankünfte rechnen mit `stageTempo(stage, tripTempo)`. Der Wechsel der Fortbewegung in `EditStagesPanelNew` setzt alle Etappen-Grundtempi zurück und zeigt die Anzahl als Hinweis (nur wenn betroffen).

**Zweitzeile der Etappe (Regel):**
- Beide Angaben da: „x km · ↑y m“.
- Nur eine da: nur diese, ohne verwaistes „·“ (z. B. „x km“ oder „↑y m“).
- Beide fehlen: keine Zweitzeile.
- Maßgeblich ist der angezeigte, gerundete Wert. Eine Distanz, die auf 0,0 km rundet, gilt als fehlend und erscheint nicht als „0,0 km“.
- Die Gehzeit (Meta) entfällt, wenn die Etappe keine Strecke hat (weniger als zwei Wegpunkte).
- Pausentag: nur der Titel, ohne Zweitzeile und ohne Gehzeit.

**Etappen-Reiter Verhalten:** Die Liste steht zuerst (Prop `listeZuerst` in `EditStagesPanelNew`, durchgereicht über `EditStagesSection`; gesetzt in `trip-detail/TripTabs.svelte`). Klick auf eine Zeile klappt den Editor darunter auf, höchstens eine Etappe ist gleichzeitig offen. Eine Kaskaden-Rückfrage steht einmal über der Liste und bleibt sichtbar, auch wenn die Etappe zugeklappt wird. Anlege-Editor und Mobilansicht bleiben unverändert.

**Spec:** `docs/specs/modules/feat_3007_etappen_orte_listen.md`

### ConfirmDialog Component

**File:** `frontend/src/lib/components/molecules/ConfirmDialog.svelte`

Modal dialog for destructive confirmations (archive, delete). Wraps `ui/dialog` primitives + `Btn` atoms.

**Props:**
```typescript
interface ConfirmDialogProps {
  open: boolean;
  title: string;
  description: string;
  confirmLabel: string;
  confirmVariant?: 'primary' | 'destructive';  // default: 'primary'
  cancelLabel?: string;                        // default: 'Abbrechen'
  disabled?: boolean;
  'data-testid'?: string;
  cancelTestid?: string;
  confirmTestid?: string;
  onConfirm: () => void;
  onCancel: () => void;
  onOpenChange: (open: boolean) => void;
}
```

**Example:**
```svelte
<ConfirmDialog
  open={archiveDialogOpen}
  title="Trip archivieren?"
  description="Diese Tour kann später aus dem Archiv wiederhergestellt werden."
  confirmLabel="Ja, archivieren"
  confirmVariant="destructive"
  onConfirm={handleArchiveConfirm}
  onCancel={handleArchiveCancel}
  onOpenChange={handleArchiveDialogOpenChange}
  data-testid="trip-detail-archive-confirm-dialog"
  confirmTestid="trip-detail-archive-confirm-yes"
  cancelTestid="trip-detail-archive-confirm-cancel"
/>
```

**Usage:** Issue #478 migrated Trip-Detail page away from direct `ui/dialog` imports; ConfirmDialog now encapsulates the pattern.

---

### Other Molecules

Additional molecules available:
- `<DetailRow>` — Key-value pair with label, value, optional icon
- `<ChannelRow>` — Notification channel row with toggle switch
- `<ChannelChip>` — Small channel indicator (compact mode for timelines)
- `<BriefingTimelineRow>` — Briefing history row with timestamp + channels
- `<BriefingScheduleRow>` — Scheduler row with time + toggle
- `<ThresholdRow>` — Alert limit configuration row
- `<Stat>` — Statistics display (counts, distances, etc.)
- `<AlertRow>` — Alert configuration row
- `<Field>` — Form field with label, hint, error

See `docs/design-system/COMPONENTS.md` §4.5 for full spec.

---

## Design Tokens

All Gregor atoms reference design tokens defined in `app.css` `@layer base`. See `docs/specs/_archive/modules/epic_133_design_system_lauf_a.md` for the full token list.

### Token Namespace: `--g-*`

**Primary Colors:**
- `--g-accent`: Burnt orange (#c45a2a) — CTAs, highlights
- `--g-paper`: Warm off-white (#f6f4ee) — page background
- `--g-ink`: Almost black (#1a1a18) — primary text

**Surfaces:**
- `--g-surface-0`: paper (alias)
- `--g-surface-1`: Card backgrounds
- `--g-surface-2`: Hover/active states

**Text Levels:**
- `--g-ink-muted`: Secondary text
- `--g-ink-faint`: Placeholders, metadata

**Semantic:**
- `--g-success`, `--g-warning`, `--g-danger`, `--g-info`

**Weather:**
- `--g-wx-rain`, `--g-wx-sun`, `--g-wx-wind`, `--g-wx-snow`, `--g-wx-thunder`, `--g-wx-fog`

**Typography:**
- `--g-font-ui`: Inter Tight (buttons, labels)
- `--g-font-data`: JetBrains Mono (monospace, eyebrow)

**Layout:**
- `--g-radius-md`, `--g-radius-lg`, `--g-radius-pill`
- `--g-elev-1`, `--g-elev-2` (box-shadow)

---

## Testing

### Showcase Route

All atoms are rendered together at `/_design` for E2E testing and visual inspection. This route requires authentication and is not exposed in the navigation sidebar.

**File:** `frontend/src/routes/_design/+page.svelte`

**E2E Tests:** `frontend/e2e/design-system-lauf-b.spec.ts` (10 tests)

---

## Future Considerations

- **Dark Mode:** Token variants not yet defined (planned for future lauf)
- **Accessibility:** All atoms use semantic HTML (`<button>`, `<span>`); SVG components use `aria-hidden="true"`
- **CSS Custom Property Override:** Atoms accept `class` prop for additional Tailwind utilities
- **Element Binding:** Use `bind:this={ref}` with `WithElementRef` for direct DOM access (e.g., focus management)

---

## Migration from shadcn

Gregor atoms (`Btn`, `Pill`, etc.) are **custom lightweight alternatives** to shadcn imports. They trade shadcn's composability (compound component patterns, flexible variant systems) for **predictable token-based styling** and **reduced bundle size**.

Use Gregor atoms for:
- Consistent branding via `--g-*` tokens
- Quick, deterministic styling without `cv()` variance chains
- Simpler HTML output (no nested helper components)

Use shadcn for:
- Complex modal dialogs, popovers, select dropdowns
- Highly customizable form inputs
- Existing patterns that shadcn already provides well (card layouts, tabs, etc.)

Both can coexist in the same codebase without conflicts — namespaces (Gregor `data-slot` vs. shadcn class-based) are disjoint.

---

## App-Shell Navigation (Issue #267)

Mobile-responsive navigation system with responsive layout switching at the 900px breakpoint.

### Kein Top-Balken mehr (Mobile-Shell S2)

Seit 2026-09-19 gibt es auf Mobile **keinen fixen Balken oben** und keinen
Hamburger-Drawer (`docs/design-requests/mobile_shell_ohne_topbar.md`, PO-
Entscheide §8). Ersatz:

| Früher im Balken | Jetzt |
|---|---|
| Wordmark | Erste Zeile der Übersicht (`routes/+page.svelte`, `data-testid="home-wordmark-row"`, mit Datum als Mono-Caption) |
| Seitentitel/Eyebrow via `topAppBarStore` | `<PageHeader eyebrow title>` der Seite (AP-011); Store gelöscht |
| `leftIcon: back` + `backHref` | `<PageHeader back={{ href, label, onclick? }}>` — rendert `<BackLink>` (Atom) über dem Eyebrow (mit `onclick` als `<button>` statt `<a href>`, z. B. Abbrechen-Wächter in `/trips/new`); auch allein nutzbar (Compare-Hub) |
| Rechts-Slot („Neues Orte-Abo“, „Aktivieren“) | Rechts-Slot des `<PageHeader>` bzw. `<EditorStickyFooter context="vergleich">` (geteilter Sticky-Footer, `shared/`) |
| Hamburger → Drawer | **Konto-Kreis** in `BottomNav` → `<KontoSheet>` |
| Glocke / Plus | entfallen (AP-004/AP-012) |

**Safe-Area oben:** `.mobile-scroll-pad { padding-top: calc(env(safe-area-inset-top) + var(--g-s-3)) }`.
Die Offline-Bänder (`#gz-stand`, `[data-gz-offline-band]`) sind die erste Zeile
des Dokuments und tragen die Safe-Area selbst (`app.css`), `<main>` gibt seinen
Anteil dann ab. `apple-mobile-web-app-status-bar-style` bleibt `default`.

### KontoSheet Component

**File:** `frontend/src/lib/components/ui/sidebar/KontoSheet.svelte`

Konto-Sheet aus `mobile/Sheet.svelte` (`snap="auto"`, inhaltshoch). Vom
`+layout.svelte` gemountet, geöffnet über den Konto-Kreis der `BottomNav`,
schließt bei jeder Navigation (`afterNavigate`).

**Props:** `open`, `onClose`, `initials` (aus `$lib/utils/initialen`), `displayName`, `userId`, `darkMode`, `ontoggleDark`.

**Inhalt (PO 2026-09-19, keine Benachrichtigungen-Zeile):** Kopf (Avatar 44 px
Akzent, Name, Schließen) · Kanäle & Empfänger (`/account#kanaele`) ·
Einstellungen (`/account`) · System-Status (`/account#system-status`) ·
Dunkles Design (`<Switch>`) · Datenexport (`/account#datenexport`) · Fuß mit
Version + Abmelden (`POST /logout`). TestIDs: `konto-sheet`, `konto-sheet-*`.

### BottomNav Component

**File:** `frontend/src/lib/components/ui/sidebar/BottomNav.svelte`

Schwebende Glas-Leiste (iOS-27-Stil) für Mobile-Viewports (< 900px). 4 Workspace-Ziele mit Aktiv-Kapsel. Konzept: `docs/design-requests/mobile_shell_ohne_topbar.md`.

**Props:** `active?: string` (überschreibt die Routen-Erkennung), `onChange?: (id) => void` — ohne Props Routen-Erkennung via `$app/state`. **Konto-Kreis (S2):** `initials`, `onKonto`, `kontoOpen` — nur mit `onKonto` gerendert (`data-testid="konto-kreis"`, 64 × 64 Glas, Avatar 36 px Akzent, `aria-haspopup="dialog"`). Rahmen `bottom-shell` (flex, `--g-nav-konto-gap`) trägt die Position; Leiste und Kreis teilen das Glas (`.nav-glass`).

**Layout (alle Werte aus den `--g-nav-*` Tokens in `app.css`):**
- `position: fixed; z-index: 50`, `left/right: var(--g-nav-inset)` (16px), `bottom: calc(var(--g-nav-gap) + env(safe-area-inset-bottom))` (6px über der Home-Indicator-Zone)
- **Height:** `var(--g-nav-h)` (64px), innen `padding: var(--g-s-1)`, Radius `--g-r-pill`
- **Glas:** `background: var(--g-nav-glass)` (paper, 86 %) + `backdrop-filter: blur(var(--g-nav-blur)) saturate(180%)`, `1px solid var(--g-nav-hairline)`, `--g-shadow-3` + innere Highlight-Linie
- **Fallback:** ohne `backdrop-filter`-Support oder bei `prefers-reduced-transparency: reduce` opak `--g-paper-deep`
- **Grid:** 4 gleiche Spalten, `gap: var(--g-s-1)`
- **Visibility:** Mobile only (`class="desktop:hidden"`)
- **Oberkante für Dritte:** `--g-nav-clearance` = `--g-nav-h + --g-nav-gap + safe-area`; `.mobile-scroll-pad`, Toast-Anker in `+layout.svelte` und `SaveIndicator` rechnen damit — nie mit 64px hart.

**Navigation Items:**

| Icon | Label | Route |
|------|-------|-------|
| LayoutDashboard | Übersicht | `/` |
| Route | Trips | `/trips` |
| GitCompare | Orte | `/compare` |
| Archive | Archiv | `/archiv` |

**Per-Item Styling:**
- **Touch-Ziel:** `min-height: 44px`, Radius `--g-r-pill`
- **Active State:** Kapsel `background: var(--g-nav-active)` (Akzent 12 %), Icon `--g-accent`, Label `--g-ink` / 600, `aria-current="page"`
- **Inactive State:** kein Hintergrund, Icon + Label `--g-ink-2` / 500
- **Icon Size:** 24px (`size-6`)
- **Label Size:** `--g-text-xs` (11px)
- **E2E:** `frontend/e2e/mobile-bottom-nav-floating.spec.ts` (Geometrie + Computed Style)

**Usage:**
```svelte
import BottomNav from '$lib/components/ui/sidebar/BottomNav.svelte';

// ... in template:
<BottomNav />
```

### Layout Integration

The shell is orchestrated in `frontend/src/routes/+layout.svelte`:

```svelte
<script>
  import BottomNav from '$lib/components/ui/sidebar/BottomNav.svelte';
  import KontoSheet from '$lib/components/ui/sidebar/KontoSheet.svelte';
  import { initialen } from '$lib/utils/initialen';

  let kontoOpen = $state(false);
  const kontoInitialen = $derived(initialen(data.displayName, data.userId));
</script>

<div class="flex h-screen">
  <Sidebar ... />
  <main class="mobile-scroll-pad flex-1 overflow-auto px-4 desktop:p-6">
    {@render children()}
  </main>
</div>

<BottomNav initials={kontoInitialen} {kontoOpen} onKonto={() => (kontoOpen = true)} />
<KontoSheet open={kontoOpen} onClose={() => (kontoOpen = false)} ... />
```

**Responsive Breakpoint:** 900px (custom `@custom-variant` in `app.css`)
- **< 900px:** BottomNav + Konto-Kreis visible, kein Balken oben, Sidebar hidden
- **>= 900px:** BottomNav hidden, Sidebar full sidebar (unchanged)
- **Anlege-Seiten `/trips/new` + `/compare/new`:** BottomNav mobil ausgeblendet (`istAnlegeSeite` in `+layout.svelte`); Speichern/Abbrechen im Fuß des geteilten Rahmens `shared/anlege-rahmen/AnlegeRahmen.svelte` (Pfad oben mit Link zur Liste, Eyebrow „Neuer Trip“/„Neues Orte-Abo“, Fuß-Testid `cm-desktop-footer`; ADR-0110, #2837 S2), `<main>` mit `mobile-scroll-pad--ohne-nav` (#2277 S2b)

**CSS Utilities:**
- `--g-nav-*` — Geometrie und Glas der schwebenden Leiste (`docs/design-system/TOKENS.md`)
- `--g-rule-soft` — Border/divider color (soft ink at 8% opacity)
- `.mobile-scroll-pad` — Padding-top `calc(env(safe-area-inset-top) + var(--g-s-3))`, Padding-bottom `calc(var(--g-nav-clearance) + var(--g-s-4))`
- `@custom-variant mobile` — Matches viewport < 900px
- `@custom-variant desktop` — Matches viewport >= 900px

### Sidebar Component Updates
- Desktop-only (`hidden desktop:flex`); der mobile Drawer wurde mit Mobile-Shell S2 entfernt
- All `md:` Tailwind breakpoint classes → `desktop:` (900px instead of 768px)
- Konto, Status, Dark Mode, Logout: Desktop im User-Badge-Dropdown, mobil im `KontoSheet`

---

## Anlege-Editoren (statt Wizards)

`/trips/new` und `/compare/new` sind progressive Tab-Anlege-Seiten aus geteilten
Bausteinen — **kein** Multi-Step-Wizard mit Stepper (abgeschafft, PO-bekräftigt
2026-07-19):

| Route | Editor | Logik |
|---|---|---|
| `/trips/new` | `trip-new/TripNewEditor.svelte` (#622) | `trip-new/tripNewLogic.ts` (Freischalt-/Fortschritts-Logik, reine Funktionen) |
| `/compare/new` | `compare-new/CompareNewEditor.svelte` (#1301 F2) | `shared/anlegeLockEngine.ts` (geteilte Lock-Engine, #2277 S4) |

Beide nutzen die geteilten Tab-Organismen aus `shared/` (`context="route"|"vergleich"`).
Persistenz: **kein** Auto-Save wie im Detail-Hub — beide sammeln Änderungen nur
lokal im Editor-State und lösen genau EINEN `POST /api/trips` bzw.
`POST /api/compare/presets` beim finalen Klick aus (`TripNewEditor.svelte::buildAndSave`,
`CompareNewEditor.svelte::handleActivate`) — nicht `/api/subscriptions` (entfernt,
liefert 404).

Der Anlege-Editor des Orts-Vergleichs hat keine Aktivitätsprofil-Auswahl mehr (Kacheln
am Computer, Knopf am Handy entfallen, #3198). Maßgeblich ist die im Reiter Wetter gewählte
Vorlage; die Nutzlast trägt `display_config.ampel.template` und konstant `profil: "allgemein"`
(Logik in `compare-new/compareNewVorlage.ts` und `compare/compareEditorSave.ts`). Das
Orts-Profil (Ort anlegen/bearbeiten, Ortsgruppe, Filter) bleibt unverändert.

`/trips/new` hat seit Issue #2277 Scheibe S2a einen eigenen Reiter
**„Wertebereiche"** (seit S3a Teil-PR 2, Epic #2791, im Reiter **„Wetter"** gebündelt;
Anlege-Ketten Route · Etappen · Wegpunkte · Wetter · Zustellung bzw. Vergleich · Orte ·
Wetter · Zustellung, Anlegen erst nach Besuch von „Zustellung", einem Übergangsreiter bis
S3b, ADR-0109; Kennungen/Umleitung: `navigation.md`). **Stand seit #2794 S3a
Teil-PR 4a:** Der frühere geteilte `shared/corridor-editor/CorridorEditor.svelte`
(samt Mobile-Variante, HorizonChip(s), MetricCheckbox, MetricGroup,
MetricsEditorContextBar, `corridorPropsAus`) ist entfernt; die Logikmodule
`corridorEditorState.ts`, `compareMetricCatalogLoader.ts` liegen in
`shared/wetter-tab/` (seit #4020 Scheibe C2 ohne den toten Route-Teil, dort bleibt nur der Ortsvergleichs-Teil); `wertebereicheVergleichSpeicherung.ts` enthält seit #3741 nur noch den
Reiterwechsel-Guard `sichereSelbstSpeichererVorReiterwechsel` (Aufrufer `CompareTabs.svelte`) — die
frühere Wertebereiche-Speicherung ist entfernt, gespeichert wird über `wetterTabSpeicherung.ts`.
Beim Anlegen (Trip und Orts-Briefing) werden seit #3982 keine Wertebereiche mehr
vorbelegt; Bewertung entsteht allein als Ampel im Schritt Wetter.
*Historisch (vor 4a):* Gemountet wurde darin
derselbe geteilte `CorridorEditor.svelte` — mit Prop `createMode` (Default
`false`), der den Selbst-Speicher-PUT abschaltet; Änderungen flossen
über den Rückruf `onCorridorsChange` in `CreateTripState.corridors` und mit dem
einen `POST /api/trips` in den neuen Trip. Gleiches `createMode`-Muster nutzen
dort `WeatherMetricsTab` und bis #3962 der alte `AlarmeTab` (S1, #2426; gelöscht mit #3969). Details:
`docs/specs/modules/fix_2277_s2a_wertebereiche_trip_anlegen.md`.

Reiter „Zustellung" (S3b Teilschritt 1b, #2795, 2026-11-13, neu gebaut): `shared/zustellung-tab/ZustellungTab.svelte`
(ein Code, `context="route"|"vergleich"`) setzt unter dem Kopf aus dem Baustein `molecules/Bereichskopf` (#3006) die Organismen in `organisms/zustellung-tab/` zusammen:
`BriefingZeiten` (Viertelstunden-Raster), `LaufzeitKarte`, `KanalTabelle` (E-Mail/Telegram/SMS/Premium-SMS
mit Briefing-/Alarm-Schalter und Dringlichkeit je Kanal; E-Mail bei unbestätigter Adresse gesperrt, seit 2026-11-28 #3365), `StilleStunden` (inkl. Mindestabstand) und
Beispiel-Alarm (`BeispielAlarm.svelte`, testid `zustellung-beispiel-alarm`) war bis #3458 (2026-11-27) der letzte Abschnitt und ist entfernt; ersetzt durch den Test-Alarm im Menü „Test schicken ▾“ (#3441). Bei Orten die Pausieren-Karte (fester Abschnitt `zustellung-aktivierung` vor den Briefing-Zeiten; seit #3036 ohne Rahmen „Vorübergehend hier“). Logik: `zustellungModell.ts`,
`zustellungSpeicherung.ts` (ein Speicherer, Owner `versand`/`alarme`, Profil nur einmal geladen). Seit #3154
(#3122 B3b, Spec `feat_3122_was_steht_wo.md` Teil B Nr. 14) sind `KanalStil` und die Metrik-Oberfläche
(`WetterMetrikenVersandPanel`, `bereich="zustellung"`) aus dem Reiter entfernt: Listen je Kanal, Stundenverlauf,
Ausblick, Telegram-Kurzstil, E-Mail-Format, Etappen-Kennzahlen, Vortag-Vergleich und Nacht-Stundentabelle bedient
allein die Karte `WasStehtWoKarte` im Reiter Wetter; `kanalStilSpeicherung.ts` formt nur noch die Kurzstil-Nutzlast
der Karte und liest die Altfelder. Das Panel mit `bereich="zustellung"` steht nur noch auf den Anlege-Seiten. Der Block
„Kanäle je Wettergröße" entfällt; Texte über den Katalog `zustellung` (de/en). Das frühere Einbinden von
`WetterMetrikenVersandPanel` (`bereich="zustellung"`) und `AlarmeScheduleTab` ist im Reiter ersetzt (`AlarmeScheduleTab` entfernt, #3047). Spec:
`docs/specs/modules/feat_2795_s3b_teil1_zustellung.md`. „Wetter" rendert `WeatherMetricsTab` mit
`bereich="wetter"`; `bereich` ist nur ein Darstellungsfilter, kein neuer Speicherweg.

> **#3122 (ADR-0124, PO 2026-11-17), Stand #3154:** Im Reiter Wetter ersetzt die Tabelle „Was steht wo“
> (Schalter für Blöcke und Kanal-Einstellungen darunter) die geplante Karte „Inhalt je Kanal und Fläche“; die
> doppelten Bedienelemente im Übergangsblock sind entfernt. Offen: Die Schalter ohne Platz im Soll-Bild
> (Quick-Take-Chips, Metriken-Überblick, Zusammenfassung, Tages-Summe) haben weiter keine Bedienung, ihre
> gespeicherten Werte bleiben unberührt. Stand #3036 (2026-11-24): Kurz-Zusammenfassung und Großwetterlage
> haben eigene Schalter unter „Ganze Blöcke ein- und ausschalten“ (`WasStehtWoKarte.svelte`, nur ausführliche
> Mail). `WeatherMetricsTab` und die Altfelder entfallen erst mit #3020/B6.

Reiter „Wetter" (Teil-PR 3, #2794, 2026-11-10): `shared/wetter-tab/*` + `WetterTab.svelte`
(ein Code, `context="route"|"vergleich"`) mit Vorlage-Karte, Ampel-Zeilen je Metrik,
„Grenzen ändern", „Alarm ab" und „Nicht im Briefing". `WeatherMetricsTab` rendert nur noch
den Bereich `zustellung`. `SavePresetDialog` speichert Vorlagen mit `ampel`/`kind`, ohne
Zeithorizonte/Zusammenfassung. Texte über den i18n-Katalog `wetter` (de/en). Spec:
`docs/specs/modules/feat_2794_s3a_teil3_wetter.md`.
Angebot „Nicht im Briefing” (Fix #2944, 2026-11-15): Die Ableitung `briefingAngebot` in
`shared/wetter-tab/ampelModell.ts` filtert das Angebot je Kontext über die Tabelle `ANGEBOTS_FILTER`.
Im Ort-/Vergleichs-Kontext (`vergleich`) werden nur Metriken des Vergleichs-Katalogs angeboten, also
keine trip-exklusiven Gehzeit- und Nacht-Größen. Im Trip-Kontext (`route`) bleibt es bei allen zentralen
Metriken. Die bestehende Auswahl wird nie verändert, nur das Angebot. Spec:
`docs/specs/modules/fix_2944_orts_nicht_im_briefing.md`.
„−" an einer Eltern-Metrik (Temperatur, Gefühlte Temperatur) im Trip-Kontext (Fix #3363, 2026-12-02): `ohneMetrik`
in `shared/wetter-tab/wetterZustand.ts` nimmt die abgeleiteten Kinder (Nacht-Tiefst, Tagestief, Tageshoch) mit, sofern
sie lückenlos direkt hinter dem Elter stehen. Einzeln vorher entfernte Kinder bleiben in ihrem Zustand. Im
Orts-Vergleich (`vergleich`) entfernt „−" nur die eine Größe. Die Mail-Seite (`mail_validators.md`, Haken-Erbe) ist davon nicht betroffen.
Spec: `docs/specs/bugfix/bug_3363_abgeleitete_mit_abwaehlen.md`.
Vorlage folgt Fortbewegung beim Anlegen (Fix #3358, 2026-12-02): Im Anlege-Modus des Trips wählt der Reiter Wetter die Vorlage passend zur Fortbewegung (zu Fuß `alpen-trekking`, Rad und MTB `radtour`, Ski `skitouren`), Zuordnung `FORTBEWEGUNG_ZU_VORLAGE` in `shared/wetter-tab/vorlageFortbewegung.ts`. Der Effekt wirkt nur, solange der Nutzer im Reiter nichts geändert hat und noch keine Ampel gemeldet ist; Bearbeiten und Orts-Vergleich bleiben unverändert. Spec: `docs/specs/modules/fix_3358_vorlage_folgt_fortbewegung.md`.

---

## Trip-Detail Wegpunkt-Editor (`trip-detail/waypoints/`)

Rechte-Spalte-Bausteine des Wegpunkt-Editors (Epic #137), gemeinsam genutzt
von Trip-Editor und Trip-Detail-Ansicht:

- **`MapCanvas.svelte`** — Leaflet-Kartenfläche einer Etappe; Pin-Klick ruft
  `onWaypointActivate(waypointId)`, optionaler `onMapClick(lat, lon)` zum
  Einfügen neuer Wegpunkte, `fillHeight` für den mobilen Vollbild-Container
  (Issue #963).
- **`ProfileEditor.svelte`** — SVG-Höhenprofil (360×140) mit klickbaren Pins;
  analog `ProfileChart.svelte`, erweitert um Gridlines + `onWaypointActivate`.
- **`StageCard.svelte`** — kompakte Etappen-Karte (Mini-Höhenprofil, Distanz)
  für die Etappenliste; Design-Fidelity 1:1 (Issue #585).
- **`WaypointCard.svelte`** — Listeneintrag für einen Wegpunkt (Name, Typ,
  Höhe, Ankunftszeit); aktiver Zustand zeigt Umbenennen/Verschieben/Löschen.
- **`PauseStageView.svelte`** — Ansicht für einen Pausentag (editierbares
  Datum via `StageDateField`, Standort aus Vorgänger-/Folge-Etappe).

## Alert-Rules-Editor (entfernt)

`alert-rules-editor/` (`AlertRulesEditor`, `AlertRuleRow`, `alertChannels`, `alertRuleDefaults`) und
`edit/TripEditView.svelte` sind mit #2277 S3 gelöscht; `/trips/[id]/edit` leitet nur noch um.
Mit #1895 S4 (2026-11-05) sind auch `alerts-tab/{AlertsTab,AlertCard,AlertMetricTable,AlertMetricRow,AlertPresetSelector}.svelte`,
`trip-detail/AlertsPreviewCard.svelte` und `DELTA_ONLY_METRICS` gelöscht. Mit #3969 ist auch der letzte Rest des alten
Alarme-Bausteins weg (`shared/AlarmeTab.svelte`, `AlertChannelPicker`, `AlertMetric*`, Cooldown-/Ruhezeit-Karte,
`alertMetricTable.ts`). Alarme bedienen die Reiter Wetter („Alarm ab“ je Metrik) und Zustellung (Kanäle, Dringlichkeit,
Stille Stunden, Cooldown); `shared/alarme-tab/` hält nur noch Logikmodule der Speicherwege.

## Compare Components (`compare/`)

Die früher hier geführte Kartenvorschau ist mit #3384 (Waisen-Scheibe S4) als
Baustein ohne Aufrufer gelöscht, ebenso die übrigen Waisen aus `compare/`,
`edit/`, `mobile/` und `utils/`.

## Account Components (`account/`)

- **`PremiumSmsLinkCard.svelte`** — Karte im Konto-Bereich (`/account`) für
  Premium-Nutzer: erzeugt/erneuert den Premium-SMS-Verknüpfungscode (Issue
  #2154 Scheibe B). Der Klartext-Code wird nur einmalig nach erfolgreichem
  `POST` angezeigt, nie erneut ausgeliefert (fail-closed über
  `premiumSmsLinkCodeExists`).

## Komponenten-Inventar: Dateisystem ist die Wahrheit

Frühere Fassungen dieses Dokuments pflegten Datei-für-Datei-Tabellen aller
Komponenten. Die veralteten zwangsläufig (gelöschte Wizards, umbenannte
Komponenten) und wurden 2026-07-21 entfernt. Regel:

- **Inventar:** `ls frontend/src/lib/components/<ordner>/` — nie hier abschreiben.
- **Organisms-Exporte:** `lib/components/organisms/index.ts` lesen, nicht raten.
- **Props/Verhalten:** jeweilige `.svelte`-Datei + co-located Tests.
- **Route-lokale Bausteine:** unter `frontend/src/routes/` (z. B. `_home/` Kacheln,
  `_design-system/` Showcase).

Konzeptionelles (Atome mit Beispielen, Design Tokens, App-Shell-Navigation,
Naming-Regeln) steht weiterhin in diesem Dokument — siehe Sektionen oben/unten.

---

## Atomic-Design-Bibliothek (Epic #368)

Kanonische Komponenten-Hierarchie, 1:1 an die Claude-Design-Sandbox angeglichen. Eine Quelle für künftige UI-Arbeit. **Vor jeder UI-Änderung die Showcase-Route `/_design-system` ansehen** (Regressions-Referenz).

| Kategorie | Pfad | Inhalt |
|---|---|---|
| **brand** | `lib/brand/` | Marken-Bausteine: BrandIcon, BrandIconSquare, BrandWordmark, BrandUserBadge, BrandSidebar, BrandShell (Issue #370) |
| **atoms** | `lib/components/atoms/` | 13 Atome: Eyebrow, Pill, Card, Btn, Input, Switch, Dot, WIcon, ElevSparkline, SectionH, AvatarStack, TopoBg, KV (Issue #371) |
| **molecules** | `lib/components/molecules/` | 9 Molecules: Field, DetailRow, ChannelRow, ChannelChip, BriefingTimelineRow, BriefingScheduleRow, ThresholdRow, Stat, AlertRow (Issue #372) |
| **mobile** | `lib/components/mobile/` | 11 Touch-Primitive (M*): MBtn, MInput, MField, MSwitch, MTab, MIcon, BottomNav, Drawer, Sheet, Toast, MobileShell (Issue #373; TopAppBar seit Mobile-Shell S2 entfernt) |

**Naming-Konvention:** Brand-only → `Brand*`. Mobile-only → `M*`. Atoms/Molecules → sprechender Name ohne Prefix. **Konflikt-Regel:** Bei Widerspruch gewinnt `brand-kit`, dann `atoms`.

**Showcase:** `routes/_design-system/+page.svelte` rendert alle Bausteine in allen Varianten (Issue #374).
