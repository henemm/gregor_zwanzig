// Staging-Abnahme Issue #4020 Scheibe C1 (AC-3, AC-4): Design-System-Seiten laden mit Alert-Galerie und
// Einstelltabellen, ohne Seitenfehler. Nur lesend. Start (Dateiname passt auf die Config von #4035):
//   ssh henemm-pruefen spec-run playwright.abnahme-4035.staging.config.ts e2e/ac-abnahme-4020-abnahme-4035.staging.spec.ts
import { test, expect, request as pwRequest } from '@playwright/test';
import { assertNotProdBaseURL } from './prodUrlGuard';
import { pruefkontoZugang } from './pruefkontoZugang.ts';

for (const pfad of ['/_design-system', '/_design-system/einstelltabelle']) {
	test(`AC (#4020, Staging): ${pfad} lädt ohne Seitenfehler`, async ({ browser }, info) => {
		const use = info.project.use;
		assertNotProdBaseURL((use.baseURL as string | undefined) ?? 'https://staging.gregor20.henemm.com');
		const konto = pruefkontoZugang();
		const api = await pwRequest.newContext({ baseURL: use.baseURL, httpCredentials: use.httpCredentials, ignoreHTTPSErrors: true });
		expect((await api.post('/api/auth/login', { data: { username: konto.user, password: konto.pass } })).ok()).toBeTruthy();
		const ctx = await browser.newContext({
			viewport: { width: 1280, height: 900 },
			httpCredentials: use.httpCredentials,
			ignoreHTTPSErrors: true,
			serviceWorkers: 'block'
		});
		await ctx.addCookies((await api.storageState()).cookies);
		const page = await ctx.newPage();
		const fehler: string[] = [];
		page.on('pageerror', (e) => fehler.push(e.message));
		try {
			await page.goto(pfad);
			await page.waitForLoadState('networkidle');
			if (pfad === '/_design-system') {
				// AC-3: Gewitter-Zeile der Alert-Galerie mit Symbol (Blitz) sichtbar.
				const zeile = page.getByText('Gewitter-Wahrscheinlichkeit 78%').first();
				await expect(zeile).toBeVisible();
				// Zeile = nächster Vorfahre-div mit Symbol-Spalte und Zeitangabe (AlertRow).
				const alertZeile = zeile.locator('xpath=ancestor::div[.//*[local-name()="svg"] and .//*[contains(., "Heute 14:00")]][1]');
				const symbole = await alertZeile.locator('svg').count();
				expect(symbole, `Gewitter-Zeile trägt ein Symbol; HTML: ${(await zeile.evaluate((e) => e.parentElement?.parentElement?.outerHTML ?? '')).slice(0, 600)}`).toBeGreaterThan(0);
			} else {
				// AC-4: beide Einstelltabellen sichtbar, mit Zeilen.
				for (const t of ['demo-trip', 'demo-orte']) {
					await expect(page.locator(`[data-testid="${t}"]`)).toBeVisible();
				}
				await expect(page.locator('[data-testid="demo-bereit"], [data-testid="demo-ereignisse"]').first()).toBeAttached();
			}
			expect(fehler, fehler.join('\n')).toEqual([]);
		} finally {
			await ctx.close();
			await api.dispose();
		}
	});
}
