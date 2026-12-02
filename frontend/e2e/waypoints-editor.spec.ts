// TDD RED: Epic #137 — Wegpunkt-Editor (Issues #166–#172)
//
// Spec: docs/specs/modules/epic_137_wegpunkt_editor.md
// Workflow: Phase 5 (TDD RED) — Tests MÜSSEN FEHLSCHLAGEN bis Phase 6.
//
// Komponenten (WaypointsPanel, EtappenStrip, StageCard, MapCanvas, WaypointCard,
// PauseStageView) existieren noch NICHT → data-testid Assertions schlagen fehl = RED.
//
// Voraussetzung: Test-Trip `e2e-cockpit-test` aus global.setup.ts existiert
// (3 Stages mit yesterday/today/tomorrow + je 1–2 Waypoints).

import { test, expect } from '@playwright/test';
import { oeffneEtappenEditor } from './helpers';

const TRIP_ID = 'e2e-cockpit-test';

// #2942: AC-6, AC-10 (Bestätigen/Verwerfen vorgeschlagener Wegpunkte) und AC-12
// (Speichern-Knopf) entfernt — die Testids dafür existieren in frontend/src nicht,
// WaypointsPanel wird von keiner Route gerendert. In AC-11 entfiel die wirkungslose
// „nicht sichtbar"-Prüfung auf einen nie gerenderten Bestätigen-Knopf.

// =============================================================================
// AC-1: EtappenStrip zeigt StageCards für alle Etappen
// =============================================================================

test('AC-1: EtappenStrip zeigt StageCards für alle 3 Etappen', async ({ page }) => {
	await page.goto(`/trips/${TRIP_ID}#stages`);
	await page.getByTestId('trip-detail-tab-etappen').click();
	await oeffneEtappenEditor(page); // #3007: Etappenzeile aufklappen
	await expect(page.getByTestId('etappen-strip')).toBeVisible();
	await expect(page.getByTestId('stage-card-0')).toBeVisible();
	await expect(page.getByTestId('stage-card-1')).toBeVisible();
	await expect(page.getByTestId('stage-card-pause-2')).toBeVisible();
});

// =============================================================================
// AC-5: MapCanvas zeigt Routenlinie in burnt orange
// =============================================================================

test('AC-5: MapCanvas zeigt Routenlinie mit stroke var(--g-accent)', async ({ page }) => {
	await page.goto(`/trips/${TRIP_ID}#stages`);
	await page.getByTestId('trip-detail-tab-etappen').click();
	await oeffneEtappenEditor(page); // #3007: Etappenzeile aufklappen
	const canvas = page.getByTestId('map-canvas');
	await expect(canvas).toBeVisible();
	const polyline = canvas.locator('polyline');
	await expect(polyline).toHaveAttribute('stroke', 'var(--g-accent)');
});

// =============================================================================
// AC-11: manueller Waypoint zeigt Umbenennen + Löschen
// =============================================================================

test('AC-11: manueller Waypoint zeigt Umbenennen + Löschen', async ({
	page
}) => {
	// Trip zurücksetzen: Waypoint ohne suggested
	await page.request.put(`/api/trips/${TRIP_ID}`, {
		data: {
			id: TRIP_ID,
			name: 'E2E Cockpit Test Trip',
			stages: [
				{
					id: 'e2e-stage-1',
					name: 'Gestern',
					date: new Date(Date.now() - 86400000).toISOString().slice(0, 10),
					waypoints: [
						{
							id: 'e2e-wp-manual',
							name: 'Manuell',
							lat: 42.1,
							lon: 9.0,
							elevation_m: 800
						}
					]
				}
			]
		}
	});
	await page.goto(`/trips/${TRIP_ID}#stages`);
	await page.getByTestId('trip-detail-tab-etappen').click();
	await oeffneEtappenEditor(page); // #3007: Etappenzeile aufklappen
	await expect(page.getByTestId('waypoint-rename-0')).toBeVisible();
	await expect(page.getByTestId('waypoint-delete-0')).toBeVisible();
});

// =============================================================================
// AC-13: Pausetag zeigt PauseStageView statt MapCanvas
// =============================================================================

test('AC-13: Pausetag zeigt PauseStageView statt MapCanvas', async ({ page }) => {
	// Trip mit Pausetag seeden (Stage ohne Waypoints = Pausentag)
	await page.request.put(`/api/trips/${TRIP_ID}`, {
		data: {
			id: TRIP_ID,
			name: 'E2E Cockpit Test Trip',
			stages: [
				{
					id: 'e2e-stage-normal',
					name: 'Etappe 1',
					date: new Date(Date.now() - 86400000).toISOString().slice(0, 10),
					waypoints: [
						{ id: 'e2e-wp-1', name: 'Start', lat: 42.1, lon: 9.0, elevation_m: 800 }
					]
				},
				{
					id: 'e2e-stage-pause',
					name: 'Pausentag',
					date: new Date().toISOString().slice(0, 10),
					waypoints: [] // leer = Pausentag
				}
			]
		}
	});
	await page.goto(`/trips/${TRIP_ID}#stages`);
	await page.getByTestId('trip-detail-tab-etappen').click();
	await oeffneEtappenEditor(page); // #3007: Etappenzeile aufklappen
	// Pausetag-Kachel anklicken (Index 1)
	await page.getByTestId('stage-card-pause-1').click();
	await expect(page.getByTestId('pause-stage-view')).toBeVisible();
	await expect(page.getByTestId('map-canvas')).not.toBeVisible();
});
