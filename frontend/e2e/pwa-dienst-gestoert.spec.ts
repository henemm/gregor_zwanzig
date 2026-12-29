// TDD RED — Issue #4128 (PWA-07, Epic #4125). Spec: docs/specs/modules/pwa_dienst_gestoert.md
// Abgedeckt: AC-2, AC-3, AC-4, AC-8, AC-10 (Seite direkt) und AC-1, AC-5 (Service Worker).
// Läuft in CI/Staging, nie auf dem MacBook (henemm-infra#1019).
//   cd frontend && npx playwright test --project=pwa e2e/pwa-dienst-gestoert.spec.ts
import { expect } from '@playwright/test';
import { test } from './pwaFixture.ts';
import { assertNotProdBaseURL } from './prodUrlGuard.ts';
import { activateServiceWorker, starteAuslieferung } from './pwaHelpers.ts';

test.use({ serviceWorkers: 'allow' });
test.beforeEach(({ baseURL }) => assertNotProdBaseURL(baseURL ?? ''));

test('AC-2/AC-4: Störungsseite fragt Health ab, zeigt Statuszeile, online-Ereignis lädt nicht neu', async ({ page }) => {
	let health = 0;
	await page.route('**/api/health', (r) => {
		health++;
		return r.fulfill({ status: 503, body: 'down' });
	});
	await page.goto('/stoerung.html');
	await expect(page.getByRole('heading', { name: /Dienst gestört|Service unavailable/ })).toBeVisible();
	await expect.poll(() => health).toBeGreaterThan(0);
	await expect(page.locator('[data-gz-status]')).toContainText(/\d{2}:\d{2}/);
	const vorher = health;
	await page.getByRole('button', { name: /Jetzt erneut versuchen|Try again now/ }).click();
	await expect.poll(() => health).toBeGreaterThan(vorher);
	await page.evaluate(() => window.dispatchEvent(new Event('online')));
	await expect(page.getByRole('heading', { name: /Dienst gestört|Service unavailable/ })).toBeVisible();
});

test('AC-3: erst 503, dann 200 auf Health → Seite lädt von selbst neu', async ({ page }) => {
	let antwort = 503;
	await page.route('**/api/health', (r) => r.fulfill({ status: antwort, body: antwort === 200 ? '{"status":"ok"}' : 'down' }));
	await page.goto('/stoerung.html');
	await expect(page.getByRole('heading', { name: /Dienst gestört|Service unavailable/ })).toBeVisible();
	antwort = 200;
	const nav = page.waitForEvent('framenavigated', { timeout: 40_000 });
	await page.getByRole('button', { name: /Jetzt erneut versuchen|Try again now/ }).click();
	await nav;
});

test('AC-10: Dark-Wahl → dunkle Störungsseite', async ({ page }) => {
	await page.addInitScript(() => localStorage.setItem('gz-dark', '1'));
	await page.route('**/api/health', (r) => r.fulfill({ status: 503, body: 'down' }));
	await page.goto('/stoerung.html');
	await expect(page.locator('html')).toHaveAttribute('data-theme', 'dark');
});

test('AC-8: ohne Netz erscheint „Kein Netz“, nie „Dienst gestört“', async ({ page, context }) => {
	await activateServiceWorker(page, '/');
	await context.setOffline(true);
	try {
		await page.goto('/archiv').catch(() => {});
		await expect(page.getByRole('heading', { name: /Kein Netz|No connection/ })).toBeVisible();
		await expect(page.getByText(/Dienst gestört|Service unavailable/)).toHaveCount(0);
	} finally {
		await context.setOffline(false);
	}
});

test('AC-1/AC-7: Server liefert 502 für eine Seite → Störungsseite mit Status 503', async ({ page }) => {
	// `context.route` fängt Abrufe des Service Workers nicht ab (gemessen, siehe
	// pwa-update-erkennung.spec.ts) — die Störung kommt darum vom ausliefernden Weg.
	const ausl = await starteAuslieferung();
	try {
		// `/archiv` vorher NICHT besuchen: ein abgelegter Stand hätte Vorrang.
		await activateServiceWorker(page, `${ausl.origin}/`);
		ausl.stoereSeite('/archiv', 502);
		const antwort = await page.goto(`${ausl.origin}/archiv`);
		expect(antwort?.status()).toBe(503);
		await expect(page.getByRole('heading', { name: /Dienst gestört|Service unavailable/ })).toBeVisible();
	} finally {
		ausl.entstoeren();
		await ausl.schliessen();
	}
});

test('AC-5: 404-Seite kommt unverändert an, ohne Störungsbild', async ({ page }) => {
	await activateServiceWorker(page, '/');
	const antwort = await page.goto('/gibt-es-nicht-4128');
	expect(antwort?.status()).toBe(404);
	await expect(page.getByText(/Dienst gestört|Service unavailable/)).toHaveCount(0);
});
