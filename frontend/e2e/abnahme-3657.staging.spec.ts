// Staging-Abnahme Issue #3657 — Hilfeseite und Willkommen-Karte nennen „Orte-Abo“ statt „Ortsvergleich“
// (Spec docs/specs/modules/feat_3657_orte_hilfe_willkommen.md, AC-1 und AC-2).
//
// Läuft NICHT im PR-CI, sondern nur in /e2e-verify gegen Staging:
//   ssh henemm-pruefen spec-run playwright.abnahme-3657.staging.config.ts e2e/abnahme-3657.staging.spec.ts [--lang en]
//
// Sprache: RUNLANG=en (spec-run --lang en) -> EN, sonst DE (e2e/kontosprache.ts). Gesetzt wird sie am
// Wegwerf-Nutzer (Kontosprache, ADR-0104), das geteilte Prüfkonto bleibt unverändert.
//
// Konto: ein frisch registrierter Wegwerf-Nutzer `gregor-test+<tag>@henemm.com` (Muster
// onboarding-willkommen.staging.spec.ts), denn nur ein NEUES Konto trägt `onboarding_pending` und sieht
// die Willkommen-Karte. Das Prüfkonto (e2e/pruefkontoZugang.ts) dient nur als angemeldete Sitzung für den
// Staging-Token-Testweg der E-Mail-Bestätigung. Am Ende wird der Wegwerf-Nutzer gelöscht.
// Es wird keine Mail ausgelöst (kein Testmail-Knopf), nichts angelegt außer dem Wegwerf-Konto.
//
// Sollwortlaute stehen hier als feste Literale (Spec „Implementation Details“), nicht aus dem Katalog.
// Bekannte Grenze: Registrierung 5/Stunde je IP.

import { randomBytes } from 'node:crypto';
import { test, expect, request as pwRequest, type APIRequestContext, type BrowserContext, type Page } from '@playwright/test';
import { assertNotProdBaseURL } from './prodUrlGuard';
import { pruefkontoZugang } from './pruefkontoZugang.ts';
import { ausUmgebung, wegwerfPasswort } from './stagingZugang';
import { laufSprache, setzeKontosprache, type Sprache } from './kontosprache';

test.describe.configure({ mode: 'serial' });

const SPRACHE: Sprache = laufSprache(process.env);

const SOLL: Record<Sprache, { morgens: string; abendsSchluss: string; willkommen: string }> = {
	de: {
		morgens:
			'Morgens kommt ein Briefing mit dem Wetter für die Etappe des Tages bzw. für dein Orte-Abo (Standard: 07:00 Uhr).',
		abendsSchluss: 'Die Zeiten stehen im Reiter Zustellung deines Trips bzw. Orte-Abos.',
		willkommen:
			'Gregor schickt dir morgens und abends ein Briefing zu deinen Trips und Orte-Abos und meldet Alarme, wenn sich ' +
			'das Wetter ändert. Du kannst einen Trip oder ein Orte-Abo anlegen und vorab eine Testmail an deine bestätigte ' +
			'Adresse senden.'
	},
	en: {
		morgens:
			"In the morning, a briefing arrives with the weather for the day's stage or for your locations subscription (default: 07:00).",
		abendsSchluss: 'The times are set in the Delivery tab of your trip or locations subscription.',
		willkommen:
			'Gregor sends you a briefing every morning and evening for your trips and locations subscriptions and reports ' +
			'alerts when the weather changes. You can create a trip or a locations subscription and send a test email to ' +
			'your verified address beforehand.'
	}
};
const KURZ: Record<Sprache, string> = { de: 'dein Orte-Abo (Standard: 07:00 Uhr)', en: 'for your locations subscription (default: 07:00)' };
// Alter Name in beiden Sprachen verboten (AC-1/AC-2).
const ALTER_NAME = /Ortsvergleich|comparison/i;

const GAST_PASSWORT = wegwerfPasswort();
let admin: APIRequestContext | undefined;
let gast: BrowserContext | undefined;
let registriert = false;

/** Registrieren -> Staging-Token (Sitzung des Prüfkontos) -> bestätigen -> anmelden, im Gast-Kontext. */
async function registriereWegwerfNutzer(adminApi: APIRequestContext, gastApi: APIRequestContext, username: string, email: string) {
	const reg = await gastApi.post('/api/auth/register', { data: { username, password: GAST_PASSWORT, email } });
	if (![200, 201].includes(reg.status())) throw new Error(`Registrierung fehlgeschlagen: HTTP ${reg.status()} ${await reg.text()}`);
	registriert = true;
	// ADR-0105: der Server vergibt die Konto-ID selbst (`u-<8hex>`); Folgeschritte nutzen die `id`.
	const { id } = (await reg.json().catch(() => ({}))) as { id?: unknown };
	if (typeof id !== 'string' || id === '') throw new Error(`Registrierung lieferte keine Konto-ID: ${await reg.text()}`);
	const tokenAntwort = await adminApi.post('/api/auth/verify-email/staging-token', { data: { username: id } });
	if (!tokenAntwort.ok()) throw new Error(`Staging-Token-Testweg antwortet HTTP ${tokenAntwort.status()}`);
	const { token } = (await tokenAntwort.json()) as { token?: string };
	if (!token) throw new Error('Staging-Token-Testweg lieferte kein Token');
	const ok = await gastApi.post('/api/auth/verify-email', { data: { user: id, token } });
	if (!ok.ok()) throw new Error(`Bestätigung fehlgeschlagen: HTTP ${ok.status()}`);
	const login = await gastApi.post('/api/auth/login', { data: { username: id, password: GAST_PASSWORT } });
	if (!login.ok()) throw new Error(`Login fehlgeschlagen: HTTP ${login.status()}`);
}

async function oeffne(page: Page, pfad: string): Promise<void> {
	await page.goto(pfad);
	await expect(page.locator('html'), `Oberfläche in der Laufsprache ${SPRACHE}`).toHaveAttribute('lang', SPRACHE, {
		timeout: 20_000
	});
}

test.beforeAll(async ({ browser }, info) => {
	const use = info.project.use;
	const base = (use.baseURL as string | undefined) ?? 'https://staging.gregor20.henemm.com';
	assertNotProdBaseURL(base);
	// #2961: Zugangsdaten erst hier, zur Laufzeit.
	const httpCredentials = {
		username: ausUmgebung('GZ_VALIDATOR_USER', 'E2E_USER'),
		password: ausUmgebung('GZ_VALIDATOR_PASS', 'E2E_PASS')
	};
	const konto = pruefkontoZugang();
	admin = await pwRequest.newContext({ baseURL: base, httpCredentials, ignoreHTTPSErrors: true });
	const adminLogin = await admin.post('/api/auth/login', { data: { username: konto.user, password: konto.pass } });
	expect(adminLogin.ok(), `Login Prüfkonto HTTP ${adminLogin.status()}`).toBeTruthy();

	const username = `e2e3657${randomBytes(4).toString('hex')}`;
	gast = await browser.newContext({
		baseURL: base,
		httpCredentials,
		ignoreHTTPSErrors: true,
		serviceWorkers: 'block',
		locale: SPRACHE === 'en' ? 'en-US' : 'de-DE'
	});
	await registriereWegwerfNutzer(admin, gast.request, username, `gregor-test+${username}@henemm.com`);
	await setzeKontosprache(gast.request, SPRACHE);
});

test.afterAll(async () => {
	try {
		if (gast && registriert) {
			// #2160: Kontolöschung verlangt Re-Auth (Passwort).
			const geloescht = await gast.request.post('/api/auth/account/delete', { data: { password: GAST_PASSWORT } });
			expect(geloescht.status(), `Wegwerf-Konto löschen HTTP ${geloescht.status()}`).toBe(200);
		}
	} finally {
		await gast?.close().catch(() => {});
		await admin?.post('/api/auth/logout').catch(() => {});
		await admin?.dispose().catch(() => {});
	}
});

test('AC-1: Hilfeseite, Briefing-Abschnitt nennt „Orte-Abo“/„locations subscription“', async () => {
	const page = await gast!.newPage();
	await oeffne(page, '/hilfe');
	const abschnitt = page.getByTestId('hilfe-briefing');
	await expect(abschnitt, 'AC-1: Briefing-Abschnitt sichtbar').toBeVisible({ timeout: 20_000 });
	await expect(abschnitt, 'AC-1: Kurzform morgens').toContainText(KURZ[SPRACHE]);
	await expect(abschnitt, 'AC-1: voller Satz morgens').toContainText(SOLL[SPRACHE].morgens);
	await expect(abschnitt, 'AC-1: Schluss abends').toContainText(SOLL[SPRACHE].abendsSchluss);
	const text = await abschnitt.innerText();
	expect(text, 'AC-1: kein alter Name im Briefing-Abschnitt').not.toMatch(ALTER_NAME);
	await page.close();
});

test('AC-2: Willkommen-Karte des neuen Nutzers nennt „Orte-Abos“/„locations subscriptions“', async () => {
	const profil = (await (await gast!.request.get('/api/auth/profile')).json()) as Record<string, unknown>;
	expect(profil.onboarding_pending, 'neues Konto trägt onboarding_pending').toBe(true);
	const page = await gast!.newPage();
	await oeffne(page, '/');
	const karte = page.getByTestId('onboarding-willkommen');
	await expect(karte, 'AC-2: Willkommen-Karte sichtbar').toBeVisible({ timeout: 20_000 });
	await expect(karte, 'AC-2: voller Willkommen-Text').toContainText(SOLL[SPRACHE].willkommen);
	const text = await karte.innerText();
	expect(text, 'AC-2: kein alter Name in der Willkommen-Karte').not.toMatch(ALTER_NAME);
	await page.close();
});
