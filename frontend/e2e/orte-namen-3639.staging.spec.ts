// Staging-Abnahme Issue #3639 — Bereichsname „Orte“/„Locations“ in der Oberfläche
// (Spec docs/specs/modules/feat_3639_orte_namen_oberflaeche.md, AC-1 bis AC-5).
//
// Läuft NICHT im PR-CI, sondern nur in /e2e-verify gegen Staging:
//   ssh henemm-pruefen spec-run playwright.3639-orte-namen.staging.config.ts e2e/orte-namen-3639.staging.spec.ts [--lang en]
//
// Konto: Prüfkonto (e2e/pruefkontoZugang.ts, nur der Login-Teil, GZ_PRUEFKONTO_* vor GZ_AUTH_*). REIN LESEND: es wird
// nichts angelegt, gespeichert oder gelöscht; der Anlege-Assistent /compare/new wird nur angesehen, nie abgeschickt.
// Die Kontosprache wird für den Lauf auf die Laufsprache gesetzt (RUNLANG=en bei --lang en) und am Ende auf den
// vorherigen Wert zurückgestellt. Soll-Texte kommen aus den Sprachkatalogen (nav.json, listen.json, home.json,
// vergleich.json) der Laufsprache und werden gegen die wörtlichen Spec-Werte (SOLL) geprüft.

import { test, expect, request as pwRequest, type APIRequestContext, type Cookie, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { assertNotProdBaseURL } from './prodUrlGuard';
import { pruefkontoZugang } from './pruefkontoZugang.ts';
import { laufSprache, setzeKontosprache, type Sprache } from './kontosprache';

test.describe.configure({ mode: 'serial' });

const SPRACHE: Sprache = laufSprache(process.env);
const FRONTEND = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');

function katalog(datei: string): Record<string, string> {
	return JSON.parse(readFileSync(path.join(FRONTEND, 'src/lib/i18n/messages', SPRACHE, datei), 'utf8'));
}
const KAT = { ...katalog('nav.json'), ...katalog('listen.json'), ...katalog('home.json'), ...katalog('vergleich.json') };

/** Katalogtext der Laufsprache; fehlender Schlüssel bricht ab. */
function text(schluessel: string): string {
	const roh = KAT[schluessel];
	if (roh === undefined) throw new Error(`Katalogschlüssel ${schluessel} fehlt (${SPRACHE})`);
	return roh;
}
const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

const T = {
	menue: text('nav.hauptmenue.vergleich'), // Seitenleiste am Computer
	menueUnten: text('nav.unten.vergleich'), // untere Leiste am Handy
	titel: text('listen.vergleiche.titel'), // h1 der Liste, Brotkrumen-Elternteil
	neu: text('vergleich.neu.neuer_vergleich'), // Eyebrow/Brotkrumen-Kind im Assistenten
	reiter: text('vergleich.anlegen.reiter'), // erster Reiter
	knopf: text('onboarding.willkommen.neuer_vergleich'), // Anlege-Knopf Startseite/Liste
	archiv: text('listen.archiv.vergleiche') // Archiv-Reiter
};
// Spec-Wortlaut: der Katalog darf hiervon nicht abweichen.
const SOLL: Record<Sprache, typeof T> = {
	de: { menue: 'Orte', menueUnten: 'Orte', titel: 'Orte', neu: 'Neues Orte-Abo', reiter: 'Name', knopf: '+ Neues Orte-Abo', archiv: 'Orte' },
	en: {
		menue: 'Locations',
		menueUnten: 'Locations',
		titel: 'Locations',
		neu: 'New locations subscription',
		reiter: 'Name',
		knopf: '+ New locations subscription',
		archiv: 'Locations'
	}
};
// AC-3: im sichtbaren Text des Assistenten nirgends „Vergleich“ bzw. „comparison“.
// Ohne Groß/Klein-Unterscheidung, weil innerText CSS-Großschreibung (Eyebrow) mitliefert.
const VERBOTEN = SPRACHE === 'en' ? /comparison/i : /vergleich/i;

let api: APIRequestContext;
let sitzung: Cookie[] = [];
let spracheVorher: Sprache | null = null;

test.beforeAll(async ({}, info) => {
	const use = info.project.use;
	const base = (use.baseURL as string | undefined) ?? 'https://staging.gregor20.henemm.com';
	assertNotProdBaseURL(base);
	const { user, pass } = pruefkontoZugang();
	api = await pwRequest.newContext({ baseURL: base, httpCredentials: use.httpCredentials, ignoreHTTPSErrors: true });
	const login = await api.post('/api/auth/login', { data: { username: user, password: pass } });
	expect(login.ok(), `Login Prüfkonto HTTP ${login.status()}`).toBeTruthy();

	const profil = (await (await api.get('/api/auth/profile')).json()) as { language?: string };
	spracheVorher = profil.language === 'en' || profil.language === 'de' ? profil.language : null;
	await setzeKontosprache(api, SPRACHE);

	sitzung = (await api.storageState()).cookies as Cookie[];
});

test.beforeEach(async ({ page }) => {
	await page.context().addCookies(sitzung);
});

test.afterAll(async () => {
	if (!api) return;
	try {
		if (spracheVorher && spracheVorher !== SPRACHE) await setzeKontosprache(api, spracheVorher);
		await api.post('/api/auth/logout').catch(() => {});
	} finally {
		await api.dispose();
	}
});

// ── Werkzeuge ────────────────────────────────────────────────────────────────

const sichtbar = (page: Page, testid: string) => page.locator(`[data-testid="${testid}"]:visible`).first();

async function oeffne(page: Page, pfad: string): Promise<void> {
	await page.goto(pfad);
	await expect(page.locator('html'), `Oberfläche in der Laufsprache ${SPRACHE}`).toHaveAttribute('lang', SPRACHE, { timeout: 20_000 });
}

// ── Tests ────────────────────────────────────────────────────────────────────

test('Katalog: Soll-Texte stehen wörtlich wie in der Spec', async () => {
	expect(T).toEqual(SOLL[SPRACHE]);
});

test('AC-1: Menüpunkt zu /compare heißt „Orte“/„Locations“', async ({ page }, info) => {
	const mobil = info.project.name === 'handy';
	await oeffne(page, '/');
	if (mobil) {
		const punkt = sichtbar(page, 'bottom-nav-item-compare');
		await expect(punkt, 'AC-1: Punkt der unteren Leiste sichtbar').toBeVisible({ timeout: 20_000 });
		await expect(punkt, 'AC-1: führt zu /compare').toHaveAttribute('href', '/compare');
		await expect(punkt, 'AC-1: Name in der unteren Leiste').toHaveText(T.menueUnten);
	} else {
		const punkt = sichtbar(page, 'nav-compare');
		await expect(punkt, 'AC-1: Punkt der Seitenleiste sichtbar').toBeVisible({ timeout: 20_000 });
		await expect(punkt, 'AC-1: führt zu /compare').toHaveAttribute('href', '/compare');
		await expect(punkt, 'AC-1: Name in der Seitenleiste').toHaveText(T.menue);
	}
});

test('AC-2: Überschrift der Liste /compare heißt „Orte“/„Locations“', async ({ page }) => {
	await oeffne(page, '/compare');
	await expect(page.getByRole('heading', { level: 1, name: T.titel, exact: true }), 'AC-2: h1 der Liste').toBeVisible({ timeout: 20_000 });
});

test('AC-3: Anlege-Assistent /compare/new (nur ansehen)', async ({ page }, info) => {
	const mobil = info.project.name === 'handy';
	await oeffne(page, '/compare/new');
	const editor = page.getByTestId('compare-editor');
	await expect(editor).toBeVisible({ timeout: 20_000 });

	if (mobil) {
		await expect(sichtbar(page, 'cm-mobile-tab-vergleich'), 'AC-3: erster Reiter „Name“').toHaveText(T.reiter);
		const kopf = sichtbar(page, 'cm-mobile-head');
		await expect(kopf.getByTestId('back-link'), 'AC-3/AC-2: Brotkrumen-Elternteil').toHaveText(T.titel);
		await expect(kopf.getByTestId('back-link'), 'AC-3/AC-2: Elternteil führt zu /compare').toHaveAttribute('href', '/compare');
		await expect(kopf.getByText(T.neu, { exact: true }), 'AC-3: Eyebrow „Neues Orte-Abo“').toBeVisible();
	} else {
		await expect(sichtbar(page, 'compare-editor-tab-vergleich'), 'AC-3: erster Reiter „Name“').toHaveText(T.reiter);
		const pfad = sichtbar(page, 'cm-desktop-breadcrumb');
		const eltern = pfad.getByRole('link');
		await expect(eltern, 'AC-3/AC-2: Brotkrumen-Elternteil').toHaveText(T.titel);
		await expect(eltern, 'AC-3/AC-2: Elternteil führt zu /compare').toHaveAttribute('href', '/compare');
		await expect(pfad, 'AC-3: Brotkrumen-Kind „Neues Orte-Abo“').toContainText(T.neu);
		await expect(page.locator('.cm-desktop .ar-held').getByText(T.neu, { exact: true }), 'AC-3: Eyebrow „Neues Orte-Abo“').toBeVisible();
	}

	const sichtbarerText = await editor.innerText();
	expect(sichtbarerText, `AC-3: kein ${VERBOTEN} im sichtbaren Text des Assistenten`).not.toMatch(VERBOTEN);
	// Rein lesend: nichts ausgefüllt, nichts abgeschickt.
});

test('AC-4: Anlege-Knopf „+ Neues Orte-Abo“/„+ New locations subscription“', async ({ page }, info) => {
	const mobil = info.project.name === 'handy';
	// Startseite: je nach Kontozustand zeigt sie den Knopf (Kopf oder Willkommen-Karte). Jeder sichtbare
	// Link nach /compare/new muss den neuen Wortlaut tragen.
	await oeffne(page, '/');
	await expect(page.locator('main').first()).toBeVisible({ timeout: 20_000 });
	const aufStart = page.locator('a[href="/compare/new"]:visible');
	const nStart = await aufStart.count();
	for (let i = 0; i < nStart; i++) {
		await expect(aufStart.nth(i), `AC-4: Startseiten-Knopf ${i + 1}`).toHaveText(T.knopf);
	}

	// Die Orte-Liste trägt den Knopf immer: robuste Prüfung unabhängig vom Kontozustand.
	await oeffne(page, '/compare');
	const knopf = mobil ? sichtbar(page, 'compare-list-new-mobile') : page.locator('a[href="/compare/new"]:visible').first();
	await expect(knopf, 'AC-4: Anlege-Knopf auf der Orte-Liste').toBeVisible({ timeout: 20_000 });
	await expect(knopf, 'AC-4: Wortlaut des Anlege-Knopfs').toHaveText(T.knopf);
});

test('AC-5: Archiv-Reiter heißt „Orte“/„Locations“', async ({ page }) => {
	await oeffne(page, '/archiv');
	const reiter = page.getByRole('button', { name: new RegExp(`^${escape(T.archiv)}\\s*\\d+$`) });
	await expect(reiter, 'AC-5: Archiv-Reiter mit Zähler').toBeVisible({ timeout: 20_000 });
});
