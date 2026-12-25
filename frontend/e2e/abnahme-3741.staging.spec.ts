// Staging-Abnahme Issue #3741, AC-9 (Spec docs/specs/modules/rework_3741_wertebereiche_speicherung_entfernen.md):
// Orte-Hub, Reiter Wetter: Grenze ändern, sofort zu Zustellung wechseln -> die Änderung ist VOR dem Wechsel
// gespeichert (Reiterwechsel-Flush) und steht nach dem Neuladen. Sichtbar ändert sich nichts.
//
// Läuft NICHT im PR-CI, nur in /e2e-verify gegen Staging:
//   ssh henemm-pruefen spec-run playwright.abnahme-3741.staging.config.ts e2e/abnahme-3741.staging.spec.ts
//
// Konto: geteiltes Prüfkonto (e2e/pruefkontoZugang.ts). Angelegt wird nur ein Wegwerf-Orte-Abo, das am Ende
// gelöscht wird; es wird keine Mail ausgelöst.
import { test, expect, request as pwRequest } from '@playwright/test';
import { assertNotProdBaseURL } from './prodUrlGuard';
import { pruefkontoZugang } from './pruefkontoZugang.ts';
import { HUB_SEL } from './helpers';
import { WT, oeffneWetter } from './s3a2794-teil3.helpers';
import { anzeige, fertig, grenzenOeffnen, seedGrenzen, seiteImStand, stand, zaehleWetterSchreiben } from './s3a2794-wetter-ci.helpers';

const ZEILE = 'gust';

test('AC-9 (#3741, Staging): Orte-Hub, Grenze im Reiter Wetter ändern, zu Zustellung wechseln -> gespeichert, nach Neuladen unverändert', async ({ browser }, info) => {
	const use = info.project.use;
	assertNotProdBaseURL((use.baseURL as string | undefined) ?? 'https://staging.gregor20.henemm.com');
	const konto = pruefkontoZugang();
	const api = await pwRequest.newContext({ baseURL: use.baseURL, httpCredentials: use.httpCredentials, ignoreHTTPSErrors: true });
	expect((await api.post('/api/auth/login', { data: { username: konto.user, password: konto.pass } })).ok()).toBeTruthy();
	const ctx = await browser.newContext({
		viewport: { width: 1280, height: 900 },
		colorScheme: 'light',
		httpCredentials: use.httpCredentials,
		ignoreHTTPSErrors: true,
		serviceWorkers: 'block'
	});
	await ctx.addCookies((await api.storageState()).cookies);
	const page = await ctx.newPage();
	const kind = 'vergleich' as const;
	const hub = await seedGrenzen(page.request, kind);
	try {
		const { beantwortet } = zaehleWetterSchreiben(page, kind, hub.id);
		const reiter = await oeffneWetter(page, kind, hub.id);
		const zeile = await grenzenOeffnen(reiter, ZEILE);
		await zeile.getByTestId(WT.grenze(ZEILE, 'upper', 'orange')).fill('50');
		await fertig(zeile, ZEILE);

		await page.locator(`[data-testid="${HUB_SEL[kind].reiter}-zustellung"]:visible`).click();
		await expect(page.locator('[data-testid="zustellung-tab"]:visible').first()).toBeVisible({ timeout: 10_000 });
		expect(beantwortet.length, 'AC-9: Änderung muss VOR dem Reiterwechsel gespeichert sein').toBeGreaterThanOrEqual(1);

		await expect(anzeige(page)).toHaveAttribute('data-state', 'idle', { timeout: 10_000 });
		expect(seiteImStand(await stand(page, kind, hub.id), ZEILE, 'upper').orange).toBe(50);

		await page.reload();
		const r2 = await oeffneWetter(page, kind, hub.id);
		const z2 = await grenzenOeffnen(r2, ZEILE);
		await expect(z2.getByTestId(WT.grenze(ZEILE, 'upper', 'orange')), 'nach Neuladen steht die neue Grenze').toHaveValue('50');
	} finally {
		await hub.aufraeumen();
		await ctx.close();
		await api.dispose();
	}
});
