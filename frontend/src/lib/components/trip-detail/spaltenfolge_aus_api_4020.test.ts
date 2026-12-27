// TDD RED — Issue #4020 Scheibe B1, AC-1 (Ausnahmeliste Frontend, ADR-0127 Nr. 3): die Spalten des Trip-Hubs
// (`selectTableColumns`, gelesen über `shared/trip-metrics/tripActiveMetricNames.ts`) folgen der Kategorienfolge
// der `/api/metrics`-Antwort. Eine feste Kategorienliste im Frontend (`CATEGORY_ORDER`) entfällt.
//
// Spec: docs/specs/modules/ausnahmeliste_frontend_scheibe_b1.md (AC-1)
//
//   cd frontend && npm test -- src/lib/components/trip-detail/spaltenfolge_aus_api_4020.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';

import * as editor from './metricsEditor.ts';
import { selectTableColumns, type MetricCatalog } from './metricsEditor.ts';
import { resolveTripMetricsOverviewState } from '../shared/trip-metrics/tripActiveMetricNames.ts';
import { live } from '../shared/wetter-tab/__tests__/wetterTabDaten.ts';

const eintrag = (id: string, category: string) => ({
	id,
	label: id,
	label_de: id,
	unit: '',
	category,
	default_enabled: true,
	has_friendly_format: false
});

/** Katalog in vorgegebener Kategorienfolge (die Schlüsselfolge der Antwort ist die Folge). */
function katalog(folge: string[]): MetricCatalog {
	const k: Record<string, unknown[]> = {};
	for (const cat of folge) k[cat] = [eintrag(`${cat}_a`, cat), eintrag(`${cat}_b`, cat)];
	return k as MetricCatalog;
}

const alleAn = (k: MetricCatalog): Record<string, boolean> =>
	Object.fromEntries(Object.values(k).flatMap((l) => l.map((e) => [e.id, true])));

describe('#4020 B1 AC-1: Trip-Hub-Spalten in der Kategorienfolge der API', () => {
	test('metricsEditor führt keine eigene Kategorienliste mehr (CATEGORY_ORDER entfällt)', () => {
		assert.equal((editor as Record<string, unknown>).CATEGORY_ORDER, undefined, 'CATEGORY_ORDER ist noch exportiert');
	});

	test('Antwort in anderer Schlüsselfolge: Spalten folgen der Antwort, nicht einer festen Liste', () => {
		const folge = ['winter', 'atmosphere', 'wind', 'temperature', 'precipitation'];
		const k = katalog(folge);
		const kategorien = selectTableColumns(k, alleAn(k)).map((e) => e.category);
		assert.deepEqual([...new Set(kategorien)], folge);
	});

	test('innerhalb einer Kategorie bleibt die Folge der Antwort, nur aktivierte Metriken', () => {
		const k = katalog(['wind', 'temperature']);
		const ids = selectTableColumns(k, { temperature_b: true, wind_b: true, wind_a: true, temperature_a: false }).map((e) => e.id);
		assert.deepEqual(ids, ['wind_a', 'wind_b', 'temperature_b']);
	});

	test('echte /api/metrics-Antwort: Spaltenfolge = Kategorien- und Eintragsfolge der Antwort', () => {
		const k = live().metrics as unknown as MetricCatalog;
		const soll = Object.values(k).flatMap((l) => l.map((e) => e.id));
		assert.deepEqual(
			selectTableColumns(k, alleAn(k)).map((e) => e.id),
			soll
		);
		// Trip-Hub (Leser über tripActiveMetricNames): Namen in derselben Folge.
		const metrics = [...soll].reverse().map((metric_id) => ({ metric_id, enabled: true }));
		const stand = resolveTripMetricsOverviewState(metrics as never, k);
		assert.equal(stand.kind, 'selected');
		assert.equal((stand as { names: string[] }).names.length, soll.length);
	});
});
