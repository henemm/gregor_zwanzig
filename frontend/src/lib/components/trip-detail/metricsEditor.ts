// Epic #138 Phase 2 — Metriken-Editor Hilfsmodul (Issues #174–178).
// Spec: docs/specs/modules/epic_138_174_178_metriken_ui.md
//
// Reine Funktionen ohne Svelte-Abhaengigkeit, damit sie via node:test
// unit-getestet werden koennen (siehe metricsEditor.test.ts).

// Issue #435 — Single Source of Truth in $lib/types.ts (Adversary F002).
import type { MetricEntry } from '$lib/types';
export type { MetricEntry };

export type MetricCatalog = Record<string, MetricEntry[]>;

// Kategorie-Reihenfolge fuer Tabellen-Vorschau (Spec §5 + AC-5).
export const CATEGORY_ORDER: readonly string[] = [
	'temperature',
	'wind',
	'precipitation',
	'atmosphere',
	'winter',
];

// =============================================================================
// dirty-State (#178, Spec §1) — AC-1, AC-2
// =============================================================================

/**
 * Serialisiert enabledMap + friendlyMap als stabilen JSON-String.
 * Wird als savedSnapshot persistiert und mit dem aktuellen Zustand verglichen.
 */
export function buildDirtySnapshot(
	enabledMap: Record<string, boolean>,
	friendlyMap: Record<string, boolean>,
): string {
	return JSON.stringify({ enabledMap, friendlyMap });
}

/**
 * Liefert true, wenn enabledMap oder friendlyMap vom gespeicherten Snapshot abweichen.
 */
export function isDirty(
	enabledMap: Record<string, boolean>,
	friendlyMap: Record<string, boolean>,
	snapshot: string,
): boolean {
	return buildDirtySnapshot(enabledMap, friendlyMap) !== snapshot;
}

// =============================================================================
// MetricGroup-Zaehler (#174, Spec §2) — AC-3, AC-8
// =============================================================================

/**
 * Zaehlt aktivierte Metriken in einer Kategorie. Fehlende enabledMap-Eintraege
 * werden als false interpretiert.
 */
export function countActiveInCategory(
	metricIds: string[],
	enabledMap: Record<string, boolean>,
): number {
	let count = 0;
	for (const id of metricIds) {
		if (enabledMap[id] === true) count++;
	}
	return count;
}

// =============================================================================
// TablePreview-Spaltenauswahl (#176, Spec §5) — AC-5
// =============================================================================

/**
 * Liefert alle aktivierten Metriken in CATEGORY_ORDER-Reihenfolge.
 * Kategorien ausserhalb von CATEGORY_ORDER werden hinten alphabetisch
 * (Insertion-Order von Object.keys) angehaengt.
 */
export function selectTableColumns(
	catalog: MetricCatalog,
	enabledMap: Record<string, boolean>,
): MetricEntry[] {
	const knownCats = Object.keys(catalog);
	const ordered = CATEGORY_ORDER.filter((c) => knownCats.includes(c)).concat(
		knownCats.filter((c) => !CATEGORY_ORDER.includes(c)),
	);
	const cols: MetricEntry[] = [];
	for (const cat of ordered) {
		for (const m of catalog[cat] ?? []) {
			if (enabledMap[m.id] === true) cols.push(m);
		}
	}
	return cols;
}

// =============================================================================
// Issue #364 (Schritt B von #361) — Bucket-Editor-Logik (AC-1..AC-8)
// =============================================================================
//
// Spec: docs/specs/modules/issue_364_metrics_editor_buckets.md
// Design: docs/design/epic_331_output_layout/screen-metrics-editor.jsx

export interface Buckets {
	primary: string[];
	secondary: string[];
	off: string[];
}

export type Horizons = { today: boolean; tomorrow: boolean; day_after: boolean };
const HORIZONS_ALL: Horizons = { today: true, tomorrow: true, day_after: true };

// Metrik mit bucket/order — Round-Trip-Shape fuer PUT /weather-config.
export interface BucketWeatherConfigMetric {
	metric_id: string;
	enabled: boolean;
	use_friendly_format: boolean;
	horizons: Horizons;
	bucket?: 'primary' | 'secondary';
	order: number;
}

/**
 * Waehlbare Metrik-Spalten je Kanal (Uhrzeit NICHT mitgezaehlt).
 * Telegram-Budget = 7 (Issue #1719 S3: von 8 auf 7 korrigiert — die 8. vom
 * Backend gerenderte Telegram-Spalte ist die Uhrzeit, keine Metrik. Beleg:
 * src/output/renderers/channel_layout.py:110, metric_slots = limit - 1;
 * src/output/renderers/narrow.py:148, headers = ["Zt"] + ...).
 * Signal entfernt (#610). Anzeige-Budget, KEIN hartes Limit.
 * SMS bleibt 0 — das ist als SPALTENZAHL korrekt (SMS hat kein Raster);
 * die echte Zeichengrenze (160 Trip / 153 Vergleich) lebt in
 * layout-tab/ltChannels.ts (LtLimit-Modell, Issue #1719 S3 Abschnitt 5).
 */
export const CHANNEL_COL_BUDGET: Record<'email' | 'telegram' | 'sms', number> = {
	email: Infinity,
	telegram: 7,
	sms: 0,
};

/**
 * AC-7 / #587: Verlustfreie Migration des alten Bucket-Modells (primary/secondary/off)
 * in eine geordnete Spaltenliste. primary zuerst, dann secondary, off weggelassen.
 * Dubletten werden entfernt (erstes Vorkommen behalten).
 */
export function bucketsToColumns(buckets: { primary: string[]; secondary: string[]; off: string[] }): string[] {
	const seen = new Set<string>();
	const result: string[] = [];
	for (const id of [...buckets.primary, ...buckets.secondary]) {
		if (!seen.has(id)) {
			seen.add(id);
			result.push(id);
		}
	}
	return result;
}

/** Flache Liste aller Katalog-IDs (Insertion-Order der Kategorien). */
function allCatalogIds(catalog: MetricCatalog): string[] {
	const ids: string[] = [];
	for (const metrics of Object.values(catalog)) {
		for (const m of metrics) ids.push(m.id);
	}
	return ids;
}

/**
 * AC-2 / AC-6: Verschiebt eine Metrik zwischen Buckets (immutabel).
 * Entfernt aus `from`, haengt an `to` an. Andere Buckets unveraendert.
 *
 * F001-Härtung: Liegt `id` nicht in `b[from]`, ist der Aufruf ein No-Op
 * (Shallow-Copy) — keine Phantom-ID darf in `to` auftauchen.
 */
export function move(b: Buckets, id: string, from: keyof Buckets, to: keyof Buckets): Buckets {
	if (!b[from].includes(id)) return { ...b };
	const next: Buckets = {
		primary: [...b.primary],
		secondary: [...b.secondary],
		off: [...b.off],
	};
	next[from] = next[from].filter((x) => x !== id);
	if (!next[to].includes(id)) next[to] = [...next[to], id];
	return next;
}

// =============================================================================
// Bug #2454 — Elter->Kind-Ableitung (Editor), gespiegelt aus
// src/app/loader.py::_DERIVED_METRIC_RULES. Spec:
// docs/specs/bugfix/bug_2454_kurzform_gefuehlte_temperatur.md, Abschnitt 1+2.
// =============================================================================

export const DERIVED_METRIC_RULES: ReadonlyArray<{ child: string; parent: string }> = [
	{ child: 'temperature_night',    parent: 'temperature' },
	{ child: 'wind_chill_night',     parent: 'wind_chill' },
	{ child: 'temperature_day_low',  parent: 'temperature' },
	{ child: 'temperature_day_high', parent: 'temperature' },
	{ child: 'wind_chill_day_low',   parent: 'wind_chill' },
	{ child: 'wind_chill_day_high',  parent: 'wind_chill' },
];

/**
 * AC-1: Ergaenzt fehlende Kind-Eintraege einer Metrik-Liste (global ODER eine
 * einzelne Kanal-Liste). Ein FEHLENDES Kind uebernimmt enabled/bucket/order
 * vom Elter DERSELBEN Liste; ein bereits vorhandener expliziter Eintrag
 * (auch enabled:false) bleibt BYTE-IDENTISCH stehen (DEC-6). Ohne Elter in
 * der Liste wird nichts erfunden (Roundtrip-Invarianz).
 */
export function deriveMissingChildMetrics<
	T extends { metric_id: string; enabled: boolean; bucket?: string; order?: number },
>(metrics: ReadonlyArray<T>): T[] {
	const byId = new Set(metrics.map((m) => m.metric_id));
	const parentById = new Map(metrics.map((m) => [m.metric_id, m]));
	const extra: T[] = [];
	for (const { child, parent } of DERIVED_METRIC_RULES) {
		if (byId.has(child)) continue;
		const p = parentById.get(parent);
		if (!p) continue;
		extra.push({ metric_id: child, enabled: p.enabled, bucket: p.bucket, order: p.order } as T);
	}
	return [...metrics, ...extra];
}

/**
 * AC-2: Verschiebt `id` (temperature/wind_chill) samt seiner "mitgelaufenen"
 * Kinder — Kinder, die VOR der Verschiebung im selben Bucket standen wie der
 * Elter — in denselben Ziel-Bucket, direkt hinter dem Elter einsortiert
 * (verhindert eine Wiederholung von #1947). Ein Kind, dessen Bucket VOR der
 * Verschiebung vom Elter abweicht (individuell umgezogen), bleibt unangetastet
 * (DEC-6). Iteriert bewusst ueber `b[from]` (die ORIGINAL-Reihenfolge vor der
 * Verschiebung), damit die Kinder in genau der Reihenfolge folgen, in der sie
 * dort bereits standen.
 */
export function moveWithDerivedChildren(
	b: Buckets, id: string, from: keyof Buckets, to: keyof Buckets,
): Buckets {
	let next = move(b, id, from, to);
	const childIds = new Set(
		DERIVED_METRIC_RULES.filter((r) => r.parent === id).map((r) => r.child),
	);
	for (const candidate of b[from]) {
		if (childIds.has(candidate)) next = move(next, candidate, from, to);
	}
	return next;
}

/**
 * AC-5: Liefert je Kanal, ob die primary-Spaltenzahl das Budget ueberschreitet.
 * `> budget` (nicht `>=`) — exakt am Budget ist noch ok. Signal entfernt (#610).
 */
export function channelOverflow(
	primaryCount: number,
): { email: boolean; telegram: boolean; sms: boolean } {
	return {
		email: primaryCount > CHANNEL_COL_BUDGET.email,
		telegram: primaryCount > CHANNEL_COL_BUDGET.telegram,
		sms: primaryCount > CHANNEL_COL_BUDGET.sms,
	};
}

/**
 * AC-7 / AC-4: Baut die display_config.metrics-Liste fuer den Save.
 *
 * - primary/secondary -> enabled:true mit bucket + lueckenlosem order (0..n-1
 *   je Bucket).
 * - off -> enabled:false, bucket weggelassen, order 0.
 * - use_friendly_format aus friendlyMap (Default true), horizons aus
 *   horizonsMap (Default HORIZONS_ALL).
 *
 * Reihenfolge der Ausgabe folgt der Katalog-Reihenfolge, damit kein Metrik
 * verloren geht (alle Katalog-IDs erscheinen genau einmal).
 *
 * Fix #2422 S2a (K8): optionaler 5. Parameter `bestand` — die Original-
 * Metrik-Eintraege des geladenen Trips (bzw. eines Kanal-Layouts). Jeder
 * gebaute Eintrag startet als Read-Modify-Write ueber dem passenden
 * Bestands-Eintrag (`{...original, <bekannte Felder>}`, CLAUDE.md-Pflicht
 * „Read-Modify-Write, niemals Replace", #102) — dem Frontend unbekannte
 * Felder (`morning_enabled`, `evening_enabled`, `format_mode`, ...) wandern
 * dadurch unveraendert mit. Ausnahme: `aggregations` wird IMMER entfernt
 * (#1728 S3 DEC-5 — Legacy-Feld, bewusst nicht ueber den Editor-Speicherweg
 * zurueckgetragen). `bucket` wird nach dem Merge explizit neu gesetzt/
 * entfernt, damit ein Bestands-`bucket` aus einer frueheren Zuordnung nicht
 * stehen bleibt, wenn die Metrik jetzt in einem anderen Bucket steht (oder
 * `off` ist). `format_mode` wird nach demselben Prinzip verworfen, wenn er
 * dem NEUEN `use_friendly_format` widerspricht (Issue #435: `format_mode`
 * ist das explizite Feld und hat beim Lesen VORRANG vor
 * `use_friendly_format`, ``src/app/loader.py::_resolve_format_mode`` —
 * ein stehen gebliebener, widersprechender Bestandswert wuerde einen
 * Roh/Einfach-Wechsel sonst unwirksam machen).
 */
export function buildWeatherConfigMetrics(
	buckets: Buckets,
	friendlyMap: Record<string, boolean>,
	horizonsMap: Record<string, Horizons>,
	catalog: MetricCatalog,
	bestand?: ReadonlyArray<{ metric_id: string }>,
): BucketWeatherConfigMetric[] {
	const orderOf: Record<string, number> = {};
	const bucketOf: Record<string, 'primary' | 'secondary'> = {};
	buckets.primary.forEach((id, i) => { orderOf[id] = i; bucketOf[id] = 'primary'; });
	buckets.secondary.forEach((id, i) => { orderOf[id] = i; bucketOf[id] = 'secondary'; });

	const bestandById: Record<string, Record<string, unknown>> = {};
	for (const eintrag of bestand ?? []) {
		const mid = eintrag.metric_id;
		if (typeof mid === 'string') bestandById[mid] = eintrag as unknown as Record<string, unknown>;
	}

	const seen = new Set<string>();
	const out: BucketWeatherConfigMetric[] = [];

	const emit = (id: string) => {
		if (seen.has(id)) return;
		seen.add(id);
		const bucket = bucketOf[id];
		const merged: Record<string, unknown> = { ...(bestandById[id] ?? {}) };
		delete merged.aggregations;
		delete merged.bucket;
		const neuFriendly = friendlyMap[id] ?? true;
		if (typeof merged.format_mode === 'string') {
			const staleRaw = merged.format_mode === 'raw';
			if (staleRaw === neuFriendly) delete merged.format_mode;
		}
		Object.assign(merged, {
			metric_id: id,
			enabled: bucket !== undefined,
			use_friendly_format: neuFriendly,
			horizons: horizonsMap[id] ?? { ...HORIZONS_ALL },
			order: orderOf[id] ?? 0,
			...(bucket ? { bucket } : {}),
		});
		out.push(merged as unknown as BucketWeatherConfigMetric);
	};

	// Erst alle Katalog-Metriken in Katalog-Reihenfolge, dann etwaige
	// Bucket-IDs die (noch) nicht im Katalog stehen.
	for (const id of allCatalogIds(catalog)) emit(id);
	for (const id of [...buckets.primary, ...buckets.secondary, ...buckets.off]) emit(id);

	return out;
}

// =============================================================================
// Issue #365 (Schritt C von #361) — 4-Kanal-Live-Vorschau (AC-1..AC-4)
// =============================================================================
//
// Spec: docs/specs/modules/issue_365_channel_preview_mobile.md
// Design: docs/design/epic_331_output_layout/screen-metrics-editor.jsx (Z. 555-667)

export interface BucketSummary {
	spalten: number;
	detail: number;
	skala: number;
}

/**
 * AC-4: Bucket-bewusste Preset-Zusammenfassung für den SavePresetDialog.
 * - spalten: |primary|
 * - detail:  |secondary|
 * - skala:   aktive (primary+secondary) Metriken mit friendlyMap[id]===true.
 *            off-Metriken zählen NICHT.
 */

// =============================================================================
// Issue #587 AC-2 — diffHighlight (Diff-Aufleuchten)
// =============================================================================

export type HighlightKind = 'added' | 'removed' | 'moved' | 'mode' | 'preset';

export interface Highlight {
	id: string | null;
	kind: HighlightKind;
}

export interface WeatherSnapshot {
	columns: string[];
	mode: Record<string, 'raw' | 'indicator'>;
	presetId: string;
}

/**
 * Vergleicht zwei WeatherSnapshot-Objekte und liefert eine Highlight-Beschreibung
 * der ersten relevanten Änderung zurück.
 *
 * Präzedenz (oben = höher):
 * 1. presetId≠ UND Spaltenmenge unterschiedlich → { id:null, kind:'preset' }
 * 2. genau eine neue id → { id, kind:'added' }
 * 3. genau eine entfernte id → { id, kind:'removed' }
 * 4. gleiche Menge, andere Reihenfolge → { id:<erste verschobene>, kind:'moved' }
 * 5. gleiche Spalten, ein mode[id] unterschiedlich → { id, kind:'mode' }
 * 6. sonst → null
 */
export function diffHighlight(prev: WeatherSnapshot, next: WeatherSnapshot): Highlight | null {
	// F001-Härtung: Duplikate in columns entfernen (erstes Vorkommen behalten),
	// damit der moved-Vergleich keine Phantom-Ergebnisse durch undefined liefert.
	const dedupCols = (cols: string[]) => [...new Set(cols)];
	const prevCols = dedupCols(prev.columns);
	const nextCols = dedupCols(next.columns);

	const prevSet = new Set(prevCols);
	const nextSet = new Set(nextCols);

	// Regel 1: preset gewechselt + Spaltenmenge geändert
	if (prev.presetId !== next.presetId) {
		const setsEqual = prevSet.size === nextSet.size && [...prevSet].every((id) => nextSet.has(id));
		if (!setsEqual) {
			return { id: null, kind: 'preset' };
		}
	}

	// Diff der Mengen
	const added = nextCols.filter((id) => !prevSet.has(id));
	const removed = prevCols.filter((id) => !nextSet.has(id));

	// Regel 2: genau eine Spalte hinzugefügt
	if (added.length === 1 && removed.length === 0) {
		return { id: added[0], kind: 'added' };
	}

	// Regel 3: genau eine Spalte entfernt
	if (removed.length === 1 && added.length === 0) {
		return { id: removed[0], kind: 'removed' };
	}

	// Regel 4: gleiche Menge, andere Reihenfolge
	if (added.length === 0 && removed.length === 0) {
		for (let i = 0; i < prevCols.length; i++) {
			if (prevCols[i] !== nextCols[i]) {
				return { id: prevCols[i], kind: 'moved' };
			}
		}

		// Regel 5: gleiche Spalten + gleiche Reihenfolge, aber ein mode geändert
		const allIds = prevCols;
		for (const id of allIds) {
			const prevMode = prev.mode[id] ?? 'raw';
			const nextMode = next.mode[id] ?? 'raw';
			if (prevMode !== nextMode) {
				return { id, kind: 'mode' };
			}
		}
	}

	return null;
}

export function buildBucketSummary(
	buckets: Buckets,
	friendlyMap: Record<string, boolean>,
): BucketSummary {
	const active = [...buckets.primary, ...buckets.secondary];
	const skala = active.filter((id) => friendlyMap[id] === true).length;
	return { spalten: buckets.primary.length, detail: buckets.secondary.length, skala };
}
