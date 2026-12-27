// TDD RED: Epic #138 Phase 2 — Metriken-Editor UI-Komponenten (Issues #174–178)
//
// Spec: docs/specs/modules/epic_138_174_178_metriken_ui.md
//
// Tests scheitern absichtlich (RED): metricsEditor.ts existiert noch nicht.
//
// Ausfuehrung:
//   cd frontend && node --experimental-strip-types --test \
//     src/lib/components/trip-detail/metricsEditor.test.ts

import { test } from 'node:test';
import assert from 'node:assert/strict';

import {
	buildDirtySnapshot,
	isDirty,
	countActiveInCategory,
	selectTableColumns,
} from './metricsEditor.ts';

// TDD RED: Issue #364 (Schritt B von #361) — Bucket-Editor-Logik.
// Spec: docs/specs/modules/issue_364_metrics_editor_buckets.md (AC-1..AC-8).
// Design: docs/design/epic_331_output_layout/screen-metrics-editor.jsx.
//
// Diese Importe zielen auf NOCH NICHT existierende Exporte aus
// metricsEditor.ts → in der RED-Phase schlägt der Import fehl (undefined),
// jeder #364-Test ist rot. KEINE Mocks (pure functions).
import * as editor from './metricsEditor.ts';

// =============================================================================
// dirty-State — buildDirtySnapshot + isDirty (AC-1, AC-2)
// =============================================================================

test('buildDirtySnapshot > serialisiert enabledMap und friendlyMap', () => {
	const enabledMap = { temperature: true, wind: false };
	const friendlyMap = { wind_direction: true };
	const snapshot = buildDirtySnapshot(enabledMap, friendlyMap);
	assert.equal(typeof snapshot, 'string');
	const parsed = JSON.parse(snapshot);
	assert.deepEqual(parsed.enabledMap, enabledMap);
	assert.deepEqual(parsed.friendlyMap, friendlyMap);
});

test('isDirty > false wenn enabledMap und friendlyMap unveraendert', () => {
	const enabledMap = { temperature: true, wind: false };
	const friendlyMap = { wind_direction: true };
	const snapshot = buildDirtySnapshot(enabledMap, friendlyMap);
	assert.equal(isDirty(enabledMap, friendlyMap, snapshot), false);
});

test('isDirty > true wenn enabledMap geaendert', () => {
	const orig = { temperature: true, wind: false };
	const origFriendly = { wind_direction: true };
	const snapshot = buildDirtySnapshot(orig, origFriendly);
	const changed = { temperature: false, wind: false }; // temperature geaendert
	assert.equal(isDirty(changed, origFriendly, snapshot), true);
});

test('isDirty > true wenn friendlyMap geaendert', () => {
	const origEnabled = { temperature: true };
	const origFriendly = { wind_direction: true };
	const snapshot = buildDirtySnapshot(origEnabled, origFriendly);
	const changedFriendly = { wind_direction: false }; // false statt true
	assert.equal(isDirty(origEnabled, changedFriendly, snapshot), true);
});

test('isDirty > false bei leerem Snapshot (initialer Zustand)', () => {
	const enabledMap = { temperature: true };
	const friendlyMap = {};
	const snapshot = buildDirtySnapshot(enabledMap, friendlyMap);
	assert.equal(isDirty(enabledMap, friendlyMap, snapshot), false);
});

// =============================================================================
// countActiveInCategory — MetricGroup-Zaehler (AC-3, AC-8)
// =============================================================================

test('countActiveInCategory > zaehlt aktivierte Metriken in einer Kategorie', () => {
	const metricIds = ['temperature', 'wind_chill', 'humidity'];
	const enabledMap = { temperature: true, wind_chill: false, humidity: true };
	assert.equal(countActiveInCategory(metricIds, enabledMap), 2);
});

test('countActiveInCategory > gibt 0 zurueck wenn keine aktiv', () => {
	const metricIds = ['temperature', 'wind_chill'];
	const enabledMap = { temperature: false, wind_chill: false };
	assert.equal(countActiveInCategory(metricIds, enabledMap), 0);
});

test('countActiveInCategory > gibt totalCount zurueck wenn alle aktiv', () => {
	const metricIds = ['temperature', 'wind_chill'];
	const enabledMap = { temperature: true, wind_chill: true };
	assert.equal(countActiveInCategory(metricIds, enabledMap), 2);
});

test('countActiveInCategory > behandelt fehlende Eintraege in enabledMap als false', () => {
	const metricIds = ['temperature', 'wind_chill'];
	const enabledMap = { temperature: true }; // wind_chill nicht in Map
	assert.equal(countActiveInCategory(metricIds, enabledMap), 1);
});

// =============================================================================
// selectTableColumns — TablePreview Spaltenauswahl (AC-5)
// =============================================================================

test('selectTableColumns > gibt nur aktivierte Metriken zurueck', () => {
	const catalog = {
		temperature: [
			{ id: 'temperature', label: 'Temperatur', unit: '°C', category: 'temperature', default_enabled: true, has_friendly_format: false },
			{ id: 'wind_chill', label: 'Gefühlte Temp.', unit: '°C', category: 'temperature', default_enabled: false, has_friendly_format: false },
		],
		wind: [
			{ id: 'wind', label: 'Wind', unit: 'km/h', category: 'wind', default_enabled: true, has_friendly_format: false },
		],
	};
	const enabledMap = { temperature: true, wind_chill: false, wind: true };
	const cols = selectTableColumns(catalog, enabledMap);
	const ids = cols.map((c: { id: string }) => c.id);
	assert.ok(ids.includes('temperature'), 'temperature sollte enthalten sein');
	assert.ok(ids.includes('wind'), 'wind sollte enthalten sein');
	assert.equal(ids.includes('wind_chill'), false, 'wind_chill sollte nicht enthalten sein');
});

test('selectTableColumns > gibt leeres Array bei leerer enabledMap', () => {
	const catalog = {
		temperature: [
			{ id: 'temperature', label: 'Temperatur', unit: '°C', category: 'temperature', default_enabled: true, has_friendly_format: false },
		],
	};
	const cols = selectTableColumns(catalog, { temperature: false });
	assert.equal(cols.length, 0);
});

test('selectTableColumns > folgt der Kategorienfolge der Katalog-Antwort (wind vor temperature, #4020 B1)', () => {
	const catalog = {
		wind: [
			{ id: 'wind', label: 'Wind', unit: 'km/h', category: 'wind', default_enabled: true, has_friendly_format: false },
		],
		temperature: [
			{ id: 'temperature', label: 'Temperatur', unit: '°C', category: 'temperature', default_enabled: true, has_friendly_format: false },
		],
	};
	const enabledMap = { wind: true, temperature: true };
	const cols = selectTableColumns(catalog, enabledMap);
	// #4020 B1: keine feste Kategorienliste mehr; die Schluesselfolge der Antwort (/api/metrics) gilt.
	assert.equal(cols[0].id, 'wind');
	assert.equal(cols[1].id, 'temperature');
});

// =============================================================================
// Issue #364 (Schritt B) — Bucket-Editor-Logik (AC-1..AC-8)
// =============================================================================
// Funktionen move/channelOverflow/CHANNEL_COL_BUDGET/buildWeatherConfigMetrics.
// #4020: autoAssign samt METRIC_PRIORITY ohne Produktaufrufer geloescht.

function m(
	id: string,
	category: string,
	has_friendly_format = false,
): { id: string; label: string; unit: string; category: string; default_enabled: boolean; has_friendly_format: boolean } {
	return { id, label: id, unit: '', category, default_enabled: false, has_friendly_format };
}

// Katalog (kategorie-keyed) fuer die Bucket-Editor-Tests.
function buildCatalog(): editor.MetricCatalog {
	return {
		temperature: [m('temperature', 'temperature'), m('wind_chill', 'temperature'), m('humidity', 'temperature')],
		wind: [m('wind', 'wind'), m('gust', 'wind'), m('wind_direction', 'wind', true)],
		precipitation: [m('precipitation', 'precipitation'), m('rain_probability', 'precipitation', true)],
		atmosphere: [m('cloud_total', 'atmosphere', true)],
	};
}

// ---------- AC-2 / AC-6: move zwischen Buckets --------------------------------

test('AC-2: move primary→secondary entfernt aus primary, fügt zu secondary', () => {
	const b: editor.Buckets = { primary: ['temperature', 'wind'], secondary: ['cloud_total'], off: [] };
	const out = editor.move(b, 'wind', 'primary', 'secondary');
	assert.equal(out.primary.includes('wind'), false, 'wind nicht mehr in primary');
	assert.ok(out.secondary.includes('wind'), 'wind jetzt in secondary');
});

test('AC-6: move off→primary fügt zu primary, entfernt aus off', () => {
	const b: editor.Buckets = { primary: ['temperature'], secondary: [], off: ['humidity'] };
	const out = editor.move(b, 'humidity', 'off', 'primary');
	assert.ok(out.primary.includes('humidity'), 'humidity jetzt in primary');
	assert.equal(out.off.includes('humidity'), false, 'humidity nicht mehr in off');
});

test('AC-6: move off→secondary fügt zu secondary, entfernt aus off', () => {
	const b: editor.Buckets = { primary: [], secondary: ['wind'], off: ['humidity'] };
	const out = editor.move(b, 'humidity', 'off', 'secondary');
	assert.ok(out.secondary.includes('humidity'));
	assert.equal(out.off.includes('humidity'), false);
});

test('F001: move mit ID die NICHT in `from` liegt ist No-Op (keine Phantom-ID)', () => {
	const b: editor.Buckets = { primary: ['temperature'], secondary: ['cloud_total'], off: [] };
	const out = editor.move(b, 'nichtvorhanden', 'primary', 'secondary');
	// Phantom-ID darf NICHT in secondary auftauchen …
	assert.equal(out.secondary.includes('nichtvorhanden'), false);
	// … und die Buckets bleiben inhaltlich unverändert.
	assert.deepEqual(out.primary, ['temperature']);
	assert.deepEqual(out.secondary, ['cloud_total']);
	assert.deepEqual(out.off, []);
});

// ---------- AC-5: channelOverflow / CHANNEL_COL_BUDGET ------------------------

// Issue #1719 S3 (GREEN, Bestandstest umgedreht): Telegram-Budget von 8 auf 7
// korrigiert — die 8. vom Backend gerenderte Telegram-Spalte ist die
// Uhrzeit, keine Metrik (channel_layout.py:110, metric_slots = limit - 1).
test('AC-5: CHANNEL_COL_BUDGET — telegram 7, sms 0, email unbegrenzt (#610: kein signal)', () => {
	assert.equal(editor.CHANNEL_COL_BUDGET.telegram, 7);
	assert.equal(editor.CHANNEL_COL_BUDGET.sms, 0);
	assert.equal(editor.CHANNEL_COL_BUDGET.email, Infinity);
	assert.ok(!('signal' in editor.CHANNEL_COL_BUDGET), 'signal darf nicht in CHANNEL_COL_BUDGET sein');
});

// Issue #1719 S3: Budget=7, daher erst ab 8 Spalten überschritten.
test('AC-5: channelOverflow bei 8 primary → Telegram überschritten', () => {
	const ov = editor.channelOverflow(8);
	assert.equal(ov.telegram, true, 'Telegram-Budget 7 überschritten bei 8 Spalten');
	assert.equal(ov.email, false, 'Email-Budget unbegrenzt');
	assert.ok(!('signal' in ov), 'signal darf nicht in channelOverflow sein');
});

test('AC-5: channelOverflow bei 7 primary → Telegram exakt am Limit (nicht überschritten)', () => {
	const ov = editor.channelOverflow(7);
	assert.equal(ov.telegram, false, '7 == Budget ist noch ok');
	assert.equal(ov.email, false);
});

// ---------- AC-7 / AC-4: buildWeatherConfigMetrics (Round-Trip-Shape) ---------

test('AC-7: buildWeatherConfigMetrics setzt bucket + lückenlosen order je Bucket', () => {
	const buckets: editor.Buckets = {
		primary: ['temperature', 'wind'],
		secondary: ['cloud_total'],
		off: ['humidity'],
	};
	const out = editor.buildWeatherConfigMetrics(buckets, {}, {}, buildCatalog());
	const byId: Record<string, editor.BucketWeatherConfigMetric> =
		Object.fromEntries(out.map((x) => [x.metric_id, x]));

	assert.equal(byId['temperature'].enabled, true);
	assert.equal(byId['temperature'].bucket, 'primary');
	assert.equal(byId['temperature'].order, 0);
	assert.equal(byId['wind'].bucket, 'primary');
	assert.equal(byId['wind'].order, 1);

	assert.equal(byId['cloud_total'].enabled, true);
	assert.equal(byId['cloud_total'].bucket, 'secondary');
	assert.equal(byId['cloud_total'].order, 0); // lückenlos pro Bucket

	assert.equal(byId['humidity'].enabled, false);
});

test('AC-4: buildWeatherConfigMetrics spiegelt use_friendly_format aus friendlyMap', () => {
	const buckets: editor.Buckets = {
		primary: ['wind', 'temperature'],
		secondary: [],
		off: [],
	};
	// wind ist indicatorCapable → friendlyMap greift; temperature nicht.
	const friendlyMap = { wind: false, wind_direction: true };
	const out = editor.buildWeatherConfigMetrics(buckets, friendlyMap, {}, buildCatalog());
	const byId: Record<string, editor.BucketWeatherConfigMetric> =
		Object.fromEntries(out.map((x) => [x.metric_id, x]));
	assert.equal(byId['wind'].use_friendly_format, false, 'wind: friendlyMap=false → Rohwert');
});

test('AC-4: buildWeatherConfigMetrics gibt horizons aus horizonsMap durch', () => {
	const buckets: editor.Buckets = { primary: ['temperature'], secondary: [], off: [] };
	const horizons = { today: true, tomorrow: false, day_after: true };
	const out = editor.buildWeatherConfigMetrics(buckets, {}, { temperature: horizons }, buildCatalog());
	const byId: Record<string, editor.BucketWeatherConfigMetric> =
		Object.fromEntries(out.map((x) => [x.metric_id, x]));
	assert.deepEqual(byId['temperature'].horizons, horizons);
});

// =============================================================================
// Issue #587 — bucketsToColumns: verlustfreie Migration secondary → primary
// =============================================================================

test('bucketsToColumns: primary zuerst, dann secondary, off ignoriert', () => {
	const b = { primary: ['temperature', 'wind'], secondary: ['cloud_total'], off: ['humidity'] };
	const cols = editor.bucketsToColumns(b);
	assert.deepEqual(cols, ['temperature', 'wind', 'cloud_total']);
});

test('bucketsToColumns: Duplikate zwischen primary und secondary werden entfernt', () => {
	const b = { primary: ['temperature', 'wind'], secondary: ['wind', 'cloud_total'], off: [] };
	const cols = editor.bucketsToColumns(b);
	// 'wind' kommt nur einmal vor (erstes Vorkommen = primary behält Vorrang)
	assert.deepEqual(cols, ['temperature', 'wind', 'cloud_total']);
});

test('bucketsToColumns: leere primary + leere secondary → leeres Array', () => {
	const b = { primary: [], secondary: [], off: ['humidity'] };
	const cols = editor.bucketsToColumns(b);
	assert.deepEqual(cols, []);
});

test('bucketsToColumns: nur secondary → secondary wird zu Spaltenliste', () => {
	const b = { primary: [], secondary: ['cloud_total', 'wind_chill'], off: [] };
	const cols = editor.bucketsToColumns(b);
	assert.deepEqual(cols, ['cloud_total', 'wind_chill']);
});

test('bucketsToColumns: migriertes Ergebnis hat leere secondary (WeatherMetricsTab-Muster)', () => {
	// Simuliert initFromTrip: nach bucketsToColumns wird secondary=[].
	const b = { primary: ['temperature'], secondary: ['cloud_total'], off: ['humidity'] };
	const merged = editor.bucketsToColumns(b);
	const migratedBuckets = { primary: merged, secondary: [] as string[], off: b.off };
	assert.deepEqual(migratedBuckets.secondary, []);
	assert.ok(migratedBuckets.primary.includes('temperature'));
	assert.ok(migratedBuckets.primary.includes('cloud_total'));
	assert.ok(migratedBuckets.off.includes('humidity'));
});

// F002-Fix: onToggleMetric mit active=true → primary, nie secondary
test('F002-fix: move off→primary (toggle active=true) — keine Metrik landet in secondary', () => {
	// Simuliert onToggleMetric: from='off', to='primary' (nach #587-Fix)
	const b: editor.Buckets = { primary: ['temperature'], secondary: [], off: ['humidity'] };
	const result = editor.move(b, 'humidity', 'off', 'primary');
	assert.equal(result.secondary.length, 0, 'secondary bleibt leer nach Toggle-Aktivierung');
	assert.ok(result.primary.includes('humidity'), 'humidity landet in primary');
	assert.equal(result.off.includes('humidity'), false, 'humidity nicht mehr in off');
});

// =============================================================================
// Issue #365 (Schritt C von #361) — 4-Kanal-Live-Vorschau (AC-4)
// =============================================================================
//
// Spec: docs/specs/modules/issue_365_channel_preview_mobile.md
// Design: docs/design/epic_331_output_layout/screen-metrics-editor.jsx (Z. 555-667)
//
// AC-1..AC-3 (applyChannel/ChannelLayout) sind mit #1741 entfallen: 0
// Produktiv-Aufrufer (geprüft gegen WeatherMetricsTab.svelte-Importliste),
// toter Pfad wie das Backend-Gegenstück ChannelLayout.detail_metrics.

// ---------- AC-4: bucket-bewusste Preset-Summary ------------------------------

test('AC-4: buildBucketSummary zählt Spalten, Detail und Skala', () => {
	const buckets: editor.Buckets = {
		primary: ['temperature', 'wind'],      // wind ist indicatorCapable
		secondary: ['cloud_total', 'humidity'], // cloud_total ist indicatorCapable
		off: ['gust'],
	};
	// wind=Skala (true), cloud_total=Skala (true), humidity=Roh (false).
	const friendlyMap = { wind: true, cloud_total: true, humidity: false };
	const s = editor.buildBucketSummary(buckets, friendlyMap);
	assert.equal(s.spalten, 2, '2 Spalten (primary)');
	assert.equal(s.detail, 2, '2 Detail (secondary)');
	// Skala = aktive + indicatorCapable + friendlyMap===true: wind + cloud_total.
	assert.equal(s.skala, 2, 'wind + cloud_total als Skala');
});

test('AC-4: buildBucketSummary ignoriert off-Metriken bei der Skala-Zählung', () => {
	const buckets: editor.Buckets = {
		primary: ['temperature'],
		secondary: [],
		off: ['wind'], // off + indicatorCapable + true → zählt NICHT
	};
	const s = editor.buildBucketSummary(buckets, { wind: true });
	assert.equal(s.spalten, 1);
	assert.equal(s.detail, 0);
	assert.equal(s.skala, 0, 'off-Metrik darf nicht als Skala zählen');
});
