// Abnahme — Issue #3009: Einstellungen-neu, Ganzseitenbilder aller Hub-Reiter gegen das Mockup Fassung 4.
// Spec: docs/specs/modules/feat_3009_abnahme_ganzseite.md — AC-2 (24 Mockup-Bilder), AC-3 (48 Staging-Bilder mit
// aktivem Reiter und Hub-Kopf-Titel), AC-4 (Ein-Ort-Texte), AC-5 (Aufräumen, Sprache DE, Zweitkonto sieht nichts).
// Vorbild: e2e/wsw-abnahme-3037.staging.spec.ts (Login einmal je Konto, Cookies geteilt — sonst HTTP 429).
//
// Prüfkonto: pruefkontoZugang() (GZ_PRUEFKONTO_* vor GZ_AUTH_*); Trip/Orte = seedIds(); ein Ort = Wegwerf-Abo
// mit Präfix „ABN-3009-“. Zweitkonto: zweitkontoZugang() (GZ_ZWEITKONTO_*, sonst GZ_AUTH_*, nie das Prüfkonto).
// Bilder nach $BILD_DIR (Default docs/artifacts/abnahme-3009-strict/bilder):
//   mockup-<ctx><reiter>-de-<breite>.png und staging-<ctx><reiter>-<lang>-<breite>.png — Kontext und Reiter
//   stehen zusammen im ctx-Feld von scripts/soll_ist_bild.py ([a-z0-9]+), das Gegenbild wird so ohne Änderung gefunden.
//
// Nur in /e2e-verify gegen Staging, nie gegen Produktion, nicht in der CI-Positivliste.
//   cd frontend && npx playwright test --config playwright.3009-abnahme.staging.config.ts

import { test, expect, request as pwRequest, type APIRequestContext, type Page, type TestInfo } from '@playwright/test';
import { existsSync, mkdirSync, readFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { ganzseite } from './ganzseitenaufnahme';
import { openHub } from './helpers';
import { seedAbo, stand, type Abo, type HubKind, type Json } from './was-steht-wo.helpers';
import { pruefkontoZugang, seedIds, zweitkontoZugang } from './pruefkontoZugang.ts';

const HIER = path.dirname(fileURLToPath(import.meta.url));
const MOCKUP = 'file://' + path.resolve(HIER, '..', '..', 'docs', 'context', 'einstellungen_neu', 'seiten', 'mockup-hub-fassung4.html');
const ARTEFAKTE = path.resolve(HIER, '..', '..', 'docs', 'artifacts', 'abnahme-3009-strict', 'bilder');
const PRAEFIX = 'ABN-3009-';

type Lang = 'de' | 'en';
type Ctx = 'trip' | 'orte' | 'ort1';
const SPRACHEN: Lang[] = ['de', 'en'];
const VIEWPORTS = [
	{ width: 1280, height: 900 },
	{ width: 390, height: 844 }
] as const;
const KONTEXTE: Ctx[] = ['trip', 'orte', 'ort1'];
const KIND: Record<Ctx, HubKind> = { trip: 'route', orte: 'vergleich', ort1: 'vergleich' };
const REITER: Record<Ctx, string[]> = {
	trip: ['uebersicht', 'etappen', 'wetter', 'zustellung'],
	orte: ['uebersicht', 'orte', 'wetter', 'zustellung'],
	ort1: ['uebersicht', 'orte', 'wetter', 'zustellung']
};
/** Orte-Metriken wie im Mockup (wie #3037). */
const ORTE_METRIKEN = ['temp_max_c', 'temp_min_c', 'wind_max_kmh', 'gust_max_kmh', 'precip_sum_mm', 'sunny_hours_h', 'cloud_avg_pct', 'humidity_avg_pct'];
/** AC-4: Mehrzahl-Formulierungen, die bei genau einem Ort nicht erscheinen dürfen (Liste aus #3037). */
const VERBOTEN_EIN_ORT = ['alle Orte', '1 Orte', 'all locations', '1 locations', 'deine Orte', 'your locations'];
/** Titel im Mockup-Kopf (#head) je Kontext (mockup-hub-fassung4.html, const CTX). */
const MOCKUP_TITEL: Record<Ctx, string> = { trip: 'GR221 Mallorca', orte: 'Münsterland', ort1: 'Tecklenburg' };

test.describe.configure({ mode: 'serial' });

// ── Werkzeuge ────────────────────────────────────────────────────────────────

function bildOrdner(): string {
	const d = process.env.BILD_DIR ?? ARTEFAKTE;
	mkdirSync(d, { recursive: true });
	return d;
}

function alsListe(x: unknown): Json[] {
	return Array.isArray(x) ? x : [];
}

type Cookies = Awaited<ReturnType<APIRequestContext['storageState']>>['cookies'];

/** Eigener API-Zugang (Basic-Auth und Staging-Adresse aus der Konfiguration), optional mit vorhandenen Cookies. */
function neuerZugang(info: TestInfo, cookies?: Cookies): Promise<APIRequestContext> {
	const use = info.project.use;
	return pwRequest.newContext({
		baseURL: use.baseURL,
		httpCredentials: use.httpCredentials,
		ignoreHTTPSErrors: true,
		...(cookies ? { storageState: { cookies, origins: [] } } : {})
	});
}

/** Meldet ein Konto genau einmal per /api/auth/login an und liefert seine Cookies. */
async function einmalAnmelden(info: TestInfo, user: string, pass: string, wer: string): Promise<Cookies> {
	const api = await neuerZugang(info);
	try {
		const r = await api.post('/api/auth/login', { data: { username: user, password: pass } });
		if (!r.ok()) throw new Error(`#3009: ${wer} — Login fehlgeschlagen, HTTP ${r.status()}`);
		return (await api.storageState()).cookies;
	} finally {
		await api.dispose();
	}
}

let pruefkontoCookies: Cookies | null = null;
let zweitkontoCookies: Cookies | null = null;
let seed: { route: string; vergleich: string } | null = null;

async function sprache(api: APIRequestContext, lang: Lang): Promise<void> {
	const res = await api.put('/api/auth/profile', { data: { language: lang } });
	expect(res.ok(), `Sprache ${lang}: HTTP ${res.status()}`).toBeTruthy();
}

/** Vor dem Anlegen: freie Quota für einen Vergleich und einen Ort, sonst klarer Abbruch. */
async function pruefeQuota(api: APIRequestContext): Promise<void> {
	const profil = await api.get('/api/auth/profile');
	expect(profil.ok(), `Profil: HTTP ${profil.status()}`).toBeTruthy();
	const q = ((await profil.json()) as Json)?.quota;
	if (!q) return;
	if (typeof q.compare_presets === 'number') {
		const aktiv = alsListe(await (await api.get('/api/compare/presets')).json()).filter((p) => !p.archived_at).length;
		if (aktiv >= q.compare_presets) throw new Error(`#3009: Quota erschöpft — ${aktiv}/${q.compare_presets} Vergleiche im Prüfkonto, Wegwerf-Abo nicht anlegbar`);
	}
	if (typeof q.locations === 'number') {
		const orte = alsListe(await (await api.get('/api/locations')).json()).length;
		if (orte >= q.locations) throw new Error(`#3009: Quota erschöpft — ${orte}/${q.locations} Orte im Prüfkonto, Wegwerf-Ort nicht anlegbar`);
	}
}

async function wegwerfAbo(api: APIRequestContext): Promise<Abo> {
	await pruefeQuota(api);
	try {
		return await seedAbo(api, 'vergleich', { orte: 1, metriken: ORTE_METRIKEN, oben: { name: `${PRAEFIX}${Date.now()}` } });
	} catch (e) {
		const text = String(e);
		if (/HTTP (409|403)/.test(text)) throw new Error(`#3009: Wegwerf-Abo abgelehnt (Quota/Rechte) — ${text}`);
		throw e;
	}
}

/** Entfernt alle Vergleiche mit Präfix und deren Test-Orte (Namen `E2E-GZ-` oder `WSW-Helfer-` aus seedAbo), nur Orte aus location_ids eines Präfix-Vergleichs. Liefert Restbefunde. */
async function raeumePraefixAuf(api: APIRequestContext): Promise<string[]> {
	const befunde: string[] = [];
	const presets = await api.get('/api/compare/presets');
	if (!presets.ok()) return [`GET /api/compare/presets: HTTP ${presets.status()}`];
	const orte = alsListe(await (await api.get('/api/locations')).json().catch(() => []));
	const testOrt = new Set(orte.filter((o) => /^(E2E-GZ-|WSW-Helfer-)/.test(String(o.name ?? ''))).map((o) => String(o.id)));
	for (const p of alsListe(await presets.json()).filter((x) => String(x.name ?? '').startsWith(PRAEFIX))) {
		const d = await api.delete(`/api/compare/presets/${p.id}`);
		if (!d.ok() && d.status() !== 404) befunde.push(`DELETE Vergleich ${p.id}: HTTP ${d.status()}`);
		for (const o of alsListe(p.location_ids).map(String).filter((id) => testOrt.has(id))) {
			const r = await api.delete(`/api/locations/${o}`);
			if (!r.ok() && r.status() !== 404) befunde.push(`DELETE Ort ${o}: HTTP ${r.status()}`);
		}
	}
	return befunde;
}

/** AC-5: das Zweitkonto sieht das Wegwerf-Abo nicht (Zweitkonto Pflicht, kein stiller Skip). */
async function zweitkontoSiehtNichts(info: TestInfo, aboId: string | null): Promise<void> {
	const { user, pass } = zweitkontoZugang();
	zweitkontoCookies ??= await einmalAnmelden(info, user, pass, 'Zweitkonto');
	const api = await neuerZugang(info, zweitkontoCookies);
	try {
		const r = await api.get('/api/compare/presets');
		expect(r.ok(), `Zweitkonto GET Vergleiche: HTTP ${r.status()}`).toBeTruthy();
		const fremd = alsListe(await r.json()).filter((p) => p.id === aboId || String(p.name ?? '').startsWith(PRAEFIX));
		expect(fremd.map((p) => p.id), 'AC-5: Zweitkonto sieht das Wegwerf-Abo').toEqual([]);
	} finally {
		await api.dispose();
	}
}

/** AC-3: Reiter öffnen, aktiven Reiter (aria-current) und Hub-Kopf-Titel belegen, Ganzseitenbild aufnehmen. */
async function stagingAufnahme(page: Page, ctx: Ctx, id: string, titel: string, reiter: string, lang: Lang, breite: number): Promise<void> {
	const kind = KIND[ctx];
	const wo = `AC-3 ${ctx}/${reiter} ${lang} ${breite}`;
	await openHub(page, kind, id, { tab: reiter });
	const prefix = kind === 'route' ? 'trip-detail-tab' : 'compare-detail-tab';
	await expect(page.locator(`[data-testid="${prefix}-${reiter}"]:visible`).first(), `${wo}: Reiter nicht aktiv`).toHaveAttribute('aria-current', 'page');
	const h1 = page.locator('.hub-kopf[data-seite="hub"]:visible h1').first();
	await expect(h1, `${wo}: Hub-Kopf-Titel`).toContainText(titel);
	const masse = await ganzseite(page, path.join(bildOrdner(), `staging-${ctx}${reiter}-${lang}-${breite}.png`));
	expect(masse.breite, `${wo}: Bildbreite`).toBe(breite);
}

/** Name des einzigen Orts im Wegwerf-Abo (Fertig-Signal für AC-4: die Orte sind aufgelöst). */
async function einzigerOrtName(api: APIRequestContext, id: string): Promise<string> {
	const ids = alsListe((await stand(api, 'vergleich', id))?.location_ids).map(String);
	expect(ids.length, `AC-4: Wegwerf-Abo ${id} hat nicht genau einen Ort`).toBe(1);
	const r = await api.get('/api/locations');
	expect(r.ok(), `GET /api/locations: HTTP ${r.status()}`).toBeTruthy();
	const name = String(alsListe(await r.json()).find((o) => String(o.id) === ids[0])?.name ?? '');
	expect(name, `AC-4: Ort ${ids[0]} ohne Namen`).not.toBe('');
	return name;
}

/** Wetter-Karte der Übersicht mit Zahl (Vorlagen und Katalog geladen, nicht „—"), Desktop lang und Handy kurz. */
const WETTER_KARTE_GELADEN: Record<Lang, RegExp> = { de: /\d+ Metriken? im Briefing/, en: /\d+ metrics? in the briefing/ };

/** AC-4: Bereichsname im Eyebrow des Hub-Kopfs „Orte“/„Locations“; kein sichtbarer Mehrzahl-Text auf der Seite.
 *  Gemessen wird erst, wenn die Übersicht fertig ist: Orte-Karte zeigt den aufgelösten Ortsnamen und die
 *  Wetter-Karte ihre Zahl — sonst stünde während des Ladens noch der Text für 0 Orte da (falsch rot). */
async function einOrtTexte(page: Page, reiter: string, lang: Lang, ortName: string): Promise<void> {
	if (reiter === 'uebersicht' || reiter === 'orte') {
		await expect(page.getByText(ortName, { exact: false }).locator('visible=true').first(), `AC-4 ${reiter} ${lang}: Ort „${ortName}" nicht aufgelöst`).toBeVisible({ timeout: 20_000 });
	}
	if (reiter === 'uebersicht') {
		await expect(page.getByText(WETTER_KARTE_GELADEN[lang]).locator('visible=true').first(), `AC-4 ${reiter} ${lang}: Wetter-Karte nicht geladen`).toBeVisible({ timeout: 20_000 });
	}
	const eyebrow = page.locator('[data-testid="hub-kopf-eyebrow"]:visible').first();
	await expect(eyebrow, `AC-4 ${reiter} ${lang}: Eyebrow des Hub-Kopfs fehlt`).toBeVisible();
	// textContent statt innerText: der Eyebrow steht per CSS in Großbuchstaben.
	const bereich = ((await eyebrow.textContent()) ?? '').split(' · ')[0].trim();
	expect(bereich, `AC-4 ${reiter} ${lang}: Bereichsname im Hub-Kopf`).toBe(lang === 'de' ? 'Orte' : 'Locations');
	const klein = (await page.locator('body').innerText()).toLowerCase();
	// soft: alle Reiter, Sprachen und Breiten werden trotzdem aufgenommen, jeder Befund steht im Bericht.
	expect.soft(VERBOTEN_EIN_ORT.filter((v) => klein.includes(v.toLowerCase())), `AC-4 ${reiter} ${lang}: Mehrzahl-Formulierung bei einem Ort`).toEqual([]);
}

/** Klickt einen Mockup-Knopf per DOM (die Rahmenknöpfe liegen am Handy teils außerhalb des Fensters). */
async function mockupKlick(m: Page, selektor: string): Promise<void> {
	const ok = await m.evaluate((s) => {
		const knopf = document.querySelector<HTMLElement>(s);
		knopf?.click();
		return !!knopf;
	}, selektor);
	expect(ok, `AC-2 Mockup: Knopf ${selektor} fehlt`).toBeTruthy();
}

/** AC-2: Kontext und Reiter im Mockup wählen, beide als aktiv belegen, Ganzseitenbild aufnehmen. */
async function mockupAufnahme(m: Page, ctx: Ctx, reiter: string, breite: number): Promise<void> {
	const tab = `#tabs [data-tab="${reiter}"]`;
	await mockupKlick(m, tab);
	await expect(m.locator(`[data-ctx="${ctx}"]`), `AC-2 Mockup ${ctx}: Kontextknopf nicht aktiv`).toHaveClass(/(^|\s)on(\s|$)/);
	await expect(m.locator('#head'), `AC-2 Mockup ${ctx}: Kopf zeigt anderen Kontext`).toContainText(MOCKUP_TITEL[ctx]);
	await expect(m.locator(tab), `AC-2 Mockup ${ctx}/${reiter}: Reiter nicht aktiv`).toHaveClass(/(^|\s)on(\s|$)/);
	await expect(m.locator(tab)).toHaveAttribute('aria-current', 'page');
	const masse = await ganzseite(m, path.join(bildOrdner(), `mockup-${ctx}${reiter}-de-${breite}.png`));
	expect(masse.breite, `AC-2 Mockup ${ctx}/${reiter}: Bildbreite`).toBe(breite);
}

// ── Vorbedingungen, Login, Aufräumen ────────────────────────────────────────

test.beforeAll(async ({}, info) => {
	const konto = pruefkontoZugang();
	pruefkontoCookies ??= await einmalAnmelden(info, konto.user, konto.pass, 'Prüfkonto');
	const api = await neuerZugang(info, pruefkontoCookies);
	try {
		// Reste eines abgebrochenen Vorlaufs wegräumen, bevor pruefeQuota greift
		for (const b of await raeumePraefixAuf(api)) console.error(`#3009 Vor-Aufräumen: ${b}`);
		seed = await seedIds(api);
	} finally {
		await api.dispose();
	}
});

test.beforeEach(async ({ context }) => {
	if (!pruefkontoCookies) throw new Error('#3009: Prüfkonto nicht angemeldet (beforeAll)');
	await context.addCookies(pruefkontoCookies);
});

test.afterAll(async ({}, info) => {
	if (!pruefkontoCookies) return;
	const api = await neuerZugang(info, pruefkontoCookies);
	try {
		for (const b of await raeumePraefixAuf(api)) console.error(`#3009 Aufräumen: ${b}`);
		const r = await api.put('/api/auth/profile', { data: { language: 'de' } });
		if (!r.ok()) console.error(`#3009 Aufräumen: Sprache DE nicht gesetzt, HTTP ${r.status()}`);
	} finally {
		await api.dispose();
	}
});

// ── AC-2: Mockup-Bilder (nur Deutsch) ───────────────────────────────────────

test('#3009 AC-2: Mockup Fassung 4 — trip/orte/ort1 × vier Reiter × 1280/390', async ({ browser }) => {
	for (const vp of VIEWPORTS) {
		const m = await browser.newPage({ viewport: vp });
		try {
			await m.goto(MOCKUP);
			for (const ctx of KONTEXTE) {
				await mockupKlick(m, `[data-ctx="${ctx}"]`);
				for (const reiter of REITER[ctx]) await mockupAufnahme(m, ctx, reiter, vp.width);
			}
		} finally {
			await m.close();
		}
	}
});

// ── AC-3/AC-4: Staging je Kontext × Reiter × DE/EN × 1280/390 ──────────────

for (const ctx of KONTEXTE) {
	test(`#3009 AC-3 Staging ${ctx}: vier Reiter × DE/EN × 1280/390${ctx === 'ort1' ? ' (AC-4, AC-5)' : ''}`, async ({ page }, info) => {
		const api = page.request;
		let abo: Abo | null = null;
		try {
			if (ctx === 'ort1') {
				zweitkontoZugang(); // fehlt das Zweitkonto, klar scheitern, bevor ein Wegwerf-Abo entsteht
				abo = await wegwerfAbo(api);
				await zweitkontoSiehtNichts(info, abo.id);
			}
			if (!abo && !seed) throw new Error(`#3009: Seed-IDs nicht bestimmt (beforeAll) — Kontext ${ctx} nicht prüfbar`);
			const id = abo?.id ?? (ctx === 'trip' ? seed!.route : seed!.vergleich);
			const titel = String((await stand(api, KIND[ctx], id))?.name ?? '');
			expect(titel, `#3009: ${ctx} — Abo ${id} ohne Namen`).not.toBe('');
			const ortName = abo ? await einzigerOrtName(api, abo.id) : '';
			for (const lang of SPRACHEN) {
				await sprache(api, lang);
				for (const vp of VIEWPORTS) {
					await page.setViewportSize(vp);
					for (const reiter of REITER[ctx]) {
						await stagingAufnahme(page, ctx, id, titel, reiter, lang, vp.width);
						if (ctx === 'ort1') await einOrtTexte(page, reiter, lang, ortName);
					}
				}
			}
			if (abo) await zweitkontoSiehtNichts(info, abo.id);
		} finally {
			await abo?.aufraeumen();
			await sprache(api, 'de');
		}
	});
}

// ── AC-2/AC-3: Vollständigkeit der Bilder ───────────────────────────────────

test('#3009 AC-2/AC-3: 24 Mockup- und 48 Staging-Bilder, Bildbreite = Fensterbreite', async () => {
	const fehlt: string[] = [];
	let mockups = 0;
	let staging = 0;
	for (const ctx of KONTEXTE) for (const reiter of REITER[ctx]) for (const vp of VIEWPORTS) {
		const namen = [`mockup-${ctx}${reiter}-de-${vp.width}.png`, ...SPRACHEN.map((l) => `staging-${ctx}${reiter}-${l}-${vp.width}.png`)];
		for (const name of namen) {
			const datei = path.join(bildOrdner(), name);
			// PNG-Breite aus dem IHDR-Kopf (Bytes 16–19).
			if (!existsSync(datei) || readFileSync(datei).readUInt32BE(16) !== vp.width) { fehlt.push(name); continue; }
			if (name.startsWith('mockup-')) mockups++;
			else staging++;
		}
	}
	expect(fehlt, 'AC-2/AC-3: fehlende oder falsch breite Bilder').toEqual([]);
	expect([mockups, staging], 'AC-2/AC-3: Anzahl Mockup-/Staging-Bilder').toEqual([24, 48]);
});

// ── AC-5: Wegwerf-Abo entfernt, Sprache DE, Zweitkonto ohne Abo ─────────────

test('#3009 AC-5: kein Wegwerf-Abo mehr, Prüfkonto-Sprache DE, Zweitkonto sieht nichts', async ({ page }, info) => {
	const api = page.request;
	expect(await raeumePraefixAuf(api), 'AC-5: Aufräumen').toEqual([]);
	await sprache(api, 'de');
	const profil = await api.get('/api/auth/profile');
	expect(profil.ok(), `Profil: HTTP ${profil.status()}`).toBeTruthy();
	expect(((await profil.json()) as Json)?.language, 'AC-5: Prüfkonto-Sprache').toBe('de');
	const rest = alsListe(await (await api.get('/api/compare/presets')).json()).filter((p) => String(p.name ?? '').startsWith(PRAEFIX));
	expect(rest.map((p) => p.id), 'AC-5: Wegwerf-Abo noch vorhanden').toEqual([]);
	await zweitkontoSiehtNichts(info, null);
});
