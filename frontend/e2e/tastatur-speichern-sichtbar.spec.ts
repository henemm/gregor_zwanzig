// E2E — #4129 (PWA-09): Speichern/Weiter bleibt bei offener Bildschirmtastatur sichtbar.
// Vorbild: event-planer:paula/web/app.js#tastaturMessen. Laeuft in Chromium UND in WebKit
// (iPhone 14, Handygroesse, #4131).
//
// Ehrliche Grenze: Eine echte Bildschirmtastatur gibt es in Playwright nicht. Der Test
// ersetzt `window.visualViewport` durch ein Objekt mit denselben Eigenschaften und
// Ereignissen, wie sie iOS bei offener Tastatur liefert (sichtbare Hoehe schrumpft,
// Layout-Hoehe bleibt) und prueft am gerenderten Fuss, ob er ueber der Tastatur liegt.
import { test, expect, type Page } from '@playwright/test';
import { login } from './helpers.js';

const TASTATUR_PX = 300;
const HANDY = { width: 390, height: 664 }; // wie iPhone 14 (WebKit-Projekt)

async function falscheTastatur(page: Page) {
	await page.addInitScript(() => {
		const ziel = new EventTarget();
		const sicht: any = Object.assign(ziel, {
			height: window.innerHeight,
			offsetTop: 0,
			offsetLeft: 0,
			width: window.innerWidth,
			pageTop: 0,
			pageLeft: 0,
			scale: 1
		});
		Object.defineProperty(window, 'visualViewport', { value: sicht, configurable: true });
		(window as any).__tastatur = (px: number) => {
			sicht.height = window.innerHeight - px;
			ziel.dispatchEvent(new Event('resize'));
		};
	});
}

test.describe('PWA-09: Fuss bleibt bei offener Tastatur sichtbar', () => {
	test.beforeEach(async ({ page }) => {
		await page.setViewportSize(HANDY);
		await falscheTastatur(page);
		await login(page);
		await page.goto('/trips/new');
		await expect(page.getByTestId('tn-mobile-footer')).toBeVisible({ timeout: 15_000 });
	});

	test('Tastatur auf: der Fuss liegt ueber der Tastatur, Feld im Fokus', async ({ page }) => {
		const fuss = page.getByTestId('tn-mobile-footer');
		const hoehe = await page.evaluate(() => window.innerHeight);
		const vorher = (await fuss.boundingBox())!;
		// Ohne Tastatur ragt der Fuss in den spaeteren Tastaturbereich (Voraussetzung des Nachweises).
		expect(vorher.y + vorher.height, 'Voraussetzung: Fuss liegt ohne Tastatur im unteren Teil').toBeGreaterThan(hoehe - TASTATUR_PX);

		await page.locator('input[type="text"]:visible').first().focus();
		await page.evaluate((px) => (window as any).__tastatur(px), TASTATUR_PX);

		await expect
			.poll(async () => {
				const b = (await fuss.boundingBox())!;
				return Math.round(b.y + b.height);
			}, { message: 'Fuss ragt in den Tastaturbereich' })
			.toBeLessThanOrEqual(hoehe - TASTATUR_PX + 1);
		await expect(fuss).toBeInViewport();
	});

	test('Tastatur zu: der Fuss sitzt wieder unten', async ({ page }) => {
		const fuss = page.getByTestId('tn-mobile-footer');
		const ausgang = Math.round((await fuss.boundingBox())!.y);
		await page.locator('input[type="text"]:visible').first().focus();
		await page.evaluate((px) => (window as any).__tastatur(px), TASTATUR_PX);
		await page.evaluate(() => (window as any).__tastatur(0));
		await page.evaluate(() => (document.activeElement as HTMLElement | null)?.blur());
		await expect
			.poll(async () => {
				const b = (await fuss.boundingBox())!;
				return Math.round(b.y);
			})
			.toBe(ausgang);
	});
});
