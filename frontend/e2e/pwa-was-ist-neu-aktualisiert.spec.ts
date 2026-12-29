// Issue #4151 (Epic #4120, Scheibe S4) — „Aktualisiert – das ist neu“ einmalig nach einem Update
// ohne Hinweis und „Nach neuer Version suchen“ im Konto-Menü.
// Spec: docs/specs/modules/was_ist_neu.md (AC-22, AC-23, AC-24, AC-25, AC-28)
//
// Ausfuehrung (eine Datei, ein Lauf):
//   cd frontend && npx playwright test e2e/pwa-was-ist-neu-aktualisiert.spec.ts --project=pwa --reporter=list

import { expect, type Page } from '@playwright/test';
import { test } from './pwaFixture.ts';
import { assertNotProdBaseURL } from './prodUrlGuard.ts';
import { AUTH_STATE, activateServiceWorker, starteAuslieferung, type Auslieferung } from './pwaHelpers.ts';

test.use({ serviceWorkers: 'allow' });
test.beforeEach(({ baseURL }) => assertNotProdBaseURL(baseURL ?? ''));

const MERKER = 'gz-version-gesehen';
const MOBIL = { width: 393, height: 852 };
const IOS_SAFARI_UA =
	'Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 ' +
	'(KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1';

const karte = (page: Page) => page.getByTestId('aktualisiert-hinweis');
const hinweis = (page: Page) => page.getByTestId('update-hinweis');

/** Hoechste Eintragsnummer der laufenden Fassung (= „meine“ Version). */
async function eigeneNummer(page: Page): Promise<number> {
	const k = (await (await page.request.get('/version-notizen?lang=de')).json()) as {
		eintraege: { nummer: number }[];
	};
	return Math.max(...k.eintraege.map((e) => e.nummer));
}

/** Merker auf eine aeltere Version stellen und neu laden = „Kaltstart nach Update ohne Hinweis“. */
async function altenMerkerSetzen(page: Page, nummer: number): Promise<void> {
	await page.evaluate(([k, n]) => localStorage.setItem(k, String(n)), [MERKER, nummer] as const);
	await page.reload();
}

test('AC-22 + AC-28: Kaltstart nach Update → „Aktualisiert“ einmalig, nach „OK“ und Neuladen nicht mehr', async ({ page }) => {
	await page.goto('/trips');
	const n = await eigeneNummer(page);
	await altenMerkerSetzen(page, n - 1);

	await expect(karte(page)).toBeVisible({ timeout: 15_000 });
	await expect(page.getByTestId('aktualisiert-titel')).toHaveText(`Aktualisiert auf die Version „${n}“ – das ist neu`);
	await expect(page.getByTestId('aktualisiert-satz')).not.toHaveText('');
	await expect(hinweis(page)).toHaveCount(0);

	await page.getByTestId('aktualisiert-ok').click();
	await expect(karte(page)).toHaveCount(0);
	await page.reload();
	await page.waitForLoadState('networkidle');
	await expect(karte(page)).toHaveCount(0);
	expect(await page.evaluate((k) => localStorage.getItem(k), MERKER)).toBe(String(n));
});

test('AC-22: Erstbesuch ohne Merker zeigt nichts', async ({ page }) => {
	await page.goto('/trips');
	await page.evaluate((k) => localStorage.removeItem(k), MERKER);
	await page.reload();
	await page.waitForLoadState('networkidle');
	await expect(karte(page)).toHaveCount(0);
});

test('AC-23: „Aktualisiert“ und iOS-Installationsangebot fällig → erst „Aktualisiert“, nach „OK“ das Angebot, nie beide', async ({
	browser,
	baseURL
}) => {
	const context = await browser.newContext({
		baseURL,
		storageState: AUTH_STATE,
		serviceWorkers: 'allow',
		userAgent: IOS_SAFARI_UA,
		viewport: { width: 390, height: 844 }
	});
	try {
		const page = await context.newPage();
		await page.goto('/trips');
		const n = await eigeneNummer(page);
		await altenMerkerSetzen(page, n - 1);
		const ios = page.getByTestId('ios-install-hint');

		await expect(karte(page)).toBeVisible({ timeout: 15_000 });
		await expect(ios, 'nie zwei Hinweise zugleich').toHaveCount(0);
		await page.getByTestId('aktualisiert-ok').click();
		await expect(karte(page)).toHaveCount(0);
		await expect(ios).toBeVisible();
	} finally {
		await context.close();
	}
});

async function mitAuslieferung(fn: (ausl: Auslieferung) => Promise<void>): Promise<void> {
	const ausl = await starteAuslieferung();
	try {
		await fn(ausl);
	} finally {
		await ausl.schliessen();
	}
}

test('AC-24 (mobil): neue Version wartet, Tipp auf „Nach neuer Version suchen“ direkt nach einer Prüfung → Update-Hinweis', async ({
	page
}) => {
	await mitAuslieferung(async (ausl) => {
		await page.setViewportSize(MOBIL);
		await page.clock.install();
		await activateServiceWorker(page, `${ausl.origin}/trips`);
		// Eine Pruefung laeuft eben (Sichtbarkeitswechsel) → die 60-s-Drossel ist scharf.
		await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
		await ausl.neueFassungAusliefern();

		await page.getByTestId('konto-kreis').click();
		await expect(page.getByTestId('version-suchen')).toHaveText('Nach neuer Version suchen');
		await page.getByTestId('version-suchen').click();

		await expect(hinweis(page)).toBeVisible({ timeout: 30_000 });
		await expect(page.getByTestId('konto-sheet'), 'Menü schließt, der Hinweis ist nicht verdeckt').toHaveCount(0);
	});
});

test('AC-24 (Desktop): dasselbe über das Benutzermenü', async ({ page }) => {
	await mitAuslieferung(async (ausl) => {
		await page.setViewportSize({ width: 1440, height: 900 });
		await page.clock.install();
		await activateServiceWorker(page, `${ausl.origin}/trips`);
		await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
		await ausl.neueFassungAusliefern();

		await page.getByTestId('desktop-sidebar').getByTestId('benutzermenue-knopf').click();
		await page.getByTestId('version-suchen').click();
		await expect(hinweis(page)).toBeVisible({ timeout: 30_000 });
	});
});

test('AC-25: keine neue Version → kurze Rückmeldung, kein Hinweis (mobil, DE)', async ({ page }) => {
	await mitAuslieferung(async (ausl) => {
		await page.setViewportSize(MOBIL);
		await activateServiceWorker(page, `${ausl.origin}/trips`);
		await page.getByTestId('konto-kreis').click();
		await page.getByTestId('version-suchen').click();

		await expect(page.getByTestId('version-suchen-status')).toHaveText('Du hast schon die neueste Version.');
		await expect(hinweis(page)).toHaveCount(0);
	});
});

test('AC-25: dieselbe Rückmeldung am Rechner, auf Englisch', async ({ page }) => {
	await page.goto('/trips');
	const setze = async (lang: 'de' | 'en') =>
		expect((await page.request.put('/api/auth/profile', { data: { language: lang } })).ok()).toBeTruthy();
	await setze('en');
	try {
		await mitAuslieferung(async (ausl) => {
			await page.setViewportSize({ width: 1440, height: 900 });
			await activateServiceWorker(page, `${ausl.origin}/trips`);
			await page.getByTestId('desktop-sidebar').getByTestId('benutzermenue-knopf').click();
			await expect(page.getByTestId('version-suchen')).toHaveText('Check for a new version');
			await page.getByTestId('version-suchen').click();
			await expect(page.getByTestId('version-suchen-status')).toHaveText('You already have the latest version.');
			await expect(hinweis(page)).toHaveCount(0);
		});
	} finally {
		await setze('de');
	}
});
