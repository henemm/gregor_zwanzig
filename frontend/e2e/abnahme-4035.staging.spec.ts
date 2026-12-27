// Staging-Abnahme Issue #4035: Desktop-Seitenleiste im Dunkelmodus, jeder sichtbare Text >= 4,5:1
// (berechnete Werte gegen effektiven Hintergrund, messeKontrast). Nur lesend, keine Testdaten.
//   ssh henemm-pruefen spec-run playwright.abnahme-4035.staging.config.ts e2e/abnahme-4035.staging.spec.ts
import { test, expect, request as pwRequest } from '@playwright/test';
import { assertNotProdBaseURL } from './prodUrlGuard';
import { pruefkontoZugang } from './pruefkontoZugang.ts';
import { messeKontrast, kontrastVerstoesse, kontrastBericht } from './helpers';

for (const pfad of ['/trips', '/compare', '/archiv']) {
	test(`AC (#4035, Staging): Seitenleiste dunkel auf ${pfad} >= 4,5:1`, async ({ browser }, info) => {
		const use = info.project.use;
		assertNotProdBaseURL((use.baseURL as string | undefined) ?? 'https://staging.gregor20.henemm.com');
		const konto = pruefkontoZugang();
		const api = await pwRequest.newContext({ baseURL: use.baseURL, httpCredentials: use.httpCredentials, ignoreHTTPSErrors: true });
		expect((await api.post('/api/auth/login', { data: { username: konto.user, password: konto.pass } })).ok()).toBeTruthy();
		const ctx = await browser.newContext({
			viewport: { width: 1280, height: 800 },
			colorScheme: 'dark',
			httpCredentials: use.httpCredentials,
			ignoreHTTPSErrors: true,
			serviceWorkers: 'block'
		});
		await ctx.addCookies((await api.storageState()).cookies);
		await ctx.addInitScript(() => {
			try {
				localStorage.setItem('gz-dark', '1');
			} catch {
				/* ignore */
			}
		});
		const page = await ctx.newPage();
		try {
			await page.goto(pfad);
			await page.waitForLoadState('networkidle');
			const leiste = page.locator('[data-testid="desktop-sidebar"]');
			await expect(leiste).toBeVisible();
			const befunde = await messeKontrast(leiste);
			expect(befunde.length, 'Seitenleiste hat messbaren Text').toBeGreaterThan(0);
			const v = kontrastBericht(pfad, kontrastVerstoesse(befunde));
			expect(v, v.join('\n')).toEqual([]);
		} finally {
			await ctx.close();
			await api.dispose();
		}
	});
}
