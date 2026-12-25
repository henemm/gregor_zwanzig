// TDD RED — Issue #2276 Scheibe S6f (Epic #2345): Bridge-Umzug. Dieser Teil
// der ehemaligen `compare_hub_wizard_bridge.test.ts` (Issue #1256 Scheibe 6/7,
// AC-33/AC-34, Edge Case Z.1020, Issue #2276 S3/#1703 S8) testet
// `buildHubPutPayload`/`snapshotForRollback`/`buildToggleActivePutPayload`,
// jetzt aus `../compareHubPersistenz.ts`.
//
// Spec: docs/specs/modules/rework_2276_s6f_bridge_umzug.md — AC-1 (Test-Plan:
//   `compare_hub_wizard_bridge.test.ts` SPLIT + RENAME)
// Vorgaenger-Spec (Funktions-API/Zusicherungen unveraendert):
//   docs/specs/modules/issue_1256_compare_ui_rewire.md § Scheibe 6/7
//
// `compareHubPersistenz.ts` existiert noch NICHT — der Import schlaegt heute
// fehl (RED), bis S6f das Modul anlegt (Umzug byte-identisch aus der
// aufgeloesten Compare-Hub-Klebeschicht).
//
// Reine Verhaltenstests (echter Funktionsaufruf, KEIN Mock, KEINE
// Datei-Inhalt-Pruefung, KEIN DOM-Rendering — Projekt-Idiom analog
// channel_names_label.test.ts).
//
// Ausfuehren:
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types --test \
//     src/lib/components/compare/__tests__/compare_hub_orte_idealwerte_persistenz.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';

import type { ComparePreset } from '../../../types.ts';
import { snapshotForRollback, buildToggleActivePutPayload } from '../compareHubPersistenz.ts';
import { buildComparePresetPartialPayload } from '../compareEditorSave.ts';

// Fixture nach dem echten DTO (compareEditorSave.ts:71-162, routes/compare/[id]/edit/+page.svelte:19-86):
// location_ids/schedule/profil/display_config (region, ideal_ranges, active_metrics,
// metric_alert_levels) + Top-Level `corridors` (Issue #1231 Slice 4). channel_layouts
// ist seit #1351 (AC-6) kein Compare-Feld mehr — ein realistisches Preset führt es nicht.
function makePreset(overrides: Partial<ComparePreset> = {}): ComparePreset {
	return {
		id: 'cmp-42',
		name: 'Skigebiete Tirol',
		location_ids: ['loc-1', 'loc-2', 'loc-3'],
		schedule: 'daily',
		weekday: 0,
		profil: 'wintersport',
		hour_from: 6,
		hour_to: 9,
		empfaenger: ['urlauber@example.com'],
		forecast_hours: 48,
		letzter_versand: undefined,
		top_ort_letzter_versand: null,
		created_at: '2026-01-01T00:00:00Z',
		corridors: [{ metric: 'snow_depth_cm', range: [20, null], notify: true, mark: true, prio: 'hoch' }],
		display_config: {
			region: 'Tirol',
			ideal_ranges: { snow_depth_cm: { min: 20, max: null } },
			active_metrics: ['snow_depth_cm', 'wind_gust'],
			metric_alert_levels: { snow_depth_cm: 'warn', wind_gust: 'mark' }
		},
		...overrides
	};
}

// #3741: die Bloecke um `flushPendingCorridorSave` (Korridor-Edit-Rumpf, F002-Diff-Entscheidung) und
// der Korridor-Teil der Cross-Tab-Faelle (F005) entfielen mit dem toten Wertebereiche-Speicherer. Den
// Rumpf des lebenden Reiters Wetter (nur Eigenfelder) belegt f003_vergleich_speicherer_hub_schlange.test.ts
// (Fall d), die verlustfreie Folge zweier Hub-Schreiber rework_3020_vergleich_parallele_schreiber.test.ts.
// Der Orte-Teil der Cross-Tab-Faelle bleibt:
describe('Fix-Loop 2 (F005, Adversary CRITICAL): Orte-Edit sendet nur Eigenfelder (seit #2375)', () => {
	test('Orte-Edit (Umsortieren, Entfernen) aus veralteter Basis: Rumpf genau { location_ids }', () => {
		const baseline = makePreset();
		for (const newIds of [['loc-3', 'loc-1', 'loc-2'], ['loc-1', 'loc-2']]) {
			const payload = buildComparePresetPartialPayload(baseline.id, { location_ids: newIds });
			assert.deepStrictEqual(
				payload.body,
				{ location_ids: newIds },
				'der Orte-Rumpf darf weder Korridore noch metric_alert_levels der (veralteten) Basis zurueckschreiben'
			);
		}
	});
});

// Issue #2276 S3: der Block „F006 shouldFlushOnWindowPointerUp" entfiel mit dem
// fensterweiten pointerup-Auffang (CompareTabs.svelte) — es gibt nur noch EINEN
// Speicherweg (seit #3741: Reiter Wetter, wetterTabSpeicherung.ts).

describe('Fix-Loop 3 (F007, Adversary CRITICAL): buildToggleActivePutPayload — dritter PUT-Pfad (Pausieren/Aktivieren) muss die frische Baseline nutzen, nicht die eingefrorene preset-Prop', () => {
	test('S6-Edit (Orte-Reorder) -> Toggle: Toggle-Payload enthaelt die frischen location_ids/corridors/metric_alert_levels UND das getoggelte schedule-Feld', () => {
		// Reproduziert exakt den Adversary-Fund (Runde 4, Angriffspunkt 1c): erst
		// ein S6-Edit im Orte-Tab (PUT 1 -> Response wird zur neuen Baseline,
		// identisch zum CompareTabs.svelte-Muster `currentPreset = await
		// api.put(...)`), danach ein Klick auf Pausieren/Aktivieren im
		// Uebersicht-Tab (PUT 2). Vor dem Fix spread'te handleToggleActive die
		// urspruengliche, eingefrorene `preset`-Prop -> der bereits persistierte
		// Orte-Edit (UND metric_alert_levels/corridors) waeren im Toggle-PUT
		// wieder auf den Lade-Zeitpunkt-Stand zurueckgefallen.
		// Seit #2375: der Toggle-Body traegt NUR den Status — die (hier bewusst
		// veraltete) Basis kann weder Orte noch Korridore noch Alarmstufen
		// zurueckschreiben.
		const baseline = makePreset();
		const togglePayload = buildToggleActivePutPayload(baseline, 'daily', 'daily');

		assert.deepStrictEqual(togglePayload.body, { schedule: 'daily', previous_schedule: 'daily' });
		assert.strictEqual(togglePayload.url, `/api/compare/presets/${baseline.id}`);
	});

	test('S6-Edit (Idealwerte, inkl. metric_alert_levels) -> Toggle: Toggle-Payload enthaelt die frische Baseline (umgekehrte Reihenfolge)', () => {
		// Seit #2375: Pausieren traegt nur { schedule, previous_schedule } — auch bei
		// veralteter Basis kann es keine Bandverschiebung/Alarmstufe zuruecksetzen.
		const baseline = makePreset();
		const togglePayload = buildToggleActivePutPayload(baseline, 'manual', 'daily');

		assert.deepStrictEqual(togglePayload.body, { schedule: 'manual', previous_schedule: 'daily' });
	});
});

describe('Edge Case Spec Z.1020: snapshotForRollback liefert einen echten Deep-Copy-Prae-Zustand', () => {
	test('Mutation des Arbeitszustands NACH dem Snapshot veraendert den Snapshot nicht', () => {
		const workingState = { corridors: [{ metric: 'snow_depth_cm', range: [20, null] as [number | null, number | null], notify: true, mark: false }] };
		const snapshot = snapshotForRollback(workingState);

		workingState.corridors[0].range[0] = 999;
		workingState.corridors.push({ metric: 'wind_gust', range: [null, null], notify: false, mark: false });

		assert.deepStrictEqual(
			snapshot,
			{ corridors: [{ metric: 'snow_depth_cm', range: [20, null], notify: true, mark: false }] },
			'der Snapshot muss den Zustand VOR der Mutation zeigen (Deep-Copy, keine geteilten Referenzen)'
		);
	});
});

// Issue #3276 (F005): der Block zum Bearbeiten-Pfad der Kanal-Overrides entfaellt mit
// `flushPendingWeatherMetricsSave` (ohne Produktions-Aufrufer); Altschluessel-Freiheit
// des PUT sichert feat3276_vergleich_ohne_altfelder.test.ts (AC-2).
