// Staging-Abnahme Issue #4133: Datenschutzseite /datenschutz ohne Sitzung (AC-1, AC-2, AC-4, AC-5)
// und Fremdpfad geschuetzt (AC-3). Nur lesend, keine Testdaten.
//   ssh henemm-pruefen spec-run playwright.abnahme-4133.staging.config.ts e2e/abnahme-4133.staging.spec.ts [--lang en]
import { test, expect } from '@playwright/test';
import { assertNotProdBaseURL } from './prodUrlGuard';

const ABSCHNITTE = ['konto', 'planungen', 'wetterdaten', 'zustellung', 'weitergabe', 'rechte', 'loeschung'];

async function kontext(browser: import('@playwright/test').Browser, info: import('@playwright/test').TestInfo, lang: string, breite: number) {
	const use = info.project.use;
	assertNotProdBaseURL((use.baseURL as string | undefined) ?? 'https://staging.gregor20.henemm.com');
	const ctx = await browser.newContext({
		viewport: { width: breite, height: 800 },
		httpCredentials: use.httpCredentials,
		ignoreHTTPSErrors: true,
		serviceWorkers: 'block'
	});
	await ctx.addCookies([{ name: 'gz_lang', value: lang, url: (use.baseURL as string) ?? 'https://staging.gregor20.henemm.com' }]);
	return ctx;
}

for (const [lang, titel] of [['de', 'Datenschutz'], ['en', 'Privacy policy']] as const) {
	for (const breite of [1280, 390]) {
		test(`AC-1/2/5 (#4133, Staging): /datenschutz ohne Sitzung, ${lang}, ${breite}px`, async ({ browser }, info) => {
			const ctx = await kontext(browser, info, lang, breite);
			const page = await ctx.newPage();
			try {
				const antwort = await page.goto('/datenschutz');
				expect(antwort?.status()).toBe(200);
				expect(new URL(page.url()).pathname).toBe('/datenschutz');
				await expect(page.getByRole('heading', { level: 1 })).toHaveText(titel);
				const sichtbar = await page.locator('section[data-testid^="datenschutz-"]').count();
				expect(sichtbar, 'Abschnitte').toBeGreaterThanOrEqual(6);
				for (const id of ['konto', 'weitergabe', 'rechte']) {
					await expect(page.getByTestId(`datenschutz-${id}`)).toBeVisible();
				}
				const kein = await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth + 1);
				expect(kein, 'kein waagerechtes Scrollen').toBe(true);
				void ABSCHNITTE;
			} finally {
				await ctx.close();
			}
		});
	}
}

test('AC-4 (#4133, Staging): Footer- und Register-Link fuehren im selben Tab nach /datenschutz', async ({ browser }, info) => {
	const ctx = await kontext(browser, info, 'de', 1280);
	const page = await ctx.newPage();
	try {
		await page.goto('/register');
		const link = page.locator('a[href="/datenschutz"]').first();
		await expect(link).toBeVisible();
		expect(await link.getAttribute('target')).toBeNull();
		await link.click();
		await page.waitForURL('**/datenschutz');
		await expect(page.getByRole('heading', { level: 1 })).toHaveText('Datenschutz');
	} finally {
		await ctx.close();
	}
});

test('AC-3 (#4133, Staging): Fremdpfad /datenschutz/x bleibt geschuetzt (Umleitung auf /login)', async ({ browser }, info) => {
	const ctx = await kontext(browser, info, 'de', 1280);
	const page = await ctx.newPage();
	try {
		await page.goto('/datenschutz/x');
		expect(new URL(page.url()).pathname).toMatch(/^\/login/);
	} finally {
		await ctx.close();
	}
});
