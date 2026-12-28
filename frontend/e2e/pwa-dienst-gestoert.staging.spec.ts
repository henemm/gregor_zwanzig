// Staging-Abnahme Issue #4128 (PWA-07). Spec: docs/specs/modules/pwa_dienst_gestoert.md
// Frage: trägt der WIRKLICH ausgelieferte Stand (nginx, echter Service Worker) die
// Störungsseite und „Kein Netz“? Der 5xx-Weg des Service Workers läuft in der CI
// (e2e/pwa-dienst-gestoert.spec.ts) über einen eigenen ausliefernden Weg.
// Nie auf dem MacBook (henemm-infra#1019), nur per Prüfzugang:
//   spec-run playwright.4128.staging.config.ts e2e/pwa-dienst-gestoert.staging.spec.ts
import { test, expect } from '@playwright/test';
import { assertNotProdBaseURL } from './prodUrlGuard.ts';
import { activateServiceWorker, readCacheEntries } from './pwaHelpers.ts';

test.beforeEach(({ baseURL }) => assertNotProdBaseURL(baseURL ?? ''));

const STOERUNG = /Dienst gestört|Service unavailable/;

test('Staging AC-7: Störungsseite und ihr Skript liegen im Vorab-Speicher des Workers', async ({ page }) => {
	await activateServiceWorker(page, '/');
	const urls = (await readCacheEntries(page)).map((e) => new URL(e.url).pathname);
	expect(urls, 'stoerung.html fehlt im Speicher').toContain('/stoerung.html');
	expect(urls, 'stoerung.js fehlt im Speicher').toContain('/stoerung.js');
	const text = await page.evaluate(async () => (await caches.match('/stoerung.html'))?.text() ?? '');
	expect(text).toContain('Dienst gestört');
	expect(text).toContain('stoerung.js');
});

for (const [locale, titel, knopf, offline] of [
	['de-DE', 'Dienst gestört', 'Jetzt erneut versuchen', 'Kein Netz'],
	['en-US', 'Service unavailable', 'Try again now', 'No connection']
] as const) {
	test.describe(`Sprache ${locale}`, () => {
		test.use({ locale });

		test(`Staging AC-1/AC-2: Störungsseite in ${locale} mit Statuszeile nach Health-Abfrage`, async ({ page }) => {
			let health = 0;
			await page.route('**/api/health', (r) => {
				health++;
				return r.fulfill({ status: 503, body: 'down' });
			});
			const antwort = await page.goto('/stoerung.html');
			expect(antwort?.status()).toBe(200);
			await expect(page.getByRole('heading', { name: titel })).toBeVisible();
			await expect(page.getByRole('button', { name: knopf })).toBeVisible();
			await expect.poll(() => health).toBeGreaterThan(0);
			await expect(page.locator('[data-gz-status]')).toContainText(/\d{2}:\d{2}/);
		});

		test(`Staging AC-8: ohne Netz „${offline}“, nie „Dienst gestört“ (${locale})`, async ({ page, context }) => {
			await activateServiceWorker(page, '/');
			await context.setOffline(true);
			try {
				await page.goto('/archiv').catch(() => {});
				await expect(page.getByRole('heading', { name: offline })).toBeVisible();
				await expect(page.getByText(STOERUNG)).toHaveCount(0);
			} finally {
				await context.setOffline(false);
			}
		});
	});
}

test('Staging AC-5: 404 kommt unverändert an, ohne Störungsbild', async ({ page }) => {
	await activateServiceWorker(page, '/');
	const antwort = await page.goto('/gibt-es-nicht-4128');
	expect(antwort?.status()).toBe(404);
	await expect(page.getByText(STOERUNG)).toHaveCount(0);
});
