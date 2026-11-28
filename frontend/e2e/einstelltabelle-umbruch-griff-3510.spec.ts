// E2E — Issue #3510: „Was steht wo“ — Beispielwerte umbrechen an Wort- und Silbengrenzen statt mitten im Wort,
// Ziehgriff so kräftig wie im Mockup Fassung 4. Spec docs/specs/modules/fix_3510_wsw_umbruch_griffe.md (AC-1, AC-2,
// AC-3, AC-6). Mess-Ort: Vorschauseite /_design-system/einstelltabelle (Bausteine mit Beispieldaten nach Fassung 4,
// kein Netz) und das Mockup selbst (file://). Staging-Bildabgleich (AC-5): was-steht-wo-bildabgleich.staging.spec.ts.
//
//   U-1  1280 px, Orte und Trip: jede Zeilengrenze in einem Beispielwert liegt an einem Leerzeichen, nach einem
//        Bindestrich oder an einer Silbengrenze eines bekannten Worts (Silbentrennung); nie mitten in einer Silbe.
//   U-1-EN  dasselbe mit Profilsprache Englisch (<html lang="en">), englischen Katalog-Werten und einem Wort über
//        Zeilenlänge („Mixed precipitation“); Profilsprache danach zurück auf Deutsch.
//   U-2  Ein Wort ohne Trennstelle, länger als die Zelle: nichts wird abgeschnitten (kein „…“, kein Überlauf).
//   U-3  Mockup: Beispielwert (.kex) einzeilig-mit-„…“ ist aufgegeben, es gilt dieselbe Umbruchregel (Silbentrennung).
//   G-1  Griff bei Gerätepixelfaktor 1: deutlich sichtbare Pixel ≥ Mockup-⋮⋮ und höchstens ~30 % darüber.
//   U-4  390 px: Beispielwerte bleiben ausgeblendet.
//
//   cd frontend && npx playwright test e2e/einstelltabelle-umbruch-griff-3510.spec.ts --workers=1 --trace off

import { test, expect, type Page, type Locator } from '@playwright/test';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const HIER = path.dirname(fileURLToPath(import.meta.url));
const MOCKUP = 'file://' + path.resolve(HIER, '..', '..', 'docs', 'context', 'einstellungen_neu', 'seiten', 'mockup-hub-fassung4.html');
const SEITE = '/_design-system/einstelltabelle';
const DESKTOP = { width: 1280, height: 900 };
const MOBIL = { width: 390, height: 844 };

test.use({ deviceScaleFactor: 1 });

// Silbengrenzen (Zeichen-Index, an dem eine neue Zeile beginnen darf) für Wörter der Beispieldaten, die länger als
// eine Zelle sind. Duden-Trennung; die Silbentrennung des Browsers wählt eine Teilmenge davon.
const SILBEN: Record<string, number[]> = {
	Regenwahrscheinlichkeit: [2, 5, 9, 15, 19],
	Wahrscheinlichkeit: [4, 10, 14],
	freundlich: [6],
	Sonnenstunden: [3, 6, 11, 13]
};

// Englische Silbengrenzen (Merriam-Webster) für die langen Wörter der englischen Beispielwerte (U-1-EN).
const SILBEN_EN: Record<string, number[]> = {
	precipitation: [3, 6, 7, 9], // pre·cip·i·ta·tion
	probability: [4, 5, 8, 9], // prob·a·bil·i·ty
	Thunderstorm: [4, 7] // thun·der·storm
};

// Englische Beispielwerte der Spalte Telegram (Orte) aus dem Sprachkatalog (src/i18n/messages/en/vergleich.json,
// vergleich.zeile.*), gleiche Zahlen wie die deutschen Beispieldaten der Vorschauseite. Die Vorschauseite hat keine
// eigenen englischen Beispieldaten (beispieldaten.ts ist deutsch); der EN-Lauf setzt diese Texte in die Zellen.
const ORTE_EN: Record<string, string> = {
	'Böen 51 km/h': 'Gusts 51 km/h',
	'Regen 1.8 mm': 'Rain 1.8 mm',
	'Gewitter –': 'Thunderstorm –',
	'Regenwahrscheinlichkeit 60%': 'Rain probability 60%',
	'Wolken 70%': 'Clouds 70%',
	'Sonne 3.0h': 'Sun 3.0h'
};

type Bruch = { text: string; index: number };

/** Zeichen-Indizes, an denen im gerenderten Element eine neue Zeile beginnt (Range-Rect je Zeichen). */
async function zeilenbrueche(el: Locator): Promise<Bruch[]> {
	return el.evaluate((node) => {
		const text = node.textContent ?? '';
		const tn = node.firstChild;
		if (!tn || tn.nodeType !== Node.TEXT_NODE) return [];
		const r = document.createRange();
		let letzteTop: number | null = null;
		const aus: { text: string; index: number }[] = [];
		for (let i = 0; i < text.length; i++) {
			r.setStart(tn, i);
			r.setEnd(tn, i + 1);
			const rects = Array.from(r.getClientRects()).filter((x) => x.width > 0);
			if (!rects.length) continue;
			const top = Math.round(rects[rects.length - 1].top);
			if (letzteTop !== null && top > letzteTop + 2) aus.push({ text, index: i });
			letzteTop = top;
		}
		return aus;
	});
}

/** Ist der Zeilenbeginn an `index` erlaubt: Leerzeichen/Bindestrich davor, Leerzeichen selbst, oder Silbengrenze. */
function erlaubt({ text, index }: Bruch, silben: Record<string, number[]> = SILBEN): boolean {
	const vor = text[index - 1] ?? ' ';
	const an = text[index] ?? ' ';
	if (/\s/.test(vor) || /\s/.test(an) || vor === '-' || vor === '·' || vor === '/') return true;
	// Wort um den Bruch herum bestimmen
	let a = index;
	while (a > 0 && /[\p{L}]/u.test(text[a - 1])) a--;
	let e = index;
	while (e < text.length && /[\p{L}]/u.test(text[e])) e++;
	const wort = text.slice(a, e);
	const grenzen = silben[wort];
	return Boolean(grenzen && grenzen.includes(index - a));
}

async function oeffne(page: Page, viewport = DESKTOP): Promise<void> {
	await page.setViewportSize(viewport);
	await page.goto(SEITE);
	await expect(page.getByTestId('demo-orte')).toBeVisible();
	await expect(page.getByTestId('demo-ereignisse')).toHaveAttribute('data-bereit', 'true');
}

async function pruefeBrueche(beispiele: Locator, wo: string, silben: Record<string, number[]> = SILBEN): Promise<number> {
	const n = await beispiele.count();
	expect(n, `${wo}: keine Beispielwerte gefunden`).toBeGreaterThan(0);
	let mitBruch = 0;
	for (let i = 0; i < n; i++) {
		const el = beispiele.nth(i);
		if (!(await el.isVisible())) continue;
		const brueche = await zeilenbrueche(el);
		if (brueche.length) mitBruch++;
		for (const b of brueche) {
			expect(erlaubt(b, silben), `${wo}: „${b.text}“ bricht mitten im Wort um („${b.text.slice(0, b.index)} / ${b.text.slice(b.index)}“)`).toBe(true);
		}
		const t = (await el.textContent()) ?? '';
		expect(t, `${wo}: Beispielwert mit „…“`).not.toContain('…');
		const ueber = await el.evaluate((x) => x.scrollWidth > x.clientWidth + 1);
		expect(ueber, `${wo}: „${t}“ läuft über die Zelle hinaus (abgeschnitten)`).toBe(false);
	}
	return mitBruch;
}

test('U-1: 1280 px — Zeilengrenzen nur an Leerzeichen, Bindestrich oder Silbengrenze (Orte und Trip)', async ({ page }) => {
	await oeffne(page);
	const lang = await page.evaluate(() => document.documentElement.lang);
	expect(lang, 'Seite ohne lang-Attribut — Silbentrennung wirkt nicht').toMatch(/^(de|en)/);
	const orte = page.getByTestId('demo-orte').locator('[data-slot="et-beispiel"]');
	const mitBruch = await pruefeBrueche(orte, 'Orte');
	// Die Beispieldaten enthalten „Regenwahrscheinlichkeit 60%“ und „Temp max 13°C · Temp min 4°C“: mindestens
	// ein Wert muss umbrechen, sonst prüft der Test nichts.
	expect(mitBruch, 'kein Beispielwert bricht um — Prüfung ohne Wirkung').toBeGreaterThan(0);
	const trip = page.getByTestId('demo-trip').locator('[data-slot="et-beispiel"]');
	if ((await trip.count()) > 0) await pruefeBrueche(trip, 'Trip');
});

/** Profilsprache des gemeinsamen Staging-Kontos (Profil schlägt Cookie, +layout.server.ts → <html lang>). */
async function sprache(page: Page, lang: 'de' | 'en'): Promise<void> {
	const res = await page.request.put('/api/auth/profile', { data: { language: lang } });
	expect(res.ok(), `Sprache ${lang}: HTTP ${res.status()}`).toBeTruthy();
}

test('U-1-EN: 1280 px, Seitensprache Englisch — Zeilengrenzen nur an Leerzeichen, Bindestrich oder Silbengrenze', async ({ page }) => {
	await sprache(page, 'en');
	try {
		await oeffne(page);
		const lang = await page.evaluate(() => document.documentElement.lang);
		expect(lang, 'EN-Lauf ohne <html lang="en"> — englische Silbentrennung wirkt nicht, Lauf wertlos').toBe('en');
		const orte = page.getByTestId('demo-orte').locator('[data-slot="et-beispiel"]');
		const ersetzt = await orte.evaluateAll((els, karte) => {
			let n = 0;
			for (const el of els) {
				const en = karte[(el.textContent ?? '').trim()];
				if (en) {
					el.textContent = en;
					n++;
				}
			}
			return n;
		}, ORTE_EN);
		expect(ersetzt, 'englische Beispielwerte nicht eingesetzt').toBe(Object.keys(ORTE_EN).length);
		const mitBruch = await pruefeBrueche(orte, 'Orte EN', SILBEN_EN);
		expect(mitBruch, 'kein englischer Beispielwert bricht um — Prüfung ohne Wirkung').toBeGreaterThan(0);
		const trip = page.getByTestId('demo-trip').locator('[data-slot="et-beispiel"]');
		if ((await trip.count()) > 0) await pruefeBrueche(trip, 'Trip EN', SILBEN_EN);
		// Kein Wort der Katalog-Werte oben ist länger als eine Zeile der Zelle (12 Zeichen); erst ein längeres Wort
		// unterscheidet Silbentrennung von einem Bruch an beliebiger Stelle. Katalog-Wert „Mixed precipitation“
		// (vergleich.niederschlagsart.mixed) in der Zelle der Regenwahrscheinlichkeit: muss innerhalb von
		// „precipitation“ umbrechen, und zwar an einer Silbengrenze.
		const texte = await orte.allTextContents();
		const idx = texte.findIndex((t) => t.trim() === 'Rain probability 60%');
		expect(idx, 'Zelle „Rain probability 60%“ nicht gefunden').toBeGreaterThanOrEqual(0);
		const zelle = orte.nth(idx);
		await zelle.evaluate((x) => (x.textContent = 'Mixed precipitation'));
		const imWort = (await zeilenbrueche(zelle)).filter((b) => !/\s/.test(b.text[b.index - 1]) && !/\s/.test(b.text[b.index]));
		expect(imWort.length, '„Mixed precipitation“ bricht nicht innerhalb von „precipitation“ um — Prüfung ohne Wirkung').toBeGreaterThan(0);
		await pruefeBrueche(zelle, 'Orte EN (langes Wort)', SILBEN_EN);
	} finally {
		await sprache(page, 'de');
	}
});

test.afterAll(async ({ request }) => {
	await request.put('/api/auth/profile', { data: { language: 'de' } }).catch(() => {});
});

test('U-2: Wort ohne Trennstelle, länger als die Zelle — vollständig sichtbar, nichts abgeschnitten', async ({ page }) => {
	await oeffne(page);
	const el = page.getByTestId('demo-orte').locator('[data-slot="et-beispiel"]').first();
	const lang = 'XQZW'.repeat(12); // keine Silbengrenze, 48 Zeichen
	await el.evaluate((x, t) => (x.textContent = t), lang);
	expect(await el.evaluate((x) => x.scrollWidth > x.clientWidth + 1), 'langes Wort läuft über die Zelle').toBe(false);
	const breite = await el.evaluate((x) => x.getBoundingClientRect().width);
	const zelle = await el.evaluate((x) => (x.closest('[data-slot="et-zelle"]') as HTMLElement).getBoundingClientRect().width);
	expect(breite, 'Beispielwert breiter als seine Zelle').toBeLessThanOrEqual(zelle + 1);
	expect(await el.textContent()).toBe(lang);
});

test('U-3: Mockup — Beispielwert ohne „…“, mit Silbentrennung (gleiche Regel wie das Produkt)', async ({ page }) => {
	await page.setViewportSize(DESKTOP);
	await page.goto(MOCKUP);
	expect(await page.evaluate(() => document.documentElement.lang), 'Mockup ohne lang="de"').toBe('de');
	const kex = page.locator('[data-abschnitt="was-steht-wo"] .kex').filter({ hasText: /\S/ });
	await expect(kex.first()).toBeVisible();
	const stil = await kex.first().evaluate((x) => {
		const s = getComputedStyle(x);
		return { ws: s.whiteSpace, to: s.textOverflow, hy: s.hyphens, ow: s.overflowWrap };
	});
	expect(stil.to, 'Mockup kürzt mit „…“').not.toBe('ellipsis');
	expect(stil.ws, 'Mockup erzwingt eine Zeile').not.toBe('nowrap');
	expect(stil.hy, 'Mockup ohne Silbentrennung').toBe('auto');
	expect(stil.ow).toBe('break-word');
	await pruefeBrueche(kex, 'Mockup');
});

/** Pixel mit Helligkeit unter 200 in einer Element-Aufnahme bei Gerätepixelfaktor 1. */
async function deckung(page: Page, el: Locator): Promise<number> {
	const png = await el.screenshot();
	return page.evaluate(async (b64) => {
		const img = new Image();
		img.src = 'data:image/png;base64,' + b64;
		await img.decode();
		const c = document.createElement('canvas');
		c.width = img.width;
		c.height = img.height;
		const x = c.getContext('2d')!;
		x.drawImage(img, 0, 0);
		const d = x.getImageData(0, 0, c.width, c.height).data;
		let n = 0;
		for (let i = 0; i < d.length; i += 4) if ((d[i] + d[i + 1] + d[i + 2]) / 3 < 200) n++;
		return n;
	}, png.toString('base64'));
}

test('G-1: Griff bei DSF 1 — Deckung mindestens wie Mockup-⋮⋮, höchstens ~30 % darüber', async ({ page }) => {
	// Gerätepixelfaktor 1 (Playwright-Standard, unten festgelegt) — so wie der Bildprüfer bei 1280 px misst.
	await page.setViewportSize(DESKTOP);
	await page.goto(MOCKUP);
	await page.evaluate(() => document.fonts.ready);
	const soll = await deckung(page, page.locator('[data-abschnitt="was-steht-wo"] .kx .h').first());
	await oeffne(page);
	const griff = page.getByTestId('demo-orte').locator('[data-slot="et-zeile"] [data-testid="drag-handle"]').first();
	await expect(griff).toBeVisible();
	const ist = await deckung(page, griff);
	expect(soll, 'Mockup-Griff nicht messbar').toBeGreaterThan(0);
	expect(ist, `Griff blasser als Mockup (Produkt ${ist} px, Mockup ${soll} px)`).toBeGreaterThanOrEqual(soll);
	expect(ist, `Griff deutlich kräftiger als Mockup (Produkt ${ist} px, Mockup ${soll} px)`).toBeLessThanOrEqual(Math.ceil(soll * 1.3));
});

test('U-4: 390 px — Beispielwerte bleiben ausgeblendet', async ({ page }) => {
	await oeffne(page, MOBIL);
	const b = page.getByTestId('demo-orte').locator('[data-slot="et-beispiel"]');
	const n = await b.count();
	for (let i = 0; i < n; i++) await expect(b.nth(i)).toBeHidden();
});
