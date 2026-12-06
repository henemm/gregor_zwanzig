// TDD RED: Epic #135 Step 4 — Trip-Detail Overview, linke Spalte E2E.
//
// Spec: docs/specs/modules/epic_135_step4_left_column.md
// Issues: #156 (Full-Profil-SVG) + #157 (Stage-Row-Liste)
//
// Voraussetzung: Test-Trip `e2e-cockpit-test` aus global.setup.ts
// (3 Stages: Gestern 2026-05-11, Heute 2026-05-12, Morgen 2026-05-13).
//
// #3774: Die ursprüngliche Etappen-Kartenliste (eigene Komponenten mit Code-Pille,
// data-selected/data-active und Leer-Hinweis) war seit HubOverview tot und ist gelöscht.
// Die Übersicht zeigt FullProfile + je Etappe eine TripStageRow (TestID
// `trip-stage-row-<index>`). AC-2, AC-7 und AC-15 prüfen jetzt diese Zeilen; AC-6 nur noch
// das Profil. AC-8, AC-9, AC-10 und AC-18 sind entfernt: sie prüften Merkmale der gelöschten
// Karten (Code-Pille, Datum „TT.MM.", „Hm", data-selected/data-active), die TripStageRow
// nicht hat. Inhalt und Lesbarkeit der Zeilen: trip-hub-etappenliste-titel.spec.ts.

import { test, expect, type Page } from '@playwright/test';

const TRIP_ID = 'e2e-cockpit-test';
/** Etappenzeile der Übersicht (TripStageRow, `data-testid="trip-stage-row-{index}"`). */
const zeile = (page: Page, i: number) => page.getByTestId(`trip-stage-row-${i}`);
const STAGE_1 = 'e2e-stage-1'; // Gestern
const STAGE_2 = 'e2e-stage-2'; // Heute (aktive Stage)
const STAGE_3 = 'e2e-stage-3'; // Morgen

async function resetTripState(request: import('@playwright/test').APIRequestContext) {
	await request.patch(`/api/trips/${TRIP_ID}/state`, {
		data: { paused: false, archived: false }
	});
}

test.describe('Epic #135 Step 4 — Trip-Detail Overview, linke Spalte (#156 + #157)', () => {
	test.beforeEach(async ({ request }) => {
		await resetTripState(request);
	});

	test.afterAll(async ({ request }) => {
		await resetTripState(request);
	});

	// #3207 (tote Tests mitentfernen): AC-1 (trip-overview, trip-hero, linke/rechte
	// Spalte) und AC-16 (trip-hero-*) sind entfernt — TripOverview/Hero sind durch
	// HubOverview + Hub-Kopf abgelöst (#487, #1435 E3a, #2347 S2), 0 Treffer für
	// diese testids in frontend/src. Nachfolger: hub-kopf-aufbau.spec.ts.

	test('AC-2: FullProfile + Etappenzeilen in DOM-Reihenfolge', async ({ page }) => {
		await page.goto(`/trips/${TRIP_ID}`);
		await expect(page.getByTestId('trip-full-profile')).toBeVisible();
		await expect(zeile(page, 0)).toBeVisible();

		// DOM-Reihenfolge prüfen: trip-full-profile vor der ersten Etappenzeile
		const orderOk = await page.evaluate(() => {
			const profile = document.querySelector('[data-testid="trip-full-profile"]');
			const list = document.querySelector('[data-testid="trip-stage-row-0"]');
			if (!profile || !list) return false;
			// DOCUMENT_POSITION_FOLLOWING = 4
			return (profile.compareDocumentPosition(list) & 4) !== 0;
		});
		expect(orderOk).toBe(true);
	});

	test('AC-3: SVG mit Polyline + 3 Hit-Areas für 3 Stages', async ({ page }) => {
		await page.goto(`/trips/${TRIP_ID}`);
		const profile = page.getByTestId('trip-full-profile');
		await expect(profile).toBeVisible();

		// SVG-Element vorhanden
		const svgCount = await profile.locator('svg').count();
		expect(svgCount).toBeGreaterThan(0);

		// Polyline mit mindestens 3 Punkten (4 Waypoints total mit elevation_m im Test-Trip)
		const polyline = profile.locator('polyline').first();
		await expect(polyline).toBeAttached();
		const pointsAttr = await polyline.getAttribute('points');
		expect(pointsAttr).toBeTruthy();
		// "x1,y1 x2,y2 ..." → mindestens 3 Tokens
		const tokens = pointsAttr!.trim().split(/\s+/).filter((t) => t.length > 0);
		expect(tokens.length).toBeGreaterThanOrEqual(3);

		// Genau 3 Hit-Areas, eine pro Stage
		await expect(page.getByTestId(`trip-full-profile-stage-${STAGE_1}`)).toBeAttached();
		await expect(page.getByTestId(`trip-full-profile-stage-${STAGE_2}`)).toBeAttached();
		await expect(page.getByTestId(`trip-full-profile-stage-${STAGE_3}`)).toBeAttached();
	});

	test('AC-4: Stage-Labels in DOM-Reihenfolge S1, S2, S3', async ({ page }) => {
		await page.goto(`/trips/${TRIP_ID}`);
		await expect(page.getByTestId(`trip-full-profile-label-${STAGE_1}`)).toBeAttached();
		await expect(page.getByTestId(`trip-full-profile-label-${STAGE_2}`)).toBeAttached();
		await expect(page.getByTestId(`trip-full-profile-label-${STAGE_3}`)).toBeAttached();

		const order = await page.evaluate(
			({ s1, s2, s3 }) => {
				const l1 = document.querySelector(`[data-testid="trip-full-profile-label-${s1}"]`);
				const l2 = document.querySelector(`[data-testid="trip-full-profile-label-${s2}"]`);
				const l3 = document.querySelector(`[data-testid="trip-full-profile-label-${s3}"]`);
				if (!l1 || !l2 || !l3) return false;
				const l1ToL2 = (l1.compareDocumentPosition(l2) & 4) !== 0;
				const l2ToL3 = (l2.compareDocumentPosition(l3) & 4) !== 0;
				return l1ToL2 && l2ToL3;
			},
			{ s1: STAGE_1, s2: STAGE_2, s3: STAGE_3 }
		);
		expect(order).toBe(true);
	});

	test('AC-5: Active-Stage hat Fill ohne User-Klick (heutige Stage 2)', async ({ page }) => {
		await page.goto(`/trips/${TRIP_ID}`);
		// Heutige Stage = STAGE_2. Active-Fill ist ein <rect> mit fill=var(--g-accent), opacity 0.15.
		// Wir pruefen, dass im SVG mindestens ein <rect> mit dieser Opacity vorhanden ist
		// (im Gegensatz zum Initialzustand ohne aktive Stage).
		const fills = await page.evaluate(() => {
			const profile = document.querySelector('[data-testid="trip-full-profile"]');
			if (!profile) return [];
			const rects = Array.from(profile.querySelectorAll('rect'));
			return rects.map((r) => ({
				fill: r.getAttribute('fill'),
				opacity: r.getAttribute('opacity'),
				stroke: r.getAttribute('stroke')
			}));
		});
		const hasActiveFill = fills.some(
			(f) =>
				f.fill !== null &&
				f.fill !== 'none' &&
				f.opacity !== null &&
				parseFloat(f.opacity) > 0 &&
				parseFloat(f.opacity) < 1
		);
		expect(hasActiveFill).toBe(true);
	});

	test('AC-6: Klick auf Hit-Area Stage 2 → Selected-Outline an Stage 2', async ({ page }) => {
		await page.goto(`/trips/${TRIP_ID}`);
		await page.getByTestId(`trip-full-profile-stage-${STAGE_2}`).click();

		// Selected-Outline ist ein <rect> mit fill=none und stroke=var(--g-accent).
		const hasOutline = await page.evaluate(() => {
			const profile = document.querySelector('[data-testid="trip-full-profile"]');
			if (!profile) return false;
			const rects = Array.from(profile.querySelectorAll('rect'));
			return rects.some((r) => {
				const fill = r.getAttribute('fill');
				const stroke = r.getAttribute('stroke');
				return (fill === 'none' || fill === '') && stroke !== null && stroke !== 'none';
			});
		});
		expect(hasOutline).toBe(true);
	});

	test('AC-7: Übersicht rendert 3 Etappenzeilen für 3 Stages in Reihenfolge', async ({ page }) => {
		await page.goto(`/trips/${TRIP_ID}`);
		await expect(zeile(page, 0)).toContainText('Gestern');
		await expect(zeile(page, 1)).toContainText('Heute');
		await expect(zeile(page, 2)).toContainText('Morgen');

		// Reihenfolge im DOM
		const order = await page.evaluate(
			({ s1, s2, s3 }) => {
				const r1 = document.querySelector(`[data-testid="trip-stage-row-${s1}"]`);
				const r2 = document.querySelector(`[data-testid="trip-stage-row-${s2}"]`);
				const r3 = document.querySelector(`[data-testid="trip-stage-row-${s3}"]`);
				if (!r1 || !r2 || !r3) return false;
				const r1ToR2 = (r1.compareDocumentPosition(r2) & 4) !== 0;
				const r2ToR3 = (r2.compareDocumentPosition(r3) & 4) !== 0;
				return r1ToR2 && r2ToR3;
			},
			{ s1: 0, s2: 1, s3: 2 }
		);
		expect(order).toBe(true);
	});

	test('AC-15: Empty-State bei stages = []', async ({ page, request }) => {
		// Eigenen Trip ohne Stages anlegen
		const EMPTY_TRIP_ID = 'e2e-empty-trip';
		await request.post('/api/trips', {
			data: {
				id: EMPTY_TRIP_ID,
				name: 'E2E Empty Trip',
				stages: []
			}
		});

		await page.goto(`/trips/${EMPTY_TRIP_ID}`);

		// Empty-State sichtbar (der Leer-Hinweis steht im Profil); keine Etappenzeile
		await expect(page.getByTestId('trip-full-profile-empty')).toBeVisible();
		await expect(zeile(page, 0)).toHaveCount(0);

		// Kein SVG mit Polyline
		const polylineCount = await page
			.getByTestId('trip-full-profile')
			.locator('polyline')
			.count();
		expect(polylineCount).toBe(0);

		// Kein "undefined"-Text im Overview-Bereich
		// #2942: trip-overview existiert nicht mehr; Übersichtsfläche ist HubOverview (hub-overview).
		const overviewText = await page.getByTestId('hub-overview').innerText();
		expect(overviewText).not.toContain('undefined');
	});

	test('AC-17: Step-1 Tab-Liste + Step-2 Breadcrumb sichtbar', async ({ page }) => {
		await page.goto(`/trips/${TRIP_ID}`);
		// Step 1: Tab-Liste
		await expect(page.getByTestId('trip-detail-tab-list')).toBeVisible();
		// Issue #1743: versand/vorschau entfallen; #2794 S3a: 4 Reiter.
		for (const tab of ['uebersicht', 'etappen', 'wetter', 'zustellung']) {
			await expect(page.getByTestId(`trip-detail-tab-${tab}`)).toBeVisible();
		}
		// Step 2: Breadcrumb (Issue #699: innere nav entfernt → äußere Bar)
		await expect(page.getByTestId('trip-detail-breadcrumb-bar')).toBeVisible();
	});
});
