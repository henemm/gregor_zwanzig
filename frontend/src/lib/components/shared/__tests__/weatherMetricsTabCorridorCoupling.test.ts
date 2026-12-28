// TDD RED — Issue #1311, Scheibe C1 von Epic #1301: Entkopplung notify <->
// active_metrics (AC-3). #4020 C2: der Route-Pool-Teil (AC-5) ist geloescht.
// AC-4/AC-7-Anteile, die schon heute
// gruen sind, laufen hier als markierte Regressions-Anker mit — sie duerfen
// durch die C1-Aenderung NICHT brechen.
//
// Spec: docs/specs/modules/compare_weather_metrics_tab.md
//   § Implementation Details Abschnitt 3 (notify-Entkopplung),
//   § AC-3, AC-4, AC-5, AC-7, AC-9
//
// Ausfuehrung:
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types \
//     --test src/lib/components/shared/__tests__/weatherMetricsTabCorridorCoupling.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';

import {
	buildComparePool,
	buildCompareCorridorSavePayload,
} from '../wetter-tab/corridorEditorState.ts';
import { buildComparePresetSavePayload, type CompareEditorEdits } from '../../compare/compareEditorSave.ts';
import type { ComparePreset } from '../../../types.ts';
// Issue #1350 Teil 3: buildComparePool() braucht seit der SSoT-Migration ein
// explizites `defs`-Argument (vorher Modul-Konstante COMPARE_METRIC_DEFS).
// Dieser Test braucht nur wind_max_kmh -> minimale, lokale Fixture statt des
// vollen 25-Eintraege-Katalogs (der lebt in corridorEditorState.test.ts).
import { buildCompareMetricDefs } from '../wetter-tab/compareMetricCatalogLoader.ts';

const TEST_DEFS = buildCompareMetricDefs({
	metrics: [
		{ key: 'wind_max_kmh', label: 'Windspitzen', unit: 'km/h', decimals: 0, higherIsBetter: false, kind: 'range', rangeMin: 0, rangeMax: 100, step: 5, alarmCapable: true },
	],
});

// ════════════════════════════════════════════════════════════════════════
// AC-3: notify entkoppelt von active_metrics — Alarm-Funktion bleibt.
// ════════════════════════════════════════════════════════════════════════
describe('buildCompareCorridorSavePayload — AC-3 Entkopplung notify <-> active_metrics', () => {
	test('notify=true veraendert activeMetricKeys NICHT MEHR (reiner Pass-Through von original.activeMetricKeys)', () => {
		const { rows } = buildComparePool([
			{ metric: 'wind_max_kmh', range: [0, 50], notify: true, mark: false },
		], TEST_DEFS);
		const payload = buildCompareCorridorSavePayload(rows, [], {
			idealRanges: {},
			activeMetricKeys: [], // original hatte die Metrik NICHT aktiv
			metricAlertLevels: {},
		});
		assert.deepEqual(
			payload.activeMetricKeys,
			[],
			'AC-3 FAIL: notify=true hat wind_max_kmh trotzdem in active_metrics eingetragen — ' +
				'die Alarm-Checkbox darf die Mail-Metrikauswahl nicht mehr steuern (Ist: activeSet.add via notify, corridorEditorState.ts:432)'
		);
	});

	test('notify=false entfernt eine Metrik NICHT MEHR aus activeMetricKeys', () => {
		const { rows } = buildComparePool([
			{ metric: 'wind_max_kmh', range: [0, 50], notify: false, mark: true },
		], TEST_DEFS);
		const payload = buildCompareCorridorSavePayload(rows, [], {
			idealRanges: {},
			activeMetricKeys: ['wind_max_kmh'], // original hatte die Metrik aktiv (z.B. ueber den neuen Wetter-Tab gesetzt)
			metricAlertLevels: {},
		});
		assert.deepEqual(
			payload.activeMetricKeys,
			['wind_max_kmh'],
			'AC-3 FAIL: notify=false hat wind_max_kmh aus active_metrics entfernt — das darf nur noch der ' +
				'Wetter-Metriken-Tab tun, nicht das Alarm-Haekchen (Ist: activeSet.delete via notify, corridorEditorState.ts:432)'
		);
	});

	// Issue #1371 AC-2/AC-3: "Warnen" ist aus dem Reiter Wertebereiche entfernt —
	// der Save-Pfad darf metricAlertLevels ab sofort gar nicht mehr aus notify
	// ableiten (auch nicht "off" fuer entfernte Zeilen). Ersetzt den alten
	// Regressions-Anker "notify steuert weiterhin metricAlertLevels".
	test('#1371 AC-2: notify=true veraendert metricAlertLevels NICHT (reiner Pass-Through von original)', () => {
		const { rows } = buildComparePool([
			{ metric: 'wind_max_kmh', range: [0, 50], notify: true, mark: false },
		], TEST_DEFS);
		const payload = buildCompareCorridorSavePayload(rows, [], {
			idealRanges: {},
			activeMetricKeys: [],
			metricAlertLevels: { wind_max_kmh: 'sensibel' },
		});
		assert.deepEqual(payload.metricAlertLevels, { wind_max_kmh: 'sensibel' }, '#1371 FAIL: metricAlertLevels veraendert');
	});

	test('#1371 AC-2/AC-3: notify=false setzt metricAlertLevels NICHT mehr auf "off"', () => {
		const { rows } = buildComparePool([
			{ metric: 'wind_max_kmh', range: [0, 50], notify: false, mark: true },
		], TEST_DEFS);
		const payload = buildCompareCorridorSavePayload(rows, [], {
			idealRanges: {},
			activeMetricKeys: ['wind_max_kmh'],
			metricAlertLevels: { wind_max_kmh: 'sensibel' },
		});
		assert.equal(payload.metricAlertLevels.wind_max_kmh, 'sensibel', '#1371 FAIL: auf "off" gesetzt');
	});

	// Regressions-Anker (F003, AC-7-Kern): unknownCorridors-Pass-Through darf
	// durch die notify-Entkopplung nicht angetastet werden.
	test('Regressions-Anker (AC-7): unknownCorridors bleiben unveraendert an corridors[] angehaengt', () => {
		const { rows } = buildComparePool([
			{ metric: 'wind_max_kmh', range: [0, 50], notify: true, mark: false },
		], TEST_DEFS);
		const unknown = [{ metric: 'foo_bar', range: [1, 2] as [number, number], notify: false, mark: true }];
		const payload = buildCompareCorridorSavePayload(
			rows,
			[],
			{ idealRanges: {}, activeMetricKeys: [], metricAlertLevels: {} },
			unknown
		);
		assert.deepEqual(
			payload.corridors.find((c) => c.metric === 'foo_bar'),
			{ metric: 'foo_bar', range: [1, 2], notify: false, mark: true },
			'Regression (AC-7): unknownCorridors-Pass-Through ist nach der notify-Entkopplung nicht mehr intakt'
		);
	});
});

// ════════════════════════════════════════════════════════════════════════
// AC-4 (teilbarer Kern-Anteil): compareEditorSave.ts's undefined-Check fuer
// activeMetricKeys ist HEUTE schon korrekt (Round-Trip via `...original`).
// Kein neuer RED-Test noetig — hier als Regressions-Anker dokumentiert, damit
// die C1-Aenderung an corridorEditorState.ts diesen Pfad nicht versehentlich
// mit-beeinflusst (die beiden Module sind unabhaengig, buildCompareCorridorSavePayload
// liefert IMMER ein activeMetricKeys-Array, den Aufrufer (Wetter-Tab) muss
// selbst entscheiden, ob er `edits.activeMetricKeys` ueberhaupt setzt).
// ════════════════════════════════════════════════════════════════════════
describe('buildComparePresetSavePayload — AC-4 Regressions-Anker (bereits heute gruen)', () => {
	test('activeMetricKeys=undefined (Tab nie geoeffnet) laesst display_config.active_metrics unangetastet', () => {
		const original: ComparePreset = {
			id: 'p1',
			name: 'Test',
			location_ids: ['a', 'b'],
			profil: 'ALLGEMEIN',
			display_config: { active_metrics: ['temp_max_c'], region: 'gr20' },
		} as ComparePreset;
		const edits: CompareEditorEdits = {
			name: 'Test',
			activityProfile: null,
			pickedIds: ['a', 'b'],
			region: 'gr20',
			idealRanges: {},
			// activeMetricKeys bewusst NICHT gesetzt (Tab nie geoeffnet, kein Klick)
		};
		const { body } = buildComparePresetSavePayload(original, edits);
		assert.deepEqual(
			(body.display_config as Record<string, unknown>).active_metrics,
			['temp_max_c'],
			'AC-4 Regression: display_config.active_metrics wurde veraendert, obwohl der Wetter-Metriken-Tab nie geoeffnet wurde'
		);
	});
});

// #4020 C2: der AC-5-Block (Route-Pool folgt der Wetter-Tab-Auswahl) entfaellt mit dem
// toten Route-Teil von corridorEditorState.ts.
