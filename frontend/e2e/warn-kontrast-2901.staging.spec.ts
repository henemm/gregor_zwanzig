// Staging-Abnahme Issue #2901 — Kontrast von Warn-Pill, Toast und AvatarStack auf /_design-system
// (Spec docs/specs/fast/fix-2901-hell-warn-kontrast.md, AC-1 bis AC-4), hell und dunkel.
//
// Läuft NICHT im PR-CI, sondern nur in /e2e-verify gegen Staging:
//   ssh henemm-pruefen spec-run playwright.2901-warn-kontrast.staging.config.ts e2e/warn-kontrast-2901.staging.spec.ts [--lang en]
//
// Gemessen wird am gerenderten DOM (messeKontrast aus helpers.ts, rechnet Deckkraft und Schichten ein).
// Die Seite zeigt nur einen Toast kind="success". Für die übrigen kinds wird die Farbzuordnung aus dem
// AUSGELIEFERTEN JavaScript gelesen und auf genau dieses Element gelegt; ist sie dort nicht zu finden, ist der
// Lauf rot. Konto: Prüfkonto (nur Login). REIN LESEND, die Kontosprache bleibt, wie sie ist: die gemessenen
// Texte stehen fest auf der Seite und sind in beiden Sprachen gleich.

import { test, expect, request as pwRequest, type Cookie, type Locator, type Page } from '@playwright/test';
import { assertNotProdBaseURL } from './prodUrlGuard';
import { pruefkontoZugang } from './pruefkontoZugang.ts';
import { laufSprache } from './kontosprache';
import { messeKontrast, kontrastVerstoesse, kontrastBericht, kontrastVerhaeltnis } from './helpers';

const SEITE = '/_design-system';
const MIN = 4.5;
const SPRACHE = laufSprache(process.env);
const MODI = ['hell', 'dunkel'] as const;
type Modus = (typeof MODI)[number];

const KINDS = ['info', 'success', 'warn', 'error'] as const;
type Kind = (typeof KINDS)[number];
type ToastFarben = Record<Kind, { bg: string; fg: string }>;
const TOAST_TEXTE = { hinweis: '06:01 UTC', schrift: 'Briefing gesendet', knopf: 'OK' };

let sitzung: Cookie[] = [];

test.beforeAll(async ({}, info) => {
	const use = info.project.use;
	const base = (use.baseURL as string | undefined) ?? 'https://staging.gregor20.henemm.com';
	assertNotProdBaseURL(base);
	const { user, pass } = pruefkontoZugang();
	const api = await pwRequest.newContext({ baseURL: base, httpCredentials: use.httpCredentials, ignoreHTTPSErrors: true });
	const login = await api.post('/api/auth/login', { data: { username: user, password: pass } });
	expect(login.ok(), `Login Prüfkonto HTTP ${login.status()}`).toBeTruthy();
	sitzung = (await api.storageState()).cookies as Cookie[];
	// Eine Umleitung auf /login antwortet auch mit 200: erst das Sitzungs-Cookie belegt die Anmeldung.
	expect(sitzung.map((c) => c.name), 'Login ohne Sitzungs-Cookie').toContain('gz_session');
	await api.dispose();
});

/** Öffnet die Seite im Modus, belegt den Modus am DOM und liefert alle geladenen Skripte. */
async function oeffne(page: Page, modus: Modus): Promise<string[]> {
	await page.context().addCookies(sitzung);
	await page.addInitScript((dunkel) => {
		if (dunkel) localStorage.setItem('gz-dark', '1');
		else localStorage.removeItem('gz-dark');
	}, modus === 'dunkel');
	const skripte: Promise<string>[] = [];
	page.on('response', (r) => {
		// Nicht lesbare Antworten zählen als leer: fehlt dadurch die Toast-Zuordnung, wird der Lauf rot.
		if (r.ok() && /\.js(\?|$)/.test(r.url())) skripte.push(r.text().catch(() => ''));
	});
	await page.goto(SEITE);
	await page.waitForLoadState('networkidle');
	expect(new URL(page.url()).pathname, 'nicht auf der Design-Seite gelandet').toBe(SEITE);

	const zustand = await page.evaluate(() => ({
		thema: document.documentElement.getAttribute('data-theme'),
		grund: getComputedStyle(document.body).backgroundColor
	}));
	const gegenWeiss = kontrastVerhaeltnis(zustand.grund, 'rgb(255, 255, 255)');
	if (modus === 'dunkel') {
		expect(zustand.thema, 'data-theme').toBe('dark');
		expect(gegenWeiss, `Seitengrund ${zustand.grund} ist nicht dunkel`).toBeGreaterThan(10);
	} else {
		expect(zustand.thema, 'data-theme').not.toBe('dark');
		expect(gegenWeiss, `Seitengrund ${zustand.grund} ist nicht hell`).toBeLessThan(1.5);
	}
	return Promise.all(skripte);
}

/** Misst `ziel`; jeder erwartete Text muss gemessen sein, ohne Ausnahme und >= 4,5:1. */
async function pruefe(name: string, ziel: Locator, erwartet: string[]) {
	await expect(ziel, `${name}: genau ein Element auf ${SEITE}`).toHaveCount(1);
	const befunde = await messeKontrast(ziel);
	const werte = befunde.map((b) => `${b.text} ${b.verhaeltnis}:1 (${b.farbe} auf ${b.hintergrund})`);
	console.log(`#2901 [${SPRACHE}] ${name}: ${werte.join(' | ') || 'NICHTS GEMESSEN'}`);
	expect(befunde.map((b) => b.text).sort(), `${name}: gemessene Texte`).toEqual([...erwartet].sort());
	expect(kontrastBericht(name, kontrastVerstoesse(befunde)), name).toEqual([]);
	for (const b of befunde) {
		expect(b.ausnahme, `${name} „${b.text}“: darf keine Ausnahme sein`).toBeNull();
		expect(b.verhaeltnis, `${name} „${b.text}“`).toBeGreaterThanOrEqual(MIN);
	}
	return befunde;
}

/**
 * Toast-Farbzuordnung aus dem ausgelieferten Skript: ein Objekt mit genau den vier kinds, je { bg, fg }.
 * Unabhängig von Bezeichnern, Reihenfolge, Leerraum und Art der Anführungszeichen (Minifizierung).
 */
function toastFarbenAus(skripte: string[]): ToastFarben {
	const wert = '(?:"[^"]*"|\'[^\']*\'|`[^`]*`)';
	const eintrag = `["']?(?:${KINDS.join('|')})["']?\\s*:\\s*\\{\\s*(?:bg|fg)\\s*:\\s*${wert}\\s*,\\s*(?:bg|fg)\\s*:\\s*${wert}\\s*,?\\s*\\}`;
	const objekt = new RegExp(`\\{\\s*${eintrag}(?:\\s*,\\s*${eintrag}){3}\\s*,?\\s*\\}`, 'g');
	const funde = new Map<string, ToastFarben>();
	for (const treffer of skripte.flatMap((s) => s.match(objekt) ?? [])) {
		const farben: Partial<ToastFarben> = {};
		for (const [, kind, innen] of treffer.matchAll(/(info|success|warn|error)["']?\s*:\s*\{([^}]*)\}/g)) {
			const feld = (f: string) => innen.match(new RegExp(`\\b${f}\\s*:\\s*["'\`]([^"'\`]+)["'\`]`))?.[1].trim() ?? '';
			farben[kind as Kind] = { bg: feld('bg'), fg: feld('fg') };
		}
		if (KINDS.every((k) => farben[k]?.bg && farben[k]?.fg)) {
			const voll = Object.fromEntries(KINDS.map((k) => [k, farben[k]])) as ToastFarben;
			funde.set(JSON.stringify(voll), voll);
		}
	}
	expect(funde.size, `Toast-Farbzuordnung in ${skripte.length} geladenen Skripten (genau eine erwartet)`).toBe(1);
	return [...funde.values()][0];
}

for (const modus of MODI) {
	test.describe(`#2901 ${modus}`, () => {
		test(`AC-1/AC-4 Warn-Pill (${modus}) >= 4,5:1`, async ({ page }) => {
			await oeffne(page, modus);
			const pille = page.getByText('Böen 35 km/h', { exact: true });
			const [wieGezeigt] = await pruefe(`Warn-Pill ${modus} (wie gezeigt)`, pille, ['Böen 35 km/h']);
			// Pill.svelte rendert tone="warn" als data-tone="warning" (volle Amberfläche). Die in #2901 geänderte
			// Regel [data-tone="warn"] (--g-warn-deep auf 12 % Amber) erreicht die Seite so nicht. Deshalb wird das
			// ausgelieferte CSS zusätzlich über das Attribut geprüft, auf beiden Gründen aus AC-1: auf --g-card
			// bestand schon der alte Ton, der Fehler lag auf --g-paper.
			for (const grund of ['--g-paper', '--g-card']) {
				await pille.evaluate((el, g) => {
					el.style.transition = 'none';
					el.setAttribute('data-tone', 'warn');
					el.parentElement!.style.background = `var(${g})`;
				}, grund);
				const [regel] = await pruefe(`Warn-Pill ${modus} (CSS-Regel data-tone=warn auf ${grund})`, pille, ['Böen 35 km/h']);
				expect(regel.hintergrund, 'Regel [data-tone="warn"] greift nicht').not.toBe(wieGezeigt.hintergrund);
			}
		});

		test(`AC-3/AC-4 AvatarStack (${modus}) >= 4,5:1`, async ({ page }) => {
			await oeffne(page, modus);
			await pruefe(`AvatarStack ${modus}`, page.locator('[data-slot="avatar-stack"]'), ['HE', 'GZ', 'TU']);
		});

		test(`AC-2/AC-4 Toast, alle kinds (${modus}) >= 4,5:1`, async ({ page }) => {
			const farben = toastFarbenAus(await oeffne(page, modus));
			expect(farben.warn.bg, 'Fläche von Toast warn im ausgelieferten Skript').toBe('var(--g-warn-deep)');

			const toast = page.locator('[role="status"][data-kind="success"]').filter({ hasText: TOAST_TEXTE.schrift });
			const texte = Object.values(TOAST_TEXTE);
			const direkt = await pruefe(`Toast success ${modus} (wie ausgeliefert)`, toast, texte);

			for (const kind of KINDS) {
				await toast.evaluate((el, { bg, fg }) => {
					const knopf = el.querySelector('button');
					if (!knopf) throw new Error('Toast ohne Knopf');
					(el as HTMLElement).style.background = bg;
					(el as HTMLElement).style.color = fg;
					knopf.style.color = fg;
				}, farben[kind]);
				const befunde = await pruefe(`Toast ${kind} ${modus}`, toast, texte);
				// Gegenprobe des Verfahrens: success aus dem Skript muss exakt dem gerenderten Toast entsprechen.
				if (kind === 'success') expect(befunde, 'success aus dem Skript = wie gerendert').toEqual(direkt);
				else expect(befunde[0].hintergrund, `${kind}: Fläche wurde nicht umgestellt`).not.toBe(direkt[0].hintergrund);
			}
		});
	});
}
