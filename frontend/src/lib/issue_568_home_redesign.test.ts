// Issue #568 — Startseite-Redesign (Cockpit + Planungs-/Leerzustand)
//
// Spec: docs/specs/modules/issue_568_home_redesign.md
//
// Verhaltens-Tests für die reinen Helper-Funktionen in cockpitHelpers568.ts
// (dayProgress, setupStepTrip, setupStepCompare, nextPlannedTrip,
// firstIncompleteCompare). Die ursprünglichen Source-Inspection-Tests
// (readFileSync/existsSync gegen QuickAction.svelte/SetupResumeCard.svelte/
// molecules/index.ts/+page.svelte) wurden entfernt — Dateiinhalt-Checks sind
// laut CLAUDE.md verboten (Präzedenz #893).
//
// Ausführung:
//   cd frontend && node --experimental-strip-types --test src/lib/issue_568_home_redesign.test.ts

import { test } from 'node:test';
import assert from 'node:assert/strict';

import {
	dayProgress,
	setupStepTrip,
	setupStepCompare,
	nextPlannedTrip,
	firstIncompleteCompare
} from './utils/cockpitHelpers568.ts';

import type { Trip, ComparePreset } from './types.ts';

// ─── Fixtures ─────────────────────────────────────────────────────────────────

function trip(overrides: Partial<Trip> = {}): Trip {
	return { id: 't1', name: 'Test', stages: [], ...overrides } as Trip;
}

function comparePreset(overrides: Partial<ComparePreset> = {}): ComparePreset {
	return { id: 'c1', name: 'Test', locations: [], ...overrides } as ComparePreset;
}

const NOW = new Date('2026-06-10T09:00:00Z');

// ─── Helper-Tests (pure functions) ────────────────────────────────────────────

test('#568 dayProgress: Tag 3 von 12 → 25 %', () => {
	const result = dayProgress(3, 12);
	assert.strictEqual(result, 25, 'dayProgress(3, 12) muss 25 % sein');
});

test('#568 dayProgress: erster Tag (1 von 1) → 100 %', () => {
	assert.strictEqual(dayProgress(1, 1), 100);
});

test('#568 dayProgress: 0 von 0 → 0 % (kein Division-by-zero)', () => {
	assert.strictEqual(dayProgress(0, 0), 0);
});

// #3813 (ADR-0109): drei Schritte je Reiter — Etappen · Wetter · Zustellung.
test('#568 setupStepTrip: leerer Trip → Etappen und Wetter offen, Zustellung nach Slot-Regel', () => {
	const steps = setupStepTrip(trip());
	assert.strictEqual(steps.length, 3);
	assert.ok(steps.slice(0, 2).every((s) => !s.done), 'Etappen und Wetter sollten offen sein');
	// Issue #2422 S3 (Verdikt N2): ein Trip ohne report_config bekommt sein
	// Briefing (Versand-Regel reportSlotAktiv) — die Anzeige folgt derselben Regel.
	assert.strictEqual(steps[2].done, true, 'Zustellung: ohne report_config liefert der Versand aus');
});

test('#568 setupStepTrip: Trip mit 1 Stage ohne Datum → Etappen offen', () => {
	const t = trip({ stages: [{ id: 's1', name: 'D1', waypoints: [] } as unknown as import('./types.ts').Stage] });
	const steps = setupStepTrip(t);
	assert.strictEqual(steps[0].label, 'Etappen');
	assert.strictEqual(steps[0].done, false, 'Etappen-Schritt: kein Datum → offen');
});

test('#568 setupStepTrip: vollständiger Trip → alle 3 Schritte done', () => {
	const t = trip({
		stages: [{ id: 's1', name: 'D1', date: '2026-07-01', waypoints: [] }],
		display_config: {
			metrics: [{ metric_id: 'wind_speed', enabled: true, use_friendly_format: false }]
		},
		report_config: {
			morning_enabled: true,
			evening_enabled: false
		}
	});
	const steps = setupStepTrip(t);
	assert.strictEqual(steps.length, 3);
	assert.ok(steps.every((s) => s.done), 'Vollständiger Trip: alle Schritte done');
});

// #3813: „Was steht wo“ (`placements`) ist Teil des Reiters Wetter und kein eigener
// Schritt mehr; die Tabelle allein macht den Schritt Wetter nicht erledigt.
test('#3813 setupStepTrip: nur Tabelle „Was steht wo“, keine Metriken → Wetter offen', () => {
	const steps = setupStepTrip(trip({
		display_config: { placements: { rows: [{ metric_id: 'wind_max_kmh', places: { email: ['tabelle'] } }] } } as Trip['display_config']
	}));
	assert.deepEqual(steps.map((s) => s.label), ['Etappen', 'Wetter', 'Zustellung']);
	assert.strictEqual(steps[1].done, false);
});

test('#568 setupStepCompare: leerer Vergleich → Orte offen', () => {
	const steps = setupStepCompare(comparePreset());
	assert.strictEqual(steps.length, 3);
	assert.strictEqual(steps[0].done, false, 'Orte-Schritt: 0 Locations → offen');
});

test('#568 setupStepCompare: 2 location_ids → Orte-Schritt done', () => {
	const steps = setupStepCompare(comparePreset({
		location_ids: ['l1', 'l2']
	}));
	assert.strictEqual(steps[0].done, true, 'Orte-Schritt: 2 location_ids → done');
});

// #3587 (ADR-0107 Nr. 1, Adversary F001): ein Orte-Abo darf genau EINEN Ort haben —
// der Schritt „Orte" gilt dann als erledigt, die Startseite meldet ihn nicht als offen.
test('#3587 setupStepCompare: genau 1 location_id → Orte-Schritt done', () => {
	const steps = setupStepCompare(comparePreset({ location_ids: ['l1'] }));
	assert.strictEqual(steps[0].label, 'Orte');
	assert.strictEqual(steps[0].done, true, 'Orte-Schritt: 1 location_id → done');
});

test('#3587 setupStepCompare: 0 location_ids → Orte-Schritt offen', () => {
	const steps = setupStepCompare(comparePreset({ location_ids: [] }));
	assert.strictEqual(steps[0].done, false, 'Orte-Schritt: 0 location_ids → offen');
});

test('#3587 firstIncompleteCompare: vollständiges Abo mit genau 1 Ort → null', () => {
	const preset = comparePreset({
		location_ids: ['l1'],
		display_config: { active_metrics: ['wind_speed'] }
	});
	(preset as unknown as Record<string, unknown>)['report_config'] = { morning_enabled: true };
	assert.strictEqual(firstIncompleteCompare([preset]), null, '1-Ort-Abo ist vollständig');
});

test('#3587 firstIncompleteCompare: sonst vollständiges Abo ohne Ort → unvollständig', () => {
	const preset = comparePreset({
		location_ids: [],
		display_config: { active_metrics: ['wind_speed'] }
	});
	(preset as unknown as Record<string, unknown>)['report_config'] = { morning_enabled: true };
	assert.strictEqual(firstIncompleteCompare([preset])?.id, 'c1', '0-Ort-Abo bleibt unvollständig');
});

// #1351 Fix-Loop (Adversary F006) / #3813: der Schritt „Wetter“ liest active_metrics
// (der Layout-Schritt ist entfallen); eine ausdrücklich leere Liste lässt ihn offen.
test('#3813 setupStepCompare: ausgewählte active_metrics → Wetter-Schritt done', () => {
	const steps = setupStepCompare(comparePreset({
		display_config: { active_metrics: ['wind_speed', 'temp_max_c'] }
	}));
	assert.strictEqual(steps[1].label, 'Wetter');
	assert.strictEqual(steps[1].done, true, 'Wetter-Schritt: gesetzte active_metrics → done');
});

test('#3813 setupStepCompare: ausdrücklich leere active_metrics → Wetter-Schritt offen', () => {
	const steps = setupStepCompare(comparePreset({ display_config: { active_metrics: [] } }));
	assert.strictEqual(steps[1].label, 'Wetter');
	assert.strictEqual(steps[1].done, false, 'Wetter-Schritt: leere active_metrics → offen');
});

test('#568 nextPlannedTrip: gibt ersten Trip mit zukünftigem Startdatum zurück', () => {
	const future = trip({
		id: 'future',
		stages: [{ id: 's1', name: 'D1', date: '2026-07-01', waypoints: [] }]
	});
	const past = trip({
		id: 'past',
		stages: [{ id: 's1', name: 'D1', date: '2026-05-01', waypoints: [] }]
	});
	const result = nextPlannedTrip([past, future], NOW);
	assert.strictEqual(result?.id, 'future');
});

test('#568 nextPlannedTrip: gibt null zurück wenn kein zukünftiger Trip', () => {
	const result = nextPlannedTrip([], NOW);
	assert.strictEqual(result, null);
});

test('#568 firstIncompleteCompare: Vergleich ohne Versand → nicht vollständig', () => {
	const preset = comparePreset({
		location_ids: ['l1', 'l2'],
		display_config: { ideal_ranges: { wind_speed: { min: 0, max: 20 } }, channel_layouts: {} }
		// kein report_config.morning_enabled → unvollständig
	});
	const result = firstIncompleteCompare([preset]);
	assert.strictEqual(result?.id, 'c1');
});

test('#568 firstIncompleteCompare: vollständiger Vergleich → null', () => {
	const preset = comparePreset({
		location_ids: ['l1', 'l2'],
		// #1351 F006-Fix: channel_layouts ist kein Compare-Signal mehr (AC-6) —
		// active_metrics (tatsächlich vom Nutzer im Wetter-Metriken-Tab gepflegt)
		// steht für den Schritt "Wetter" (#3813).
		display_config: { ideal_ranges: { wind_speed: { min: 0, max: 20 } }, active_metrics: ['wind_speed'] }
	}) as unknown as import('./types.ts').ComparePreset;
	(preset as unknown as Record<string, unknown>)['report_config'] = { morning_enabled: true };
	const result = firstIncompleteCompare([preset]);
	assert.strictEqual(result, null);
});
