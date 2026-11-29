# COMPONENTS · Komponenten-Katalog

> Single Source of Truth für Komponenten-Namen, Props, Verwendung.
>
> **Vertrag:** Komponenten-Name im Mockup (`Soll-Mockups.html`-Frames) = Name im Code (Svelte) = Name in diesem Katalog. Wenn die drei nicht übereinstimmen, ist eines davon falsch.

## Lese-Reihenfolge

Die Datei ist in 10 Kategorien gegliedert, von Brand → Atoms → Molecules → Organisms → Domain-Komponenten:

1. **Brand** — Wordmark, Sidebar, User-Badge
2. **Page-Chrome** — Seiten-Skelett (Header, Section, Tile-Grid, Empty)
3. **Atoms** — Btn, Eyebrow, Pill, Dot, KV, Card, Sparkline (siehe auch `components/atoms/`, Epic #371)
4. **Forms** — Input, Field, Checkbox, Select, Switch, Segmented (Props: `options`/`selected`/`onselect`)
4.5 **Molecules** — DetailRow, Field, StagePill, ChannelRow, ChannelChip, BriefingTimelineRow, BriefingScheduleRow, ThresholdRow, Stat, AlertRow, ConfirmDialog (Atomic Design Level 2, Epic #368/372)
5. **Feedback** — Toast, Dialog
6. **Overlay** — DropdownMenu, Sheet, Tooltip
7. **Mobile-Shell** — PhoneFrame, BottomNav (+ Konto-Kreis), KontoSheet, MInput, MBtn
8. **Organisms** — TripHeader, TripWizardShell (Atomic Design Level 3, Epic #471)
9. **Domain-Komponenten** — App-spezifische Bausteine (Trip-, Compare-, Email-Komponenten)

## Tabellen-Konvention

| Komponente | Props (Pflicht **bold**) | Was sie tut |
|---|---|---|

Slots werden in der "Was sie tut"-Spalte erwähnt.

---

## 1 · Brand

| Komponente | Props | Was sie tut |
|---|---|---|
| `<BrandWordmark>` | `size: "sm" \| "md" \| "lg"` (default `md`), `dark: boolean`, `caption: string \| null` | Logo-Typografie. Quelle der Wahrheit für die `gregor.zwanzig`-Wordmark. **Niemand baut das neu.** |
| `<BrandUserBadge>` | `name: string`, `sub: string \| null`, `initials: string \| null`, `accent: boolean` | Avatar + Name unten in Sidebar. |
| `<BrandSidebar>` | `active: "home" \| "trips" \| "compare" \| "archive"`, `counts: Record<string, number>`, `user: BadgeProps`, `onNavigate(id)` | Die einzige Sidebar. 4 Nav-Items fix. |
| `<BrandShell>` | `active`, `counts`, `user`, `onNavigate` + Slot | Wrapper: Sidebar + `<main>` als Flex-Container. |

**Keine Varianten.** Variation passiert über Props, nicht durch Fork.

---

## 2 · Page-Chrome (NEU in Runde 1)

| Komponente | Props | Was sie tut |
|---|---|---|
| `<PageHeader>` | `eyebrow: string`, `title: string`, `sub: string \| null`, Slot `right` | **Der einzige** Page-Header. Eyebrow (Mono-Caps) + Title (Sans-Display) + optional Sub + Right-Slot für Primäraktion / Dropdown. |
| `<PageSection>` | `eyebrow: string`, `title: string`, `sub: string \| null`, Slot `right`, Slot default | Sub-Sektion innerhalb einer Seite. |
| `<PageTileGrid>` | `columns: 1 \| 2 \| 3` (default `3`), Slot default | CSS-Grid mit responsivem 1/2/3-Spalten-Verhalten. |
| `<Tile>` | `type: "trip" \| "compare" \| "archive" \| "template" \| "empty"`, `status: "active" \| "planned" \| "done" \| "paused" \| "error"`, `name: string`, `when: string`, `meta: string`, `href: string` | Kanonische Listen-Kachel. Klick auf gesamte Kachel = Navigation. |
| `<PageEmpty>` | `kind: "trips" \| "compares" \| "archive" \| "channels" \| "templates"`, optional `cta: { label: string, href: string }` | Empty-State. Copy aus `COPY.md §7`. |

---

## 3 · Atoms

| Komponente | Props | Was sie tut |
|---|---|---|
| `<Btn>` | `variant: "primary" \| "accent" \| "ghost" \| "quiet"`, `size: "xs" \| "sm" \| "md" \| "lg" \| "tap"`, `icon: ReactNode`, `onClick` | Der einzige Button. `size="tap"`: Höhe/Breite mindestens `--g-tap-min` (44 px, Touch-Ziel; #2913). |
| `<Skelett>` | `label?: string` (Katalogtext des Aufrufers), `breiten?: number[]` (Prozent je Zeile), `testid?` | Lade-Platzhalter (Mockup `.skel`): `role="status"`, `aria-busy="true"`, `aria-label`; ohne `label` der Katalogtext `bausteine.skelett.laedt`. Maße nur aus Tokens. #2913. |
| `<Haken>` | `zustand: "an" \| "aus" \| "gesperrt" \| "nicht_in_email" \| "fest"`, `name: string` (zugänglicher Name), `grund?: string`, `bedienbar?: boolean` (default `true`), `onAenderung?(an: boolean)`, `testid?` | Haken der Einstell-Tabelle „Was steht wo“ (Mockup Fassung 4 `.ck`/`.nix`/`.lockck`). an/aus: echtes Kontrollkästchen (`aria-label = name`), vom Aufrufer gesteuert; `bedienbar=false` sperrt es (Block aus, Kurzstil). gesperrt: Strich mit Grund als Kurztext; nicht_in_email: Strich, Grund als Name und Tooltip; fest: Haken ohne Abwahl (alle drei `role="img"`, Name „{name}: {grund}“). Tippfläche `--g-tap-min` bei `(max-width: 899px), (pointer: coarse)`. Der Grund bricht nur am Leerzeichen oder vorhandenen Bindestrich (`overflow-wrap: normal`, #3560). Maße nur aus Tokens. #3122 B3a. |
| `<RohEinfachKnopf>` | `wert: "raw" \| "simplified" \| null`, `name: string`, `onAenderung?(neu)`, `testid?` | Umschalter Roh/Einfach (Mockup Fassung 4 `.mini`): zeigt die aktuelle Form als Wort und meldet beim Auslösen die andere; zugänglicher Name „Darstellung {name}: {Form}“ (Katalog `bausteine.darstellung.*`). `wert=null`: die Stelle hat nur eine Form, der Knopf erscheint nicht. Tippfläche wie `<Haken>`. #3122 B3a. |
| `<Eyebrow>` | `color: string` (default `--g-ink-muted`) + Children | Mono-Caps-Label oberhalb von Titles. Default-Farbe via app.css-Regel `[data-slot="eyebrow"]`: `--g-ink-muted` (~6,91:1, WCAG-AA) — durchgesetzt vom Kontrast-Audit seit #377. (Frühere Katalog-Angabe `--g-ink-3` war eine Token-Namens-Divergenz; Code-Name gewinnt, siehe CLAUDE.md.) |
| `<Pill>` | `tone: "neutral" \| "accent" \| "good" \| "warn" \| "bad" \| "ghost"` | Status-Pill. |
| `<Dot>` | `tone: "good" \| "warn" \| "bad" \| "info" \| "neutral"`, `size: number` (default `8`) | Status-Indikator. |
| `<KV>` | `label: string`, `value: ReactNode`, `mono: boolean` (default `true`) | Key-Value-Zeile mit gestrichelter Trennlinie. |
| `<Card>` | `padding: number` (default `20`), `accent: boolean` + Children | Generischer Card-Container. |
| `<ElevSparkline>` | `data: number[]`, `width`, `height`, `stroke`, `fill`, `showArea` | Mini-Höhenprofil. |
| `<WIcon>` | `kind: "sun" \| "cloud" \| "rain" \| "thunder" \| "snow" \| "wind" \| "moon" \| "headlamp"`, `size`, `color` | Wetter-Line-Icon. |

---

## 4 · Forms

| Komponente | Props | Was sie tut |
|---|---|---|
| `<Field>` | `label: string`, `hint: string`, `error: string`, Slot `side` (Helper-Link) | Form-Field-Wrapper mit Label-Bar + Input + Hint/Error. |
| `<Input>` | `type`, `placeholder`, `value`, `error: boolean`, `mono: boolean`, `onChange`, `ampel?: "green" \| "yellow" \| "orange" \| "red"` | Text-Input. **Ersetzt** native `<input>`. `ampel` → `data-ampel`, 3-px-Unterkante aus `--g-ampel-*` (#2913). |
| `<Checkbox>` | `checked`, `label`, `onChange`, `disabled` | Brand-Checkbox. **Ersetzt** native checkbox. |
| `<Select>` | `value`, `options: Array<{id, label}>`, `placeholder`, `onChange` | Brand-Select. **Ersetzt** native `<select>`. |
| `<Switch>` | `checked`, `onChange`, `disabled`, `size: "sm" \| "md"` (default `md`), `testid?: string` (default `"switch"`), `tap?: boolean` | On/Off Toggle. 44×24 default, 32×18 für `sm`. `testid` setzt `data-testid` am `role="switch"`-Element; `tap` → `data-tap="true"`, unsichtbare Trefferfläche mindestens `--g-tap-min` (44 px), sichtbare Größe bleibt (md 36×20). #2913 Scheibe (c). |
| `<UhrzeitFeld>` | `value: "HH:MM"`, `onchange(hhmm)`, `testid?`, `ariaLabel?`, `groesse?: "kompakt" \| "normal"`, `leerMelden?`, `stundenraster?: boolean` | Uhrzeitfeld (bits-ui TimeField, 24 h). `stundenraster`: nur die Stunde ist editierbar, die Minute steht fest auf `00`, gemeldet wird `HH:00`; Wurzel `data-stundenraster="true"` (Tagesfenster, #2913 Scheibe (c)). Nicht im Barrel, Import `$lib/components/molecules/UhrzeitFeld.svelte`. |
| `<SwitchRow>` | `label`, `sub`, `checked`, `onChange` | Switch als volle Zeile mit Label + Sub-Text. |
| `<Segmented>` | **`options: Array<{value, label, badge?}>`**, **`selected`**, **`onselect(v)`** — Alias: `items` (mit `id` statt `value`), `value`, `onChange` werden ebenfalls akzeptiert; `size: "sm" \| "md"` (optional); je Option/Item `testid?`, `badge_testid?`, `farbe?: "green" \| "yellow" \| "orange" \| "red"` (Farbpunkt `data-slot="segmented-punkt"`, #2913); `rolle: "radio"` für Auswahl-Leisten | 2–3-Way-Toggle. |

---

## 4.5 · Molecules (Atomic Design Level 2, Epic #368/372)

Zusammenbauten aus Atoms und `ui/`-Primitives, kanonisch im Barrel `$lib/components/molecules/index.ts`:

| Komponente | Props | Was sie tut |
|---|---|---|
| `<DetailRow>` | `label: string`, `value: ReactNode`, `sub: string`, `icon: ReactNode`, `right: ReactNode`, `mono: boolean` (default `true`), `divider: "dashed" \| "solid" \| "none"` (default `"solid"`) | Key-Value-Zeile mit Label, Value, Optional-Icon, optionaler Divider. |
| `<Field>` — *Molecule* | `label: string`, `hint: string`, `error: string`, Slot `side`, `dense: boolean` | Form-Field mit Label-Bar, Hint, Error-Text; `dense` entfernt Vertical-Padding. |
| `<StagePill>` | `stage: {code: string, risk: string}`, `state: "active" \| "done" \| "future" \| "muted"`, `data-state` attribute | Etappen-Badge mit Risk-Farbe und State-Icon. |
| `<ChannelRow>` | `kind: string`, `target: string`, `active: boolean`, `sub: string`, `onToggle: () => void`, `dense: boolean`, `last: boolean` | Benachrichtigungs-Kanal-Zeile mit Switch; ohne `dense` = Card-Layout, mit `dense` = Reihe mit Unterlinie. |
| `<ChannelChip>` | `kind: string`, `active: boolean`, `compact: boolean` (default `false`) | Kleine Kanal-Pille; `compact` = 24×24-Tile für Timeline-Reihen. |
| `<BriefingTimelineRow>` | `report: {when, kind, etappe, channels, status}`, `dense: boolean` | Briefing-Verlauf-Zeile mit Zeitstempel, Kanal-Chips, Status. |
| `<BriefingScheduleRow>` | `label: string`, `sub: string`, `time: string`, `enabled: boolean`, `onToggle: () => void`, `last: boolean` | Scheduler-Zeile mit Uhrzeit und Enable-Toggle. |
| `<ThresholdRow>` | `label: string`, `value: string \| number`, `divider: boolean`, `last: boolean`, `editable: boolean`, `onEdit: () => void` | Schwellwert-Zeile (Alert-Limits). |
| `<Stat>` | `label: string`, `value: string \| number`, `sub: string`, `unit: string`, `tone: "default" \| "accent"` (default `"default"`), `layout: "stack" \| "inline"` (default `"stack"`), `size: "sm" \| "md" \| "lg"` (default `"md"`), `mono: boolean` (default `true`) | Statistik-Anzeige (Etappen-Anzahl, Distanz, etc.); leerer `value` → Em-Dash. |
| `<AlertRow>` | `alert: {kind, when, msg, channel?}`, `variant: "icon" \| "dot" \| "plain"` (default `"icon"`), `divider: boolean`, `last: boolean` | Alert-Konfiguration-Zeile. |
| `<Einstellungszeile>` | `titel: string`, `hinweis?: string`, `testid?: string`, `hinweisTestid?: string`, `onclick?: () => void`, `offen?: boolean` (→ `aria-expanded`), Snippet `vorne` (z. B. Ziehgriff), Snippet `children` (Bedienelement) | Generische Einstellungszeile (Mockup `.lrow`): links Titel und Hinweis, rechts der Bereich `data-slot="einstellungszeile-bedienung"`. Mit `onclick` klickbar (`role="button"`, Enter und Leertaste lösen aus). #2913 Teil 2; klickbar seit #3007. |
| `<Listenzeile>` | `titel: string`, `zweitzeile?: string`, `meta?: string`, `testid?: string`, `onclick?: () => void`, `offen?: boolean`, Snippet `griff` (Ziehgriff), Snippet `children` (Aktion rechts) | EINE Listenzeile für die Reiter Etappen (Trip) und Orte (Orts-Briefing): Titel fett, Zweitzeile, Meta in Mono vor der Aktion. Zweitzeile-Regel: fehlt ein Teil, entfällt nur er (Etappe „x km · ↑y m“, Orte „Gruppe · Höhe m“); fehlen beide, keine Zweitzeile. Baut auf `Einstellungszeile` auf. Ersetzt `CompareLocationRow` (gelöscht). #3007. |
| `<ChipLeiste>` | `eintraege: Array<{id, label, testid?}>`, `onWahl(id)` | Chip-Leiste (Mockup `.more .chip`), je Eintrag ein `Btn`-Chip (`size="tap"`). #2913 Teil 2. |
| `<Aufklapper>` | `titel: string`, `offen?: boolean` (Startzustand, default zu), `testid?` (am `<details>`), `summaryTestid?` (am `<summary>`), Snippet `children` (Inhalt) | Aufklapper (Mockup `details.adv`): natives `<details>`/`<summary>`, Zeichen „＋“ zu / „－“ auf, `aria-expanded` am `<summary>`; Inhalt steht immer im DOM. #2913 Scheibe (c). |
| `<EinstellTabelle>` | `metrikTitel: string`, `stellen: EinstellStelle[]` (`id`, `titel`, `titelKurz?`, `unterzeile?`, `abgesetzt?`, `schmal?`, `bedienbar?`, `zellenName(metrik)`), `metriken: EinstellMetrik[]` (`id`, `name`, `zellen` je Stelle: `zustand: "on" \| "off" \| "locked" \| "not_in_email"`, `grund?`, `format?`, `beispiel?`, `marke?`), `festeZeile?` (`name`, `hinweis?`, `grund`, `stellen`), `onHaken?({metrik, stelle, an})`, `onFormat?({metrik, stelle, format})`, `onReihenfolge?(metriken)`, `testid?` | Einstell-Tabelle „Was steht wo“ (Mockup Fassung 4 `.kx`; Charter §3, vierte Tabellen-Ausnahme, ADR-0124): Zeile = Metrik, Spalte = Stelle, je Zelle `Haken`, Beispielwert, `RohEinfachKnopf` (nur bei gesetztem Haken und zwei Formen) und Marke; feste Zeile ohne Griff zuerst; Umsortieren per Ziehen und Tastatur über `shared/dnd/SortableList`. Für Trip (vier Stellen) und Orte (fünf Stellen) derselbe Baustein, ohne API-Aufruf und ohne eigenen Zustand. **Responsiv:** ab 1200 px breites Raster mit Beispielwerten, darunter enges Raster (Zelle gestapelt, Kurztitel, ohne Beispielwerte und Unterzeilen), bis 899 px Spaltenbreite = `--g-tap-min`; die Seite scrollt nie seitlich. Vorschau: `/_design-system/einstelltabelle`. #3122 B3a. |
| `<ConfirmDialog>` | `open: boolean`, `title: string`, `description: string`, `confirmLabel: string`, `confirmVariant: "primary" \| "destructive"` (default `"primary"`), `cancelLabel: string` (default `"Abbrechen"`), `disabled: boolean`, `data-testid: string`, `cancelTestid: string`, `confirmTestid: string`, `onConfirm: () => void`, `onCancel: () => void`, `onOpenChange: (open: boolean) => void` | Modal-Dialog für destruktive Bestätigungen (Archivieren, Löschen). Kapselt `ui/dialog`-Primitives + Btn-Atome. |

**Schicht-Regeln (Epic #368):**
- Molecules importieren **NICHT** direkt aus Page-Layouts oder Routes
- Imports erfolgen von `atoms/` oder `ui/`-Primitives
- Der physische Speicherort ist `frontend/src/lib/components/molecules/` mit Barrel-Export in `index.ts`
- Konsumenten verwenden `import { ConfirmDialog } from '$lib/components/molecules'`

Siehe `frontend/src/lib/components/molecules.test.ts` für statische Quellcode-Validierung.

---

## 5 · Feedback (Atoms)

| Komponente | Props | Was sie tut |
|---|---|---|
| `<Toast>` | `tone: "success" \| "error" \| "info"`, `msg: string`, `hint: string`, `action: string`, `onAction`, `duration: number` (default 4000) | Snackbar-Notification. Auto-Dismiss. Position fix: Desktop Bottom-Right, Mobile Bottom über Nav. |
| `<Dialog>` | `open`, `title`, `sub`, `onClose`, Slot default, Slot `footer` | Modal-Dialog für mehrstufige / destruktive Aktionen. |

---

## 6 · Overlay

| Komponente | Props | Was sie tut |
|---|---|---|
| `<DropdownMenu>` | `align: "start" \| "end"` (default `end`), Slot `trigger`, Slot default | Popover-Menü. Outside-Click + Esc schließen. |
| `<DropdownItem>` | `icon: string`, `danger: boolean`, `disabled: boolean`, `shortcut: string`, `onClick` | Menü-Eintrag. |
| `<DropdownDivider>` | — | Horizontale Trennlinie. |
| `<Sheet>` | `open`, `onClose`, `snap: "peek" \| "half" \| "full" \| "collapsed" \| "auto"`, `title`, `eyebrow`, Slot default, Slot `footer` | Bottom-Sheet (Mobile). Backdrop + Handle + Drag-to-Close. `auto` = inhaltshoch (Deckel 84 %), z. B. Konto-Sheet. |
| `<Tooltip>` | `content: string`, `side: "top" \| "right" \| "bottom" \| "left"` + Slot trigger | Sparsam verwenden — bevorzugt visible Helper-Text. |

---

## 7 · Mobile-Shell

| Komponente | Props | Was sie tut |
|---|---|---|
| `<PhoneFrame>` | `width: number` (default 375), `height: number`, `theme: "light" \| "dark"`, `time: string` + Children | Statisches Mobile-Bezel im Design-Canvas. **Nicht** im Produktiv-Code. |
| `<MobileShell>` | `active`, `onChange`, `showBottomNav`, `background`, Children, `drawer`, `sheet`, `toast` | Mobile Page-Wrapper: Content + BottomNav. **Kein Top-Balken** (Mobile-Shell S2). |
| `<BottomNav>` | `active`, `onChange`, `initials`, `onKonto`, `kontoOpen` | Schwebende Glas-Bottom-Nav (Tokens `--g-nav-*`). Fix 4 Items + **Konto-Kreis** (User-Badge, 64 × 64 Glas, Avatar 36 px Akzent) rechts daneben, wenn `onKonto` gesetzt. Kein FAB (AP-012). |
| `<KontoSheet>` | `open`, `onClose`, `initials`, `displayName`, `userId`, `darkMode`, `ontoggleDark` | Konto-Sheet aus `<Sheet snap="auto">`: Kopf (Avatar 44 px, Name, Schließen) · Kanäle & Empfänger · Einstellungen · System-Status · Dunkles Design (Switch) · Datenexport · Fuß mit Version + Abmelden. Ersetzt den Hamburger-Drawer. |
| `<PageHeader>` | `eyebrow`, `title`, `sub`, `right`, `back: {href,label,onclick?}`, `compact` | Seitenkopf (Atom, AP-011). `back` rendert einen `<BackLink>` (Mono-Caps, 36 px Touch) **über** dem Eyebrow — Rücksprung im Inhalt statt Balken. |
| `<EditorStickyFooter>` | `context: "route" \| "vergleich"`, `testid`, `navClearance`, Children | Geteilter Sticky-Footer der Anlege-Editoren (Weiter/Aktivieren); hält über der schwebenden Tabbar. |
| `<MInput>` | `type`, `placeholder`, `value`, `leftIcon`, `onChange` | Mobile-Input mit Min-Height 48, Body 16 px. |
| `<MField>` | `label`, `sub`, Children | Field-Wrapper Mobile. |
| `<MBtn>` | `variant`, `size: "md" \| "lg" \| "xl"`, `block`, `icon`, `onClick` | Mobile-Button mit Min-Height 48 (lg). |
| `<MTab>` | `items`, `active`, `onChange`, `scrollable: boolean` | Tab-Bar Mobile (scrollbar wenn nötig). |
| `<MTabBar>` | `items: {value, label, badge?, testid?}[]`, `active`, `onChange(v)`, `ariaLabel`, `size?: "md" \| "sm"` | Geteilter Tab-Band (Mobile Usability Paket 2): Band + Fade <900px, `scrollIntoView` positioniert den aktiven Tab (Mount + Wechsel), WAI-ARIA (`tablist`/`tab`, `aria-selected`, roving `tabindex`, ←/→), Trigger ≥44px. Desktop: `md` = Trip-Unterline (Accent-Badges), `sm` = Compare-Reihe (13px/12-16px, inaktiv `--g-ink-3`, Badges neutral). Hält den `data-slot="segmented"`-Vertrag. Physisch `mobile/MTabBar.svelte`. |
| `<StageCardM>` | `stage`, `index`, `risk?`, `open?`, `activityType?`, `onDateChange?`, `onStartTimeChange?`, `isFirst?` | Vertikale Etappen-Karte der mobilen Listen-Ansicht (Etappen-Tab, Listen-only nach PO-Entscheid F5 2026-09-22). Reine Präsentation: DragHandle + SortableList verdrahtet der Aufrufer (ADR-0024); `open` klappt die Wegpunkt-Zeilen auf (F7). Editier-Modus (#2496): mit `onDateChange`/`onStartTimeChange` rendert der Kartenkopf kompakte inline-Datums-/Zeitfelder (Label-los, Tap/Enter stoppt den Karten-Toggle); ohne Callbacks statisches Datum wie bisher. `isFirst` markiert die Trip-Start-Karte. Physisch `mobile/StageCardM.svelte`. |
| `<ScreenScroll>` | `padding`, `bg`, Children | Scrollbarer Mobile-Content-Bereich über der BottomNav. |

---

## 8 · Organisms (Atomic Design Level 3, Epic #471 + Issue #520)

Komplexe Zusammenbauten aus Atoms und Molecules, kanonisch im Barrel `$lib/components/organisms/index.ts` (7 Organisms: 4 aus Epic #471, 3 aus Issue #520):

| Komponente | Import | Props | Was sie tut |
|---|---|---|---|
| `<TripHeader>` | `$lib/components/organisms` | `trip`, `onEdit` | Trip-Kopfzeile mit Trip-Name, Statistiken (Etappen, Wegpunkte, Distanz), Edit-Button. Physisch in `trip-detail/TripHeader.svelte`. |
| `<TripWizardShell>` | `$lib/components/organisms` | `step: 1-4`, `onNext`, `onPrev`, `onClose`, Children | Wizard-Hülle für Trip-Erstellung/Bearbeitung (Stepper + Step-Content + Footer-Navigation). Physisch in `trip-wizard/TripWizardShell.svelte`. |
| `<OutputLayoutEditor>` | `$lib/components/organisms` | `layout: OutputLayout`, `onChange` | Konfigurationsoberfläche für die Briefing-Ausgabe-Formatierung (Kanal-Reihenfolge, Metrik-Anzahl pro Kanal). Physisch in `shared/OutputLayoutEditor.svelte` (Issue #475). |
| `<WeatherMetricsTab>` | `$lib/components/organisms` | `trip`, `stage?` | Tab-Inhalt mit Wetter-Metrik-Auswahl. Physisch in `shared/WeatherMetricsTab.svelte` (geteilt Trip/Compare). Bis #1719 S3 (2026-08-11) lief die Kanal-Vorschau (E-Mail/Telegram/SMS) über die eingebettete `WeatherV2MailPreview.svelte` — diese Live-Vorschau ist auf PO-Entscheid ersatzlos entfernt; der Tab zeigt seither nur noch Kanal-Wähler + Reihenfolge ohne Vorschau-Spalte (`docs/specs/modules/fix_1719_s3_aus_ist_ein_zustand.md`). |
| `<MetricGroup>` | `$lib/components/organisms` | `group`, `metrics`, `onChange` | Gruppen-Sektion in der Metrik-Auswahl. Physisch in `trip-detail/MetricGroup.svelte`. **Entfernt seit #2794 S3a Teil-PR 4a.** |
| `<MetricCheckbox>` | `$lib/components/organisms` | `metric`, `checked`, `onChange` | Metrik-Checkbox mit Horizon-Chip. Physisch in `trip-detail/MetricCheckbox.svelte`. ⚠ C2-Verstoß (ui/horizon-chip) — Folge-Issue offen. **Entfernt seit #2794 S3a Teil-PR 4a.** |
| `<TempoKarteInhalt>` | `organisms/tempo-karte/TempoKarteInhalt.svelte` | `tempo`, `onchange?`, `nurGrundtempo?`, `ontriptempo?` | Tempo-Karte der Etappen: Fortbewegung und Grundtempo. Grundtempo-Feld 96 × 36 px (`--g-size-96px`, `--g-size-36px`), Labels auch am Handy sichtbar. Eingabe nimmt nur gültige km/h-Werte (Komma oder Punkt), sonst zeigt das Feld wieder den gültigen Wert (#3527). |

**Wetter-Reiter (#2913, ADR-0112):** physisch in `organisms/wetter-tab/`, im Barrel exportiert; Trip und Orts-Briefing nutzen dieselben Dateien (`context="route"|"vergleich"`, ADR-0097). Logik-Module (`ampelModell.ts`, `ampelLeiste.ts`, `wetterTabSpeicherung.ts` …) bleiben in `shared/wetter-tab/`. Styles nur über `--g-*`-Tokens (Regel b des Bausteine-Wächters).

| Komponente | Was sie tut |
|---|---|
| `<WetterTabInhalt>` | Reiter „Wetter“: lädt Daten, hält den Zustand, speichert; setzt die übrigen acht zusammen. Ladeanzeige aus `Skelett`, „Erneut laden“ als `Btn`. Die Seite dazu ist `shared/WetterTab.svelte` (dünne Durchreichung, `SEITEN_SCOPE`, Regel a; #2913 Teil 2). |
| `<VorlageKarte>` | Vorlagen-Auswahl und „als Vorlage speichern“; alle Knöpfe `Btn` (`size="tap"`). Der Vorlagen-Wähler ist mit Maus ca. 38 px hoch (Mockup), mit Finger mindestens 44 px (`pointer: coarse`, #3003). „Auf ‚…‘ zurücksetzen“ ist ein leiser Textknopf (`quiet`: ohne Rahmen, transparent, Farbe ink-2) und stapelt am Handy nicht (#3528). |
| `<AlarmAbKopf>` | „Alarm ab“ für alle Metriken als `Einstellungszeile` (Segmente Nie/Gelb/Orange/Rot mit Farbpunkt). Ruhige Box wie das Einzelmetrik-Segment, ohne harte Trennlinien zwischen den Segmenten (#3528). |
| `<MetrikZeile>` | Eine Metrik: Name, Ampel-Leiste, Erklärsatz, Alarm-ab (`Segmented` mit Farbpunkt), Entfernen und Grenzen bearbeiten (`Btn`). Am Handy Innenabstand wie Mockup `.mr` (12 px oben/unten, 20 px seitlich), Name 14,5 px (`--g-size-14-5px`), kein Touch-Ziel unter 44 px (#3528). |
| `<AmpelLeiste>` | Farbband der Ampelstufen einer Metrik aus `--g-ampel-*`; je Segment `role="img"` mit Farbnamen, feste Reihenfolge und Trennfuge (ohne Farbe erkennbar). |
| `<GrenzenEditor>` | Eingabe der Ampel-Grenzen einer Metrik (`Input` mit `ampel` = Feldfarbe). |
| `<NichtImBriefing>` | Metriken, die nicht im Briefing sind, zum Hinzufügen: Label und `ChipLeiste` in einer waagrechten, umbrechenden Zeile (Mockup `.more`). Kartenhintergrund `--g-card` (nicht getönt); Chip-Zeilenabstand 18 px, damit sich die 44-px-Trefferflächen umbrochener Zeilen nicht überlappen (#3528, Freigabe-Abweichung zum engeren Mockup-Abstand). |
| `<EinstellTabelle>` | Tabelle „Was steht wo“ (`molecules/EinstellTabelle.svelte`). Am Handy Raster mit Spaltenköpfen 9,5 px, Kanalspalten 45/50 px (`--g-size-45px`, `--g-size-50px`) und ausgeblendeter Beispiel-Spalte; Metrikname und Beispielwert mit `hyphens: auto` (Trennung nur an Silbengrenzen mit Strich); Hinweise, Marken, Haken-Gründe und Kopfzellen ohne Silbentrennung, Umbruch nur am Leerzeichen (#3560). Am Handy Marken und Gründe 9,5 px. |
| `<WarnungenRadarKarte>` | Schalter amtliche Warnungen / Radar (Radar nur im Orts-Briefing), Zeilen als `Einstellungszeile`, Schalter aus dem Atom `Switch` (`tap`, eigene Testids). #2913 Scheibe (c). |
| `<AnpassenKarte>` | `Aufklapper` „Anpassen“ mit der `Einstellungszeile` „Tagesfenster“ und zwei `UhrzeitFeld` im Stundenraster (von/bis); Ende = Start verhindert `dayWindowClamp`, Über-Mitternacht-Hinweis. #2913 Scheibe (c). |

**Schicht-Regeln (Epic #471):**
- Organisms importieren **NICHT** direkt aus `ui/` (shadcn/Primitives)
- Imports erfolgen von `atoms/`, `molecules/`, oder anderen `organisms/`
- Der physische Speicherort bleibt im jeweiligen Feature-Ordner (z.B. `trip-detail/TripHeader.svelte`)
- Der Barrel `organisms/index.ts` ist das Verteilzentrum — Konsumenten verwenden diesen Pfad

Siehe `frontend/src/lib/components/organisms/organisms.test.ts` für statische Quellcode-Validierung.

---

## 9 · Domain-Komponenten (App-spezifisch)

Diese sind nicht Foundation, aber kanonisch:

| Komponente | Verwendung |
|---|---|
| `<WxHourlyTable>` | Stündliche Wetter-Tabelle (Wetter-Drill-Down). |
| `<WxThresholds>` | 5er-Grid mit Schwellwert-Cards. |
| `<WxDrillDownPanel>` | Slide-Panel (Desktop) / Bottom-Sheet (Mobile) für Wetter aus Trip-Detail / Compare. |
| `<TripStageCard>` | Etappen-Zeile in Trip-Detail. |
| `<MapEditor>` | Karten-Editor für Wegpunkte. Keine Lat/Lon-Inputs. |
| `<EtappenStrip>` | Horizontaler Etappen-Umschalter im Editor (Drag-Sort + Pause-Insert). 70 px hoch, `StageCard` je Etappe. Sitzt direkt unter der Tab-Leiste. |
| `<CompareMatrix>` | Kachel-Grid mit Score, Metrics, Winner-Highlight. |
| `<CompareLocationsRail>` | Linke 280-px-Sidebar mit Gruppen + Orten. |
| `<CompareRecBanner>` | Empfehlungs-Banner über der Matrix. |
| `<HourlyMatrix>` | 4 Orte × N Stunden, ausklappbar. |
| `<ChannelCard>` | Benachrichtigungs-Kanal mit Icon, Status, Test-Button. |
| `<WizardStepper>` | 4-Punkte-Stepper am Top des Wizards. |

---

## 10 · Verbotene Patterns (Cross-Reference)

Siehe `ANTI-PATTERNS.md`:

- AP-006: Keine lokalen Implementierungen der oben gelisteten Komponenten.
- AP-011: Page-Header **nur** via `<PageHeader>`.

---

## 11 · Erweiterungs-Prozess

Neue Komponente braucht:

1. Eintrag in dieser Datei (Name, Props, Was-sie-tut).
2. Implementierung in `soll-mockups/page-chrome.jsx` oder Mobile-Shell.
3. Verwendung in mindestens einem Mockup-Frame als Proof.
4. Wenn Svelte: Komponente unter `frontend/src/lib/components/<group>/<Name>.svelte`.

**Erfinden ohne Katalog-Eintrag = Drift = Bug.**

---

## Versionierung

| Version | Datum | Anmerkung |
|---|---|---|
| v1.10 | 2026-11-29 | Feinschliff (#3560–#3561, Spec `fix_3560_3561_wetter_feinschliff`): `EinstellTabelle` ohne Silbentrennung in Hinweisen, Marken und Kopfzellen, Umbruch nur am Leerzeichen; `MetrikZeile` Handy 20 px seitlich, `Einstellungszeile` Titel→Beschreibung 4 px |
| v1.9 | 2026-11-29 | Optik-Angleichung an Mockup Fassung 4 (#3527–#3528, Spec `feat_3527_optik_paket`): `TempoKarteInhalt` (Grundtempo-Feld, Labels), `AlarmAbKopf` (ruhige Box), `NichtImBriefing` (Kartenhintergrund), `VorlageKarte` (leiser Zurücksetzen-Knopf), `MetrikZeile` und `EinstellTabelle` (Handy-Maße) |
| v1.8 | 2026-11-14 | `VorlageKarte`: Vorlagen-Wähler mittig, Höhe nach Bedienart (Maus ca. 38 px, Finger ≥ 44 px); `MTabBar` Handy-Reiter füllen die Breite (#3003, Spec `feat_2913_c2_seitenkopf`) |
| v1.7 | 2026-10-05 | `StageCardM` Editier-Modus ergänzt (#2496: inline-Datums-/Zeitfelder via `onDateChange`/`onStartTimeChange`, statisch ohne; Spec `mobile_stage_datum_zeit_edit`) |
| v1.6 | 2026-10-03 | `MapControl`, `ProfileSheetEmbedded`, `EditorProfileSVG` entfernt — keine Aufrufer mehr seit PO-Entscheid F5 (Karte/Höhenprofil entfallen auf Mobile, Spec `mobile_stages_tab_listen_only`) |
| v1.5 | 2026-09-26 | `MTabBar` ergänzt (Mobile Usability Paket 2, geteilter Tab-Band mit scrollIntoView + A11y; Spec `mobile_tab_leisten_mtabbar`) |
| v1.4 | 2026-09-23 | `StageCardM` ergänzt (Mobile Usability Paket 1, Listen-only Etappen-Tab; Spec `mobile_stages_tab_listen_only`) |
| v1.3 | 2026-09-19 | Mobile-Shell S2: `TopAppBar`/Hamburger-`Drawer` raus, `BottomNav` mit Konto-Kreis, `KontoSheet`, `PageHeader back`, `EditorStickyFooter`, `Sheet snap="auto"` |
| v1.2 | 2026-06-02 | MapControl, ProfileSheetEmbedded, EditorProfileSVG, EtappenStrip aus Wegpunkt-Editor-Handoff (#503) ergänzt |
| v1.1 | 2026-05-31 | Molecules-Sektion (Epic #368/372) + ConfirmDialog (Issue #478) hinzugefügt; bestehende 10 Molecules dokumentiert |
| v1.0 | 2026-05-21 | Initialer Katalog — Runde 1 |
