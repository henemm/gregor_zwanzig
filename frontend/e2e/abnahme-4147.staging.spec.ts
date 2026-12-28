// Staging-Abnahme Issue #4147 (Epic #4120, Scheibe S0) — Rangfolge der Systemhinweise nach BED-02:
// Neue Version → Installieren (iOS) → Passkey; nie zwei Hinweise zugleich; auf der Anlege-Seite bleibt
// der Update-Hinweis zurückgehalten und der nächste Rang gilt (Spec docs/specs/modules/was_ist_neu.md,
// AC-1 und AC-2).
//
// Läuft NICHT im PR-CI (.staging.spec.ts ist dort ausgeschlossen), sondern nur in /e2e-verify:
//   ssh henemm-pruefen spec-run playwright.abnahme-4147.staging.config.ts e2e/abnahme-4147.staging.spec.ts [--lang en]
//
// Neue Fassung: `triggerServiceWorkerUpdate` (pwaHelpers.ts) meldet eine zweite Worker-Skript-Adresse an,
// dadurch wartet auf dem ausgelieferten Staging-Stand eine neue Fassung (Muster pwa-nachweis.staging.spec.ts).
// Das wirkt nur im Browser-Kontext des Laufs, nicht auf Staging selbst.
// Konto: GZ_AUTH_* (bei --lang en das EN-Konto); es wird nichts gespeichert und nichts am Konto geändert.
// Passkey-Rang: in der CI belegt (pwa-update-erkennung.spec.ts), hier nicht, weil er das geteilte Konto
// verändern müsste.

import { test, expect, request as pwRequest, type Browser, type BrowserContext, type Page } from '@playwright/test';
import { assertNotProdBaseURL } from './prodUrlGuard';
import { ausUmgebung } from './stagingZugang';
import { laufSprache, type Sprache } from './kontosprache';
import { activateServiceWorker, triggerServiceWorkerUpdate } from './pwaHelpers.ts';

const SPRACHE: Sprache = laufSprache(process.env);

// Sollwortlaute aus dem Katalog (bausteine.json), hier als feste Literale.
const SOLL: Record<Sprache, { verfuegbar: string; spaeter: string }> = {
	de: { verfuegbar: 'Neue Version verfügbar', spaeter: 'Später' },
	en: { verfuegbar: 'New version available', spaeter: 'Later' }
};

const IPHONE_UA =
	'Mozilla/5.0 (iPhone; CPU iPhone OS 17_5 like Mac OS X) AppleWebKit/605.1.15 ' +
	'(KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1';
const IPAD_UA =
	'Mozilla/5.0 (iPad; CPU OS 17_5 like Mac OS X) AppleWebKit/605.1.15 ' +
	'(KHTML, like Gecko) Version/17.5 Mobile/15E148 Safari/604.1';

const GERAETE = [
	{ name: 'mobil 393 px', viewport: { width: 393, height: 852 }, userAgent: IPHONE_UA },
	{ name: 'Desktop 1280 px', viewport: { width: 1280, height: 800 }, userAgent: IPAD_UA }
] as const;

type Geraet = (typeof GERAETE)[number];

async function angemeldeterKontext(browser: Browser, base: string, geraet: Geraet): Promise<BrowserContext> {
	assertNotProdBaseURL(base);
	// #2961: Zugangsdaten erst zur Laufzeit.
	const httpCredentials = {
		username: ausUmgebung('GZ_VALIDATOR_USER', 'E2E_USER'),
		password: ausUmgebung('GZ_VALIDATOR_PASS', 'E2E_PASS')
	};
	const api = await pwRequest.newContext({ baseURL: base, httpCredentials, ignoreHTTPSErrors: true });
	try {
		const login = await api.post('/api/auth/login', {
			data: { username: ausUmgebung('GZ_AUTH_USER'), password: ausUmgebung('GZ_AUTH_PASS') }
		});
		expect(login.ok(), `Anmeldung auf Staging: HTTP ${login.status()}`).toBeTruthy();
		const ctx = await browser.newContext({
			baseURL: base,
			httpCredentials,
			ignoreHTTPSErrors: true,
			serviceWorkers: 'allow',
			viewport: geraet.viewport,
			userAgent: geraet.userAgent,
			locale: SPRACHE === 'en' ? 'en-US' : 'de-DE'
		});
		await ctx.addCookies((await api.storageState()).cookies);
		return ctx;
	} finally {
		await api.dispose();
	}
}

async function inLaufsprache(page: Page): Promise<void> {
	await expect(page.locator('html'), `Oberfläche in der Laufsprache ${SPRACHE}`).toHaveAttribute('lang', SPRACHE, {
		timeout: 20_000
	});
}

function updateHinweis(page: Page) {
	return page.getByTestId('update-hinweis');
}
function iosHinweis(page: Page) {
	return page.getByTestId('ios-install-hint');
}

function basis(use: { baseURL?: string }): string {
	return use.baseURL ?? 'https://staging.gregor20.henemm.com';
}

for (const geraet of GERAETE) {
	test(`#4147 AC-1 (${geraet.name}, ${SPRACHE}): Update-Hinweis verdrängt den iOS-Hinweis, nach „${SOLL[SPRACHE].spaeter}" kehrt er zurück`, async ({
		browser
	}, info) => {
		const ctx = await angemeldeterKontext(browser, basis(info.project.use), geraet);
		try {
			const page = await ctx.newPage();
			await activateServiceWorker(page, '/');
			await inLaufsprache(page);
			await expect(iosHinweis(page), 'Vorbedingung: iOS-Hinweis sichtbar').toBeVisible({ timeout: 15_000 });
			await expect(updateHinweis(page), 'Vorbedingung: noch kein Update-Hinweis').toHaveCount(0);

			await triggerServiceWorkerUpdate(page);
			await expect(updateHinweis(page), 'AC-1: Update-Hinweis hat den höchsten Rang').toBeVisible({ timeout: 30_000 });
			await expect(updateHinweis(page)).toContainText(SOLL[SPRACHE].verfuegbar);
			await expect(iosHinweis(page), 'AC-1: nie zwei Hinweise zugleich').toHaveCount(0);
			await page.screenshot({ path: info.outputPath('update-zuerst.png') });

			await updateHinweis(page).getByRole('button', { name: SOLL[SPRACHE].spaeter, exact: true }).click();
			await expect(updateHinweis(page)).toHaveCount(0);
			await expect(iosHinweis(page), `AC-1: nach „${SOLL[SPRACHE].spaeter}" erscheint der iOS-Hinweis wieder`).toBeVisible({
				timeout: 15_000
			});
		} finally {
			await ctx.close();
		}
	});
}

test(`#4147 AC-2 (mobil 393 px, ${SPRACHE}): auf /trips/new bleibt der Update-Hinweis zurückgehalten, Eingabe bleibt`, async ({
	browser
}, info) => {
	const ctx = await angemeldeterKontext(browser, basis(info.project.use), GERAETE[0]);
	try {
		const page = await ctx.newPage();
		await activateServiceWorker(page, '/trips/new');
		await inLaufsprache(page);
		const feld = page.locator('main input[type="text"]:visible, main input:not([type]):visible').first();
		await expect(feld, 'Vorbedingung: Eingabefeld auf der Anlege-Seite').toBeVisible({ timeout: 15_000 });
		const eingabe = 'E2E-GZ-4147 nicht speichern';
		await feld.fill(eingabe);

		await triggerServiceWorkerUpdate(page);
		await page.waitForTimeout(3_000);
		await expect(updateHinweis(page), 'AC-2: Update-Hinweis stört das Anlegen nicht').toHaveCount(0);
		await expect(iosHinweis(page), 'AC-2: dann gilt der nächste Rang (iOS-Hinweis)').toBeVisible({ timeout: 15_000 });
		await expect(feld, 'AC-2: Eingabe geht nicht verloren').toHaveValue(eingabe);
		await page.screenshot({ path: info.outputPath('anlegeseite.png') });
	} finally {
		await ctx.close();
	}
});
