// E2E — Issue #1379: die Oberflaeche bestaetigt nie eine Versandzeit, die nach dem
// Neuladen anders dasteht (kein stilles Verfaelschen). Echter Klick-Pfad gegen das
// laufende Backend, kein Mock.
//
// #3335: Die Stundenliste (#1379 AC-1) ist durch #2795 abgeloest — Briefing-Zeiten
// stehen im Reiter Zustellung als Uhrzeitfeld im Viertelstunden-Raster. Die Hub-Faelle
// pruefen dort (Spec docs/specs/fast/fix-3335-versandzeit-e2e.md, AC-1..AC-3);
// Fall AC-4 (Anlegen) seit #3332. Ursprung: docs/specs/modules/versandzeit_stundenwahl.md.
//
// Ausfuehren: cd frontend && npx playwright test e2e/versandzeit-stundenwahl.spec.ts

import { test, expect, type Request } from '@playwright/test';
import { tippeDatum, tippeUhrzeit } from './helpers';
import {
	DESKTOP,
	ZT,
	angezeigteZeit,
	istZustellungSchreiben,
	oeffneZustellung,
	warteAufSpeichern
} from './s3b2795-zustellung.helpers';
import * as path from 'node:path';

const TRIP_ID = 'e2e-gz-versandzeit-stundenwahl';
const TRIP_NAME = 'E2E-GZ-Versandzeit Stundenwahl';
const MOBILE = { width: 390, height: 844 };

const seedBody = {
	id: TRIP_ID,
	name: TRIP_NAME,
	region: 'Korsika',
	stages: [
		{ id: 's1', name: 'Tag 1', date: '2026-08-01',
		  waypoints: [{ id: 'a', name: 'Start', lat: 42.0, lon: 9.0, elevation_m: 800 }] }
	],
	report_config: {
		enabled: true,
		morning_enabled: true,
		evening_enabled: true,
		morning_time: '07:00:00',
		evening_time: '18:00:00',
		send_email: true
	}
};

test.describe('Issue #1379/#3335: Versandzeit haelt nach dem Neuladen', () => {
	test.beforeAll(async ({ request }) => {
		await request.delete(`/api/trips/${TRIP_ID}`);
		const res = await request.post('/api/trips', { data: seedBody });
		expect([200, 201], `Trip-Seed fehlgeschlagen: HTTP ${res.status()}`).toContain(res.status());
	});

	test.afterAll(async ({ request }) => {
		await request.delete(`/api/trips/${TRIP_ID}`);
	});

	// #3335 AC-1: Reiter Zustellung statt altem Versand-Abschnitt; eingetippte Zeit uebersteht Reload.
	test('AC-1: Morgen-Zeit 09:15 im Reiter Zustellung uebersteht Speichern + Reload', async ({ page }) => {
		await page.setViewportSize(DESKTOP);
		const reiter = await oeffneZustellung(page, 'route', TRIP_ID);
		await expect(page.locator('[data-testid="versand-abschnitt"]')).toHaveCount(0);
		await expect(page.locator('input[type="time"][data-testid="report-morning-time"]')).toHaveCount(0);

		const feld = reiter.getByTestId(ZT.zeit('morgen'));
		const speichern = warteAufSpeichern(page, 'route', TRIP_ID);
		await tippeUhrzeit(page, feld, '09:15');
		await page.keyboard.press('Tab');
		expect(JSON.stringify(await speichern), 'gesendet wird 09:15').toMatch(/09:15/);

		await page.reload();
		const neu = await oeffneZustellung(page, 'route', TRIP_ID);
		expect(await angezeigteZeit(neu.getByTestId(ZT.zeit('morgen')))).toBe('09:15');
	});

	// #3335 AC-2 — Bug-Reproduktion aus Nutzersicht (#1379): "Ich trage 05:30 ein, es sagt
	// gespeichert — nach dem Neuladen steht 05:00." Der Wert muss exakt halten.
	test('AC-2 (Bug #1379): 05:30 eintippen, nach dem Neuladen steht exakt 05:30', async ({ page }) => {
		await page.setViewportSize(DESKTOP);
		const reiter = await oeffneZustellung(page, 'route', TRIP_ID);
		const feld = reiter.getByTestId(ZT.zeit('morgen'));
		const speichern = warteAufSpeichern(page, 'route', TRIP_ID);
		await tippeUhrzeit(page, feld, '05:30');
		await page.keyboard.press('Tab');
		expect(JSON.stringify(await speichern), 'gesendet wird 05:30, nicht 05:00').toMatch(/05:30/);

		await page.reload();
		const neu = await oeffneZustellung(page, 'route', TRIP_ID);
		expect(
			await angezeigteZeit(neu.getByTestId(ZT.zeit('morgen'))),
			'Nutzer stellte 05:30 ein — nach dem Neuladen steht ein anderer Wert da (stiller Verlust, #1379)'
		).toBe('05:30');
	});

	// #3335 AC-3: eine Minute ausserhalb des Rasters wird abgewiesen statt still verfaelscht.
	test('AC-3: 05:50 zeigt die Raster-Meldung, wird nie gesendet, gespeicherter Wert bleibt', async ({ page }) => {
		await page.setViewportSize(DESKTOP);
		const puts: Request[] = [];
		page.on('request', (r) => {
			if (istZustellungSchreiben('route', TRIP_ID)(r)) puts.push(r);
		});
		const reiter = await oeffneZustellung(page, 'route', TRIP_ID);
		const feld = reiter.getByTestId(ZT.zeit('morgen'));
		// Tests laufen nacheinander auf demselben Trip: Erwartung ist der zuvor gespeicherte Wert.
		const vorher = await angezeigteZeit(feld);
		expect(vorher, 'Ausgangswert ist eine gueltige Rasterzeit').toMatch(/^\d{2}:(00|15|30|45)$/);

		await tippeUhrzeit(page, feld, '05:50');
		await page.keyboard.press('Tab');
		await expect(reiter.getByTestId(ZT.zeitFehler('morgen'))).toHaveText(
			'Bitte eine Zeit im Viertelstunden-Raster eintragen (00, 15, 30, 45)'
		);

		// Neuladen (loest einen etwa ausstehenden Speichervorgang aus): 05:50 nie gesendet, alter Wert steht.
		await page.reload();
		const neu = await oeffneZustellung(page, 'route', TRIP_ID);
		expect(await angezeigteZeit(neu.getByTestId(ZT.zeit('morgen')))).toBe(vorher);
		for (const r of puts) expect(r.postData() ?? '', 'AC-3: 05:50 darf nie gesendet werden').not.toMatch(/05:50/);
	});

	test('AC-4: dieselbe Stunden-Auswahl beim Anlegen unter /trips/new', async ({ page }) => {
		// Pfad bis zum Zeitplan-Tab wie in issue-776-metrics-toggle.spec.ts.
		await page.setViewportSize(MOBILE);
		await page.goto('/trips/new');
		await page.getByTestId('trip-new-name-input-mobile').fill('E2E-GZ-Versandzeit neu');
		await tippeDatum(page, page.getByTestId('trip-new-date-input'), new Date().toISOString().slice(0, 10));

		const tabbar = page.getByTestId('tn-mobile-tabbar');
		await tabbar.getByRole('tab', { name: /Etappen/ }).click({ force: true });

		const gpx = path.resolve('./e2e/fixtures/test-trip.gpx');
		const stageCount = await page.locator('.tn-mobile input[type="file"][accept=".gpx"]').count();
		for (let i = 0; i < stageCount; i++) {
			const input = page.locator('.tn-mobile input[type="file"][accept=".gpx"]').first();
			await Promise.all([
				page.waitForResponse((r) => r.url().includes('/api/gpx/parse'), { timeout: 30_000 }).catch(() => null),
				input.setInputFiles(gpx)
			]);
			await page.waitForTimeout(600);
		}

		await tabbar.getByRole('tab', { name: /Wetter/ }).click({ force: true });
		// #3332 (AC-1): im Schritt Zustellung steht derselbe Reiter Zustellung wie im Hub — dieselbe
		// Uhrzeit-Bedienung (Briefing-Zeiten), kein Alt-Panel mit Stunden-Auswahl mehr.
		await tabbar.getByRole('tab', { name: /Zustellung/ }).click({ force: true });
		const reiter = page.locator('.tn-mobile [data-testid="zustellung-tab"][data-context="route"]');
		await expect(reiter).toBeVisible({ timeout: 15_000 });
		await expect(page.locator('.tn-mobile [data-testid="versand-abschnitt"]')).toHaveCount(0);
		const morning = reiter.locator('[data-testid="zustellung-morgen-zeit"]');
		await expect(morning).toBeVisible({ timeout: 15_000 });

		// Bedienbar wie beim Bearbeiten — kein Unterschied Anlegen/Bearbeiten.
		await tippeUhrzeit(page, morning, '06:00');
		await page.keyboard.press('Tab');
		expect(await angezeigteZeit(morning)).toBe('06:00');
	});
});
