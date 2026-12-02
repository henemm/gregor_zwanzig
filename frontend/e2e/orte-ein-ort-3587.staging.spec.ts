// Staging-Abnahme Issue #3587 — Orte mit EINEM Ort anlegen, Einzahl „1 Ort“
// (Spec docs/specs/modules/feat_3587_orte_ein_ort_anlegen.md, AC-1 bis AC-6).
//
// Läuft NICHT im PR-CI, sondern nur in /e2e-verify gegen Staging:
//   ssh henemm-pruefen spec-run playwright.3587-abnahme.staging.config.ts e2e/orte-ein-ort-3587.staging.spec.ts [--lang en]
//
// Konto: Prüfkonto (e2e/pruefkontoZugang.ts, nur der Login-Teil, GZ_PRUEFKONTO_* vor GZ_AUTH_*). Kein Seed nötig: je
// Projekt legt das beforeAll einen Wegwerf-Ort E2E-GZ-3587-<lauf>-Ort-<projekt> per POST /api/locations an; das afterAll
// löscht ihn nach den Abos wieder (Sicherheitsnetz: alle Orte mit dem Laufmarker). Die Kontosprache wird für den Lauf auf die Laufsprache gesetzt (RUNLANG=en bei --lang en) und am
// Ende auf den vorherigen Wert zurückgestellt. Soll-Texte kommen aus den Sprachkatalogen (vergleich.json, listen.json,
// trip.json) der Laufsprache, damit DE und EN dieselbe Prüfung durchlaufen.
//
// Je Projekt (computer/handy) entsteht genau ein Orte-Abo mit dem Namensmarker E2E-GZ-3587-<lauf>-…; es wird nach dem
// Test über die API gelöscht (afterEach), ein Sicherheitsnetz im afterAll löscht übrig gebliebene Abos und Orte desselben Laufs.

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
const KAT = { ...katalog('vergleich.json'), ...katalog('listen.json'), ...katalog('trip.json') };

/** Katalogtext der Laufsprache mit eingesetzten Platzhaltern; fehlender Schlüssel bricht ab. */
function text(schluessel: string, werte: Record<string, string | number> = {}): string {
	const roh = KAT[schluessel];
	if (roh === undefined) throw new Error(`Katalogschlüssel ${schluessel} fehlt (${SPRACHE})`);
	return roh.replace(/\{(\w+)\}/g, (_, k: string) => String(werte[k] ?? `{${k}}`));
}
const escape = (s: string) => s.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');

const T = {
	minOrte: text('vergleich.neu.min_orte'), // „mind. einen Ort auswählen“ / „select at least one location“
	sperreWetter: text('trip.anlegen.gesperrt', { hinweis: text('vergleich.anlegen.sperre_wetter') }),
	minErforderlich: text('vergleich.orte.min_erforderlich'), // „min. 1 erforderlich“ / „min. 1 required“
	minKurz: text('vergleich.orte.min_kurz'), // „min. 1“
	passt: text('vergleich.orte.passt'), // „passt“ / „good“
	wetterWeiter: text('vergleich.neu.wetter_metriken'), // „Wetter →“ / „Weather →“
	nochEinOrt: text('vergleich.neu.noch_orte.one', { count: 1 }), // mobiler Weiter-Knopf ohne Ort
	einOrt: text('listen.anzahl.orte.one', { count: 1 }) // „1 Ort“ / „1 location“
};
// Spec AC-6: die englischen Soll-Texte stehen wörtlich fest — der Katalog darf hier nicht abweichen.
const EN_SOLL = { minOrte: 'select at least one location', sperre: 'select a location first', minErforderlich: 'min. 1 required', einOrt: '1 location' };
// AC-2: „nirgends steht mehr ‚2 Orte‘“ (auch nicht ausgeschrieben).
const ZWEI_ORTE = SPRACHE === 'en' ? /\b(2|two) locations\b/i : /\b(2|zwei) Orte\b/i;

const LAUF = Date.now().toString(36);
const MARKER = `E2E-GZ-3587-${LAUF}-`;

let api: APIRequestContext;
let sitzung: Cookie[] = [];
let spracheVorher: Sprache | null = null;
let ort: { id: string; name: string } = { id: '', name: '' };
const angelegt = new Set<string>();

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

	// Eigener Wegwerf-Ort (eindeutiger Name, Auswahl am Computer über den Namen); vor dem Aufruf von /compare/new
	// angelegt, weil der SSR-Loader die Orte-Bibliothek nur beim Seitenaufruf lädt.
	const res = await api.post('/api/locations', {
		data: { name: `${MARKER}Ort-${info.project.name}`, lat: 47.2692, lon: 11.4041 }
	});
	expect(res.ok(), `Wegwerf-Ort anlegen HTTP ${res.status()}`).toBeTruthy();
	const neu = (await res.json()) as { id: string; name: string };
	ort = { id: neu.id, name: neu.name };

	sitzung = (await api.storageState()).cookies as Cookie[];
});

test.beforeEach(async ({ page }) => {
	await page.context().addCookies(sitzung);
});

async function loesche(id: string): Promise<void> {
	const res = await api.delete(`/api/compare/presets/${id}`);
	if (!res.ok() && res.status() !== 404) console.error(`[3587-cleanup] DELETE /api/compare/presets/${id} -> HTTP ${res.status()}`);
	angelegt.delete(id);
}

test.afterEach(async () => {
	for (const id of [...angelegt]) await loesche(id);
});

async function loescheOrt(id: string): Promise<void> {
	const res = await api.delete(`/api/locations/${id}`);
	if (!res.ok() && res.status() !== 404) console.error(`[3587-cleanup] DELETE /api/locations/${id} -> HTTP ${res.status()}`);
}

test.afterAll(async () => {
	if (!api) return;
	try {
		// Sicherheitsnetz: nur Abos dieses Laufs (Marker mit Laufkennung), nie fremde Daten.
		try {
			const liste = (await (await api.get('/api/compare/presets')).json().catch(() => [])) as Array<{ id: string; name?: string }>;
			for (const p of Array.isArray(liste) ? liste : []) if (p.name?.startsWith(MARKER)) await loesche(p.id);
		} finally {
			// Orte erst nach den Abos: der eigene Wegwerf-Ort, dazu alle Orte mit dem Laufmarker.
			if (ort.id) await loescheOrt(ort.id);
			const orte = (await (await api.get('/api/locations')).json().catch(() => [])) as Array<{ id: string; name?: string }>;
			for (const o of Array.isArray(orte) ? orte : []) if (o.name?.startsWith(MARKER) && o.id !== ort.id) await loescheOrt(o.id);
		}
		if (spracheVorher && spracheVorher !== SPRACHE) await setzeKontosprache(api, spracheVorher);
		await api.post('/api/auth/logout').catch(() => {});
	} finally {
		await api.dispose();
	}
});

// ── Werkzeuge ────────────────────────────────────────────────────────────────

const sichtbar = (page: Page, testid: string) => page.locator(`[data-testid="${testid}"]:visible`).first();

async function editorOeffnen(page: Page, mobil: boolean, name: string): Promise<void> {
	await page.goto('/compare/new');
	await expect(page.getByTestId('compare-editor')).toBeVisible({ timeout: 20_000 });
	await sichtbar(page, mobil ? 'compare-editor-name-mobile' : 'compare-editor-name').fill(name);
	if (mobil) await sichtbar(page, 'cm-mobile-tab-orte').click();
	else await sichtbar(page, 'compare-editor-continue-orte').click();
	await expect(sichtbar(page, 'compare-wizard-step-2')).toBeVisible({ timeout: 15_000 });
}

/** Zustand ohne Ort (AC-2, AC-3, AC-6). */
async function pruefeOhneOrt(page: Page, mobil: boolean): Promise<void> {
	const zaehler = sichtbar(page, 'compare-step2-counter');
	await expect(zaehler, 'AC-3: Zähler ohne Ort').toHaveText(mobil ? T.minKurz : T.minErforderlich);
	await expect(zaehler, 'AC-3: Zähler ohne Ort in Warnfarbe').toHaveAttribute('style', /--g-warn-deep/);

	const wetter = sichtbar(page, mobil ? 'cm-mobile-tab-wetter' : 'compare-editor-tab-wetter');
	await expect(wetter, 'AC-2: Reiter Wetter gesperrt').toHaveAttribute('data-locked', 'true');
	await expect(wetter, 'AC-2: Sperrhinweis am Reiter Wetter').toHaveAttribute('title', T.sperreWetter);
	await expect(sichtbar(page, mobil ? 'cm-mobile-tab-orte' : 'compare-editor-tab-orte'), 'AC-2: Schritt Orte offen').toHaveAttribute('data-done', 'false');

	if (mobil) {
		const weiter = sichtbar(page, 'cm-mobile-cta').getByRole('button', { name: T.nochEinOrt, exact: true });
		await expect(weiter, 'AC-2: mobiler Weiter-Knopf gesperrt').toBeDisabled();
	} else {
		await expect(sichtbar(page, 'compare-editor-continue-wetter'), 'AC-2: Weiter gesperrt').toBeDisabled();
		await expect(page.locator('.cm-desktop').getByText(T.minOrte, { exact: true }), 'AC-2: Hinweis am Weiter').toBeVisible();
	}
	const editorText = await page.getByTestId('compare-editor').innerText();
	expect(editorText, 'AC-2: nirgends „2 Orte“').not.toMatch(ZWEI_ORTE);
}

async function ortWaehlen(page: Page, mobil: boolean): Promise<void> {
	if (mobil) {
		await sichtbar(page, 'compare-step2-mobile-library-btn').click();
		await page.getByTestId(`compare-step2-mobile-lib-check-${ort.id}`).click();
		await sichtbar(page, 'sheet-close').click();
	} else {
		const bibliothek = sichtbar(page, 'compare-step2-library');
		await expect(bibliothek).toBeVisible({ timeout: 10_000 });
		await bibliothek.getByText(ort.name, { exact: true }).click();
	}
	await expect(sichtbar(page, `compare-step2-picked-item-${ort.id}`), 'genau der Wegwerf-Ort ist gewählt').toBeVisible();
	await expect(page.locator('[data-testid^="compare-step2-picked-item-"]:visible'), 'genau ein Ort gewählt').toHaveCount(1);
}

/** Zustand mit genau einem Ort (AC-1, AC-3). */
async function pruefeEinOrt(page: Page, mobil: boolean): Promise<void> {
	const zaehler = sichtbar(page, 'compare-step2-counter');
	await expect(zaehler, 'AC-3: Zähler mit einem Ort').toHaveText(T.passt);
	await expect(zaehler, 'AC-3: keine Warnfarbe').not.toHaveAttribute('style', /--g-warn-deep/);

	const wetter = sichtbar(page, mobil ? 'cm-mobile-tab-wetter' : 'compare-editor-tab-wetter');
	await expect(wetter, 'AC-1: Reiter Wetter frei').toHaveAttribute('data-locked', 'false');
	await expect(wetter, 'AC-1: kein Sperrhinweis').not.toHaveAttribute('title', /.+/);
	await expect(sichtbar(page, mobil ? 'cm-mobile-tab-orte' : 'compare-editor-tab-orte'), 'AC-1: Schritt Orte erledigt').toHaveAttribute('data-done', 'true');

	if (mobil) {
		const weiter = sichtbar(page, 'cm-mobile-cta').getByRole('button', { name: T.wetterWeiter, exact: true });
		await expect(weiter, 'AC-1: mobiler Weiter-Knopf aktiv').toBeEnabled();
	} else {
		await expect(sichtbar(page, 'compare-editor-continue-wetter'), 'AC-1: Weiter aktiv').toBeEnabled();
		await expect(page.locator('.cm-desktop').getByText(T.minOrte, { exact: true }), 'AC-2: Hinweis weg').toHaveCount(0);
	}
	const editorText = await page.getByTestId('compare-editor').innerText();
	expect(editorText, 'AC-2: nirgends „2 Orte“').not.toMatch(ZWEI_ORTE);
}

// ── Tests ────────────────────────────────────────────────────────────────────

test('AC-6: englische Soll-Texte stehen so im Katalog', async () => {
	test.skip(SPRACHE !== 'en', 'nur im EN-Lauf');
	expect(T.minOrte).toBe(EN_SOLL.minOrte);
	expect(text('vergleich.anlegen.sperre_wetter')).toBe(EN_SOLL.sperre);
	expect(T.minErforderlich).toBe(EN_SOLL.minErforderlich);
	expect(T.einOrt).toBe(EN_SOLL.einOrt);
});

test('AC-1 bis AC-6: Orte-Abo mit genau einem Ort anlegen', async ({ page }, info) => {
	const mobil = info.project.name === 'handy';
	const name = `${MARKER}${info.project.name}`;
	expect(ort.id, 'Vorbedingung: Wegwerf-Ort angelegt').not.toBe('');

	await editorOeffnen(page, mobil, name);
	await expect(page.locator('html'), `Oberfläche in der Laufsprache ${SPRACHE}`).toHaveAttribute('lang', SPRACHE);

	// AC-2/AC-3/AC-6: ohne Ort gesperrt, neue Texte
	await pruefeOhneOrt(page, mobil);

	// AC-1/AC-3: genau ein Ort → frei, „passt“
	await ortWaehlen(page, mobil);
	await pruefeEinOrt(page, mobil);

	// AC-4: „Mit Standardwerten anlegen“ ist möglich und legt das Abo mit genau einem Ort an
	const knopf = sichtbar(page, mobil ? 'cm-mobile-standardwerte' : 'compare-editor-standardwerte');
	await expect(knopf, 'AC-4: „Mit Standardwerten anlegen“ frei').toBeEnabled({ timeout: 15_000 });
	const anlage = page.waitForResponse(
		(r) => r.request().method() === 'POST' && new URL(r.url()).pathname === '/api/compare/presets',
		{ timeout: 30_000 }
	);
	await knopf.click();
	const antwort = await anlage;
	expect(antwort.ok(), `AC-4: Anlage HTTP ${antwort.status()}`).toBeTruthy();
	const neu = (await antwort.json()) as { id?: string; location_ids?: string[] };
	expect(neu.id, 'AC-4: Anlage liefert eine ID').toBeTruthy();
	angelegt.add(neu.id!);
	const rumpf = antwort.request().postDataJSON() as { location_ids?: string[] };
	expect(rumpf.location_ids, 'AC-4: Anfrage enthält genau den einen Ort').toEqual([ort.id]);

	const gespeichert = (await (await api.get(`/api/compare/presets/${neu.id}`)).json()) as { name?: string; location_ids?: string[] };
	expect(gespeichert.name, 'AC-4: eigenes Abo').toBe(name);
	expect(gespeichert.location_ids, 'AC-4: gespeichertes Abo hat genau einen Ort').toEqual([ort.id]);

	// AC-5: Status-Zeile im Hub zeigt „1 Ort“ / „1 location“ (nicht „1 Orte“)
	await page.waitForURL(new RegExp(`/compare/${escape(neu.id!)}(?:[?#]|$)`), { timeout: 20_000 });
	const meta = sichtbar(page, 'hub-kopf-meta');
	await expect(meta, 'AC-5: Einzahl in der Status-Zeile').toHaveText(new RegExp(`^${escape(T.einOrt)}(?: ·|$)`), { timeout: 20_000 });
});
