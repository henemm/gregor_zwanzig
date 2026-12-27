// E2E-Kern — Selbsttest des Ganzseiten-Aufnahme-Helfers (Issue #2953, Nebenbefund aus #2913).
//
// Spec: docs/specs/fast/fix-2953-aufnahme-breite.md
//
// Befund: Der Aufnahme-Helfer `ganzseite()` der Bildabgleich-Testskripte setzt `overflow: visible` auf
// `<main>`. `<main>` ist Flex-Element im `.flex.h-screen`-Rahmen; ohne `overflow: auto` wird seine
// automatische Mindestbreite zur min-content-Breite des Inhalts (z. B. eine waagerecht wischbare
// Reiterleiste), `<main>` wächst und die 390-px-Aufnahme wird 526–537 px breit — ein verfälschtes Bild
// für den `mockup-bildpruefer`, obwohl Nutzer im normalen Scrollen exakt 390 px sehen.
//
// VERTRAG FÜR /50-implement: Der Helfer wandert aus
//     frontend/e2e/fix2913-metrikliste-mockup.staging.spec.ts und
//     frontend/e2e/hub-kopf-c2-bildabgleich.staging.spec.ts
// in das gemeinsame Modul
//     frontend/e2e/ganzseitenaufnahme.ts
// und wird dort benannt exportiert:
//     export async function ganzseite(page: Page, datei: string): Promise<{ breite: number; hoehe: number }>
// Beide Staging-Skripte importieren ihn von dort (keine lokale Kopie mehr). Verhalten:
//   - setzt auf html, body, `.h-screen`, `main` wie bisher height:auto, max-height:none,
//     overflow:visible (je !important) und ZUSÄTZLICH `min-width: 0 !important`;
//   - nimmt `page.screenshot({ path: datei, fullPage: true })` auf;
//   - liest Breite (IHDR Bytes 16–19) und Höhe (Bytes 20–23) aus dem PNG;
//   - weicht die Breite von `page.viewportSize().width` ab, schlägt er mit einer Meldung fehl, die
//     das Wort „breit" enthält (verfälschtes Bild geht nie an den Bildprüfer);
//   - setzt die Stile in jedem Fall (finally) über `data-gz-aufnahme` exakt zurück;
//   - gibt { breite, hoehe } zurück (die Höhen-Zusicherung AC-12 bleibt beim Aufrufer).
// RED: das Modul existiert noch nicht ⇒ die Datei lädt nicht (Cannot find module).
//
// Geprüft wird auf per page.setContent gebauten Seiten mit dem echten Rahmen-Aufbau
// (`div.flex.h-screen` > `main.flex-1.overflow-auto`) — kein Mock, keine Dateiinhalt-Prüfung: der echte
// Helfer läuft im echten Browser. Aufnahmen landen im Test-Ausgabeordner (test-results, nicht versioniert).
//   cd frontend && npx playwright test e2e/ganzseitenaufnahme-selbsttest.spec.ts --workers=1

import { test, expect, type Page } from '@playwright/test';
import { readFileSync } from 'node:fs';
import { fotografiere, ganzseite } from './ganzseitenaufnahme';

const VIEWPORT = { width: 390, height: 844 };

// Reine setContent-Seiten: keine Anmeldung nötig, unabhängig von playwright/.auth/admin.json.
test.use({ storageState: { cookies: [], origins: [] } });

/** Waagerecht wischbare Leiste mit 520 px min-content (wie die Reiterleiste im Hub-Kopf), dazu langer Inhalt. */
const WISCHLEISTE = `
	<div data-testid="leiste" style="overflow-x:auto;white-space:nowrap">
		<span style="display:inline-block;width:520px;height:40px;background:#c45a2a">Reiter</span>
	</div>
	<div style="height:2000px;background:#ecead9">langer Inhalt</div>`;

/** Inhalt, der auch mit min-width:0 wirklich breiter ist als der Bildschirm. */
const ECHT_ZU_BREIT = `<div style="width:600px;height:2000px;background:#ecead9">600 px fest</div>`;

async function rahmen(page: Page, inhalt: string): Promise<void> {
	await page.setViewportSize(VIEWPORT);
	await page.setContent(
		`<!doctype html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"><style>
			html, body { margin: 0; padding: 0; }
			.flex { display: flex; }
			.h-screen { height: 100vh; }
			main { flex: 1 1 0%; overflow: auto; padding: 0 16px; }
		</style></head><body><div class="flex h-screen"><main data-testid="main">${inhalt}</main></div></body></html>`
	);
}

const pngBreite = (b: Buffer): number => b.readUInt32BE(16);

test('Gegenprobe Aufbau: nur overflow:visible (alter Helfer) lässt <main> über 390 px wachsen', async ({ page }) => {
	await rahmen(page, WISCHLEISTE);
	expect(await page.locator('main').evaluate((el) => el.getBoundingClientRect().width), 'normales Scrollen: <main> 390 px').toBe(390);
	await page.evaluate(() => {
		for (const el of [document.documentElement, document.body, ...Array.from(document.querySelectorAll<HTMLElement>('.h-screen, main'))]) {
			el.style.setProperty('height', 'auto', 'important');
			el.style.setProperty('max-height', 'none', 'important');
			el.style.setProperty('overflow', 'visible', 'important');
		}
	});
	const bild = await fotografiere(page);
	expect(pngBreite(bild), 'der Aufbau bildet den Fehler nach (sonst beweist der Selbsttest nichts)').toBeGreaterThan(VIEWPORT.width);
});

test('#2953: Ganzseitenaufnahme mit wischbarer Leiste ist genau 390 px breit und höher als der Bildschirm', async ({ page }) => {
	await rahmen(page, WISCHLEISTE);
	const datei = test.info().outputPath('wischleiste-390.png');
	const { breite, hoehe } = await ganzseite(page, datei);
	expect(breite, 'Rückgabe-Breite').toBe(VIEWPORT.width);
	expect(pngBreite(readFileSync(datei)), 'geschriebene PNG-Datei').toBe(VIEWPORT.width);
	expect(hoehe, 'ganze Seite, nicht nur der sichtbare Ausschnitt').toBeGreaterThan(VIEWPORT.height);
});

test('#2953: Breitenprüfung — eine wirklich zu breite Aufnahme lässt den Helfer fehlschlagen', async ({ page }) => {
	await rahmen(page, ECHT_ZU_BREIT);
	await expect(ganzseite(page, test.info().outputPath('zu-breit-390.png'))).rejects.toThrow(/breit/i);
});

test('#2953: nach der Aufnahme sind alle Stile exakt wie vorher (auch nach Fehlschlag)', async ({ page }) => {
	for (const [inhalt, scheitert] of [
		[WISCHLEISTE, false],
		[ECHT_ZU_BREIT, true]
	] as const) {
		await rahmen(page, inhalt);
		await page.locator('main').evaluate((el) => el.setAttribute('style', 'color: rgb(26, 26, 24);'));
		const lies = () =>
			page.evaluate(() =>
				[document.documentElement, document.body, document.querySelector('.h-screen')!, document.querySelector('main')!].map((el) => ({
					style: el.getAttribute('style'),
					marker: el.hasAttribute('data-gz-aufnahme')
				}))
			);
		const vorher = await lies();
		const lauf = ganzseite(page, test.info().outputPath(`zurueck-${scheitert ? 'fehl' : 'ok'}.png`));
		if (scheitert) await expect(lauf).rejects.toThrow(/breit/i);
		else await lauf;
		expect(await lies(), `Stile zurückgesetzt (${scheitert ? 'nach Fehlschlag' : 'nach Erfolg'})`).toEqual(vorher);
		expect(await page.locator('main').evaluate((el) => el.getBoundingClientRect().width), '<main> wieder 390 px').toBe(VIEWPORT.width);
	}
});

// ─────────────────────────────────────────────────────────────────────────────────────────────────
// Issue #3013 — fest positionierte Elemente (untere Handy-Navigation, Hinweisleisten) vor dem
// Ganzseitenfoto ausblenden und danach exakt wiederherstellen.
// Spec: docs/specs/modules/ganzseitenaufnahme_fixed_ausblenden.md (AC-1 bis AC-5)
//
// VERTRAG FÜR /50-implement: `ganzseite()` wählt vor dem Foto alle Elemente unter `body` mit
// berechnetem `position: fixed`, sichert deren `style`-Attribut (auch „nicht vorhanden") im eigenen
// Marker `data-gz-aufnahme-fixed` (getrennt von `data-gz-aufnahme`), setzt `visibility: hidden
// !important` und stellt im selben `finally` exakt wieder her (fehlendes `style` wird entfernt).
// sticky bleibt sichtbar. RED: AX-2 scheitert, solange nichts ausgeblendet wird.
//
// Pixelauswertung ohne Zusatzbibliothek: das PNG wird in einer zweiten Seite desselben Browsers auf
// ein Canvas gezeichnet und dort gezählt — echtes Bild, kein Mock.
// ─────────────────────────────────────────────────────────────────────────────────────────────────

/** Auffällige Leistenfarbe (kommt sonst nirgends vor) und Inhaltsfarbe. */
const LEISTE = { r: 255, g: 0, b: 255 };
const INHALT = { r: 0x1e, g: 0x6b, b: 0x3a };

/** Langer Inhalt in Inhaltsfarbe, darüber eine untere fixed-Leiste wie `div.bottom-shell.fixed.z-50`. */
const MIT_LEISTE = `
	<div data-testid="inhalt" style="height:2000px;background:rgb(${INHALT.r},${INHALT.g},${INHALT.b})">langer Inhalt</div>`;
const LEISTEN_HTML = `<div data-testid="leiste-fixed" style="position:fixed;left:0;right:0;bottom:0;height:64px;z-index:50;background:rgb(${LEISTE.r},${LEISTE.g},${LEISTE.b})">Navigation</div>`;

async function rahmenMitFixed(page: Page, inhalt: string, extraBody: string, extraCss = ''): Promise<void> {
	await page.setViewportSize(VIEWPORT);
	await page.setContent(
		`<!doctype html><html><head><meta name="viewport" content="width=device-width, initial-scale=1"><style>
			html, body { margin: 0; padding: 0; }
			.flex { display: flex; }
			.h-screen { height: 100vh; }
			main { flex: 1 1 0%; overflow: auto; padding: 0 16px; }
			${extraCss}
		</style></head><body><div class="flex h-screen"><main data-testid="main">${inhalt}</main></div>${extraBody}</body></html>`
	);
}

type Farbe = { r: number; g: number; b: number };

/** Zählt im PNG die Pixel einer Farbe (Toleranz 6 je Kanal) und liest optional einzelne Punkte. */
async function pixel(page: Page, png: Buffer, farbe: Farbe, punkte: Array<{ x: number; y: number }> = []) {
	const leser = await page.context().newPage();
	try {
		await leser.setContent('<!doctype html><html><body></body></html>');
		return await leser.evaluate(
			async ({ b64, farbe, punkte }) => {
				const img = new Image();
				img.src = `data:image/png;base64,${b64}`;
				await img.decode();
				const c = document.createElement('canvas');
				c.width = img.naturalWidth;
				c.height = img.naturalHeight;
				const ctx = c.getContext('2d')!;
				ctx.drawImage(img, 0, 0);
				const d = ctx.getImageData(0, 0, c.width, c.height).data;
				let treffer = 0;
				for (let i = 0; i < d.length; i += 4) {
					if (Math.abs(d[i] - farbe.r) <= 6 && Math.abs(d[i + 1] - farbe.g) <= 6 && Math.abs(d[i + 2] - farbe.b) <= 6) treffer++;
				}
				const werte = punkte.map(({ x, y }) => {
					const i = (y * c.width + x) * 4;
					return { r: d[i], g: d[i + 1], b: d[i + 2] };
				});
				return { treffer, werte, breite: c.width, hoehe: c.height };
			},
			{ b64: png.toString('base64'), farbe, punkte }
		);
	} finally {
		await leser.close();
	}
}

/** Alter Ablauf (Stand #2953) ohne Ausblende-Schritt: Rahmen aufheben, fotografieren, exakt zurück. */
async function fotoOhneAusblenden(page: Page): Promise<Buffer> {
	await page.evaluate(() => {
		for (const el of [document.documentElement, document.body, ...Array.from(document.querySelectorAll<HTMLElement>('.h-screen, main'))]) {
			el.dataset.gzAlt = el.getAttribute('style') ?? '';
			el.style.setProperty('height', 'auto', 'important');
			el.style.setProperty('max-height', 'none', 'important');
			el.style.setProperty('overflow', 'visible', 'important');
			el.style.setProperty('min-width', '0', 'important');
		}
	});
	try {
		return await fotografiere(page);
	} finally {
		await page.evaluate(() => {
			for (const el of Array.from(document.querySelectorAll<HTMLElement>('[data-gz-alt]'))) {
				const alt = el.dataset.gzAlt ?? '';
				if (alt) el.setAttribute('style', alt);
				else el.removeAttribute('style');
				delete el.dataset.gzAlt;
			}
		});
	}
}

/** style-Attribut und Marker aller Elemente der Seite, in Dokumentreihenfolge. */
const alleStile = (page: Page) =>
	page.evaluate(() =>
		Array.from(document.querySelectorAll('*')).map((el) => ({
			tag: el.tagName,
			testid: el.getAttribute('data-testid'),
			style: el.getAttribute('style'),
			marker: el.hasAttribute('data-gz-aufnahme') || el.hasAttribute('data-gz-aufnahme-fixed') || el.hasAttribute('data-gz-aufnahme-feld')
		}))
	);

const sichtbarkeit = (page: Page, testid: string) =>
	page.getByTestId(testid).evaluate((el) => getComputedStyle(el).visibility);

test('#3013 AX-1 Gegenprobe: ohne Ausblenden liegt die fixed-Leiste im Ganzseitenfoto', async ({ page }) => {
	await rahmenMitFixed(page, MIT_LEISTE, LEISTEN_HTML);
	const bild = await fotoOhneAusblenden(page);
	const { treffer, hoehe } = await pixel(page, bild, LEISTE);
	expect(hoehe, 'Aufbau liefert wirklich ein Ganzseitenfoto').toBeGreaterThan(VIEWPORT.height);
	expect(treffer, 'der Aufbau bildet den Fehler aus #3003 nach (sonst beweist AX-2 nichts)').toBeGreaterThan(1000);
});

/** Auffällige Farbe eines sticky-Kopfs (gehört zum Seiteninhalt und bleibt im Foto sichtbar). */
const STICKY = { r: 0, g: 200, b: 255 };
const STICKY_HTML = `<div data-testid="sticky-kopf" style="position:sticky;top:0;height:40px;background:rgb(${STICKY.r},${STICKY.g},${STICKY.b})">Kopf</div>`;

test('#3013 AX-2: ganzseite() zeigt keine fixed-Leiste, der Inhalt darunter ist sichtbar', async ({ page }) => {
	// Leiste verschachtelt wie die BottomNav in der App (nicht direktes body-Kind); eine Seiten-Regel
	// `visibility: visible !important` verlangt, dass der Helfer per Inline-!important ausblendet;
	// ein sticky-Kopf im Inhalt muss sichtbar bleiben.
	await rahmenMitFixed(
		page,
		STICKY_HTML + MIT_LEISTE,
		`<div class="huelle"><nav>${LEISTEN_HTML}</nav></div>`,
		'[data-testid="leiste-fixed"] { visibility: visible !important; }'
	);
	expect(
		await page.getByTestId('leiste-fixed').evaluate((el) => el.parentElement?.parentElement?.parentElement === document.body),
		'Aufbau: Leiste liegt zwei Ebenen unter body'
	).toBe(true);
	const datei = test.info().outputPath('fixed-ausgeblendet-390.png');
	const { hoehe } = await ganzseite(page, datei);
	const bild = readFileSync(datei);
	// Stelle der Leiste im Ganzseitenfoto: unterste 64 px, Mitte der Breite (innerhalb des 16-px-Rands).
	const { treffer, werte } = await pixel(page, bild, LEISTE, [
		{ x: Math.floor(VIEWPORT.width / 2), y: hoehe - 32 },
		{ x: Math.floor(VIEWPORT.width / 2), y: Math.floor(VIEWPORT.height - 32) }
	]);
	expect(treffer, 'keine Leistenpixel im Foto').toBe(0);
	for (const w of werte) expect(w, 'Inhalt unter der Leiste sichtbar').toEqual(INHALT);
	expect((await pixel(page, bild, STICKY)).treffer, 'sticky-Kopf bleibt im Foto sichtbar').toBeGreaterThan(1000);
});

test('#3013 AX-3: nach ganzseite() sind alle style-Attribute byte-identisch und die Leisten wieder sichtbar', async ({ page }) => {
	// Leiste mit Inline-Style; ein fixed-Element, das zugleich `.h-screen` ist (beide Marker);
	// ein fixed-Toast ganz ohne style-Attribut (per CSS-Klasse fixed).
	await rahmenMitFixed(
		page,
		MIT_LEISTE,
		`${LEISTEN_HTML}
		<div data-testid="beide-marker" class="h-screen" style="position: fixed; top: 0px; right: 0px; width: 12px; background: rgb(0, 0, 255);"></div>
		<div data-testid="toast" class="toast">Hinweis</div>
		<div data-testid="leer-style" class="toast" style="">Leer</div>`,
		'.toast { position: fixed; top: 8px; left: 8px; background: rgb(255, 0, 255); }'
	);
	// Leeres style="" (Attribut vorhanden, Wert leer) muss leer zurückkommen, nicht entfernt werden.
	const vorher = await alleStile(page);
	expect(vorher.find((e) => e.testid === 'toast')?.style, 'Toast hat anfangs kein style-Attribut').toBeNull();
	expect(vorher.find((e) => e.testid === 'leer-style')?.style, 'zweiter Toast hat anfangs ein leeres style-Attribut').toBe('');
	const datei = test.info().outputPath('fixed-zurueck-390.png');
	await ganzseite(page, datei);
	// Leiste UND der stillose Toast tragen die Leistenfarbe: beide müssen während des Fotos verborgen sein.
	expect((await pixel(page, readFileSync(datei), LEISTE)).treffer, 'Leiste und Toast ohne style-Attribut im Foto verborgen').toBe(0);
	expect(await alleStile(page), 'style-Attribute exakt wie vorher, keine Marker übrig').toEqual(vorher);
	for (const id of ['leiste-fixed', 'beide-marker', 'toast', 'leer-style']) expect(await sichtbarkeit(page, id), `${id} wieder sichtbar`).toBe('visible');
});

test('#3013 AX-4: scheitert die Breitenprüfung, ist die fixed-Leiste trotzdem wiederhergestellt', async ({ page }) => {
	await rahmenMitFixed(page, ECHT_ZU_BREIT, LEISTEN_HTML);
	const vorher = await alleStile(page);
	await expect(ganzseite(page, test.info().outputPath('fixed-zu-breit-390.png'))).rejects.toThrow(/breit/i);
	expect(await alleStile(page), 'style-Attribute nach Fehlschlag exakt wie vorher').toEqual(vorher);
	expect(await sichtbarkeit(page, 'leiste-fixed'), 'Leiste nach Fehlschlag wieder sichtbar').toBe('visible');
	await page.getByTestId('leiste-fixed').click({ trial: true, timeout: 2000 });
});

test('#3013 AX-5: ohne sichtbare fixed-Elemente ändert der Helfer weder Foto noch Stile', async ({ page }) => {
	// a) Mockup-artige Seite ohne jedes fixed-Element, 390 px.
	await rahmen(page, WISCHLEISTE);
	const vorherA = await alleStile(page);
	const altA = await fotoOhneAusblenden(page);
	const neuA = test.info().outputPath('ohne-fixed-390.png');
	await ganzseite(page, neuA);
	expect(readFileSync(neuA).equals(altA), 'Foto 390 px byte-gleich zum Ablauf ohne Ausblende-Schritt').toBe(true);
	expect(await alleStile(page), 'Stile 390 px unverändert').toEqual(vorherA);

	// b) Desktop 1280: Navigation ist fixed, aber per Medienabfrage ausgeblendet (wie `desktop:hidden`).
	await rahmenMitFixed(page, MIT_LEISTE, LEISTEN_HTML, '@media (min-width: 1024px) { [data-testid="leiste-fixed"] { display: none; } }');
	await page.setViewportSize({ width: 1280, height: 800 });
	const vorherB = await alleStile(page);
	const altB = await fotoOhneAusblenden(page);
	const neuB = test.info().outputPath('ohne-fixed-1280.png');
	await ganzseite(page, neuB);
	expect(readFileSync(neuB).equals(altB), 'Foto 1280 px byte-gleich zum Ablauf ohne Ausblende-Schritt').toBe(true);
	expect(await alleStile(page), 'Stile 1280 px unverändert').toEqual(vorherB);
});

// ─────────────────────────────────────────────────────────────────────────────────────────────────
// Issue #3516 — vollständige Höhe: innerer Scroller, nachladender Inhalt, verborgener Überlauf,
// Nachkontrolle der Bildhöhe.
// Spec: docs/specs/modules/fix_3516_ganzseite_hoehe.md (AC-1 bis AC-8)
// Kontext: docs/context/fix-3516-ganzseite-hoehe.md (Sonde: Wettlauf mit nachladendem Reiter-Inhalt)
//
// VERTRAG FÜR /50-implement: `ganzseite(page, datei)` behält Signatur und Rückgabe { breite, hoehe }
// und macht im `try` nach Rahmen-Aufheben und fixed-Ausblenden (#2953/#3013):
//   - Höhenstabilität: `document.documentElement.scrollHeight` alle 100 ms lesen, stabil nach 1000 ms
//     ohne Änderung; Zeitgrenze gesamt 15 s, danach Fehler mit „Höhe" und „nicht stabil" (AC-4, AC-5);
//   - generisches Aufklappen jedes Elements unter `body` ohne berechnetes fixed mit `overflow-y` in
//     {auto, scroll, hidden, clip} und `scrollHeight > clientHeight` (height:auto, max-height:none,
//     overflow:visible je !important, Marker `data-gz-aufnahme` nur, wenn noch nicht gesetzt), bis zu
//     10 Durchläufe, danach erneut Stabilität (AC-2);
//   - Überlauf-Zusicherung: bleibt ein Element (ohne fixed) mit `overflow-y ≠ visible` und
//     `scrollHeight > clientHeight + 1` übrig, Fehler mit „Überlauf" und Elementname (AC-6);
//   - Foto, danach Nachkontrolle: PNG-Höhe (IHDR 20–23) gleich aktueller Dokumenthöhe (±1 px), sonst
//     Fehler mit „hoch" (AC-7); Breitenprüfung „breit" unverändert (AC-8);
//   - Wiederherstellung im `finally` wie bisher, auch nach jedem Fehlschlag und jeder Zeitüberschreitung.
// RED: AC-2, AC-4, AC-5, AC-6, AC-7 scheitern am heutigen Helfer (fotografiert sofort, klappt nur
// html/body/.h-screen/main auf, prüft weder Höhe noch Überlauf). AC-1 und AC-3 sind Gegenproben des
// Aufbaus und grün; AC-8 sichert das Bestandsverhalten und ist heute schon grün.
//
// Wahl der Konstrukte (echte setContent-Seiten, echte Seiten-Skripte, kein Mock):
//   - AC-6: Ein `MutationObserver` auf dem `style`-Attribut verhält sich wie ein Framework, das fremde
//     Stiländerungen zurücknimmt: sobald der berechnete Stil nicht mehr `overflow-y: hidden` / 100 px
//     hoch ist, setzt er beides per Inline-!important wieder ein. Stimmt der berechnete Stil, tut er
//     nichts — so bleibt die Wiederherstellung des Helfers byte-identisch. Der Test prüft vorab im
//     Browser, dass ein Aufklapp-Versuch wirklich zurückgenommen wird (sonst wäre die Ausweichwahl
//     textarea aus der Spec nötig; im Chromium der Tests ist der Observer-Fall stabil).
//   - AC-7: Playwright vergrößert bei `fullPage` (Seite höher als der Viewport) den Viewport intern.
//     Per Sonde belegt (6 von 6 Läufen): der `resize`-Event der Seite feuert dabei WÄHREND
//     `page.screenshot` läuft; das Bild hat die alte Höhe, die Dokumenthöhe danach ist größer. Der
//     Auslöser wird erst nach dem Laden scharf geschaltet, damit der `resize` aus dem Seitenaufbau
//     (setViewportSize/Laden) ihn nicht vorzeitig zündet (in der Sonde sonst 2 von 3 Läufen); er hängt
//     genau einmal Inhalt an. Das Ruhefenster des Helfers ändert den Viewport nicht, zündet also nicht.
// ─────────────────────────────────────────────────────────────────────────────────────────────────

const pngHoehe = (b: Buffer): number => b.readUInt32BE(20);

/** Auffällige Farbe des untersten bzw. zuletzt nachgeladenen Blocks (kommt sonst nirgends vor). */
const UNTEN = { r: 255, g: 140, b: 0 };
const farbe = (f: Farbe): string => `rgb(${f.r},${f.g},${f.b})`;

/** Innerer Scroll-Container: 300 px hoch, 1500 px Inhalt, unterster Block (100 px) in UNTEN. */
const SCROLL_INHALT = 1500;
const SCROLLBOX = `
	<div data-testid="scrollbox" style="height:300px;overflow-y:auto">
		<div style="height:${SCROLL_INHALT - 100}px;background:${farbe(INHALT)}">Scroll-Inhalt</div>
		<div data-testid="unterst" style="height:100px;background:${farbe(UNTEN)}">unterster Block</div>
	</div>`;

/** Nachladen wie der Wetter-Reiter: 200 px sofort, ab 600 ms drei Stufen à 700 px, die letzte in UNTEN. */
const NACHLADE_ENDE = 200 + 3 * 700;
const NACHLADEND = `
	<div style="height:200px;background:${farbe(INHALT)}">Reiterleiste</div>
	<div data-testid="nachlade-ziel"></div>
	<script>
		[600, 900, 1200].forEach((ms, i) => setTimeout(() => {
			const d = document.createElement('div');
			d.setAttribute('data-testid', 'nachgeladen-' + i);
			d.className = i === 2 ? 'stufe letzte' : 'stufe';
			document.querySelector('[data-testid="nachlade-ziel"]').appendChild(d);
		}, ms));
	</script>`;
const NACHLADE_CSS = `.stufe { height: 700px; background: ${farbe(INHALT)}; } .letzte { background: ${farbe(UNTEN)}; }`;

/** Stile ohne die vom Seiten-Skript angehängten Elemente (testid `wachs`) — die gab es vorher nicht. */
const stileOhneWachs = async (page: Page) => (await alleStile(page)).filter((e) => e.testid !== 'wachs');

/** Wirft der Aufruf, wird der Fehler zurückgegeben, sonst null. */
async function fehlerVon(lauf: Promise<unknown>): Promise<Error | null> {
	try {
		await lauf;
		return null;
	} catch (e) {
		return e as Error;
	}
}

test('#3516 AC-1 Gegenprobe: alter Ablauf schneidet den inneren Scroll-Container ab', async ({ page }) => {
	await rahmen(page, SCROLLBOX);
	const bild = await fotoOhneAusblenden(page);
	expect(pngHoehe(bild), 'Bild nur so hoch wie der Bildschirm').toBe(VIEWPORT.height);
	expect((await pixel(page, bild, UNTEN)).treffer, 'unterster Block fehlt (der Aufbau bildet den Fehler nach)').toBe(0);
});

test('#3516 AC-2: ganzseite() klappt den inneren Scroll-Container auf, Stile danach byte-identisch', async ({ page }) => {
	await rahmen(page, SCROLLBOX);
	const vorher = await alleStile(page);
	const datei = test.info().outputPath('scrollbox-390.png');
	const { hoehe } = await ganzseite(page, datei);
	const bild = readFileSync(datei);
	expect(hoehe, 'Rückgabe-Höhe = volle Seite').toBe(SCROLL_INHALT);
	expect(pngHoehe(bild), 'PNG-Höhe = volle Seite').toBe(SCROLL_INHALT);
	const { treffer, werte } = await pixel(page, bild, UNTEN, [{ x: Math.floor(VIEWPORT.width / 2), y: SCROLL_INHALT - 50 }]);
	expect(treffer, 'unterster Block im Bild').toBeGreaterThan(1000);
	expect(werte[0], 'unterster Block liegt am Bildende').toEqual(UNTEN);
	expect(await alleStile(page), 'style-Attribute exakt wie vorher, keine Marker übrig').toEqual(vorher);
});

test('#3516 AC-3 Gegenprobe: sofortiges Ganzseitenfoto einer nachladenden Seite ist nur bildschirmhoch', async ({ page }) => {
	await rahmenMitFixed(page, NACHLADEND, '', NACHLADE_CSS);
	const bild = await fotoOhneAusblenden(page);
	expect(pngHoehe(bild), 'Wettlauf aus #3009 nachgestellt: Bild = Viewport-Höhe').toBe(VIEWPORT.height);
	// Aufbau: die Seite wächst danach wirklich auf die Endhöhe (sonst bewiese AC-4 nichts).
	await expect(page.getByTestId('nachgeladen-2')).toBeAttached({ timeout: 5000 });
	expect(await page.getByTestId('nachlade-ziel').evaluate((el) => el.getBoundingClientRect().height), 'nachgeladener Inhalt').toBe(3 * 700);
});

test('#3516 AC-4: ganzseite() wartet auf ruhige Höhe und zeigt den zuletzt nachgeladenen Inhalt', async ({ page }) => {
	await rahmenMitFixed(page, NACHLADEND, '', NACHLADE_CSS);
	expect(await page.getByTestId('nachgeladen-0').count(), 'Aufbau: beim Aufruf ist noch nichts nachgeladen').toBe(0);
	const vorher = await stileOhneWachs(page);
	const datei = test.info().outputPath('nachladend-390.png');
	const { hoehe } = await ganzseite(page, datei);
	const bild = readFileSync(datei);
	expect(hoehe, 'Rückgabe-Höhe = Endhöhe').toBe(NACHLADE_ENDE);
	expect(pngHoehe(bild), 'PNG-Höhe = Endhöhe').toBe(NACHLADE_ENDE);
	const { werte } = await pixel(page, bild, UNTEN, [{ x: Math.floor(VIEWPORT.width / 2), y: NACHLADE_ENDE - 50 }]);
	expect(werte[0], 'zuletzt nachgeladener Block im Bild').toEqual(UNTEN);
	const nachher = (await alleStile(page)).filter((e) => !e.testid?.startsWith('nachgeladen-'));
	expect(nachher, 'style-Attribute der Ausgangsseite exakt wie vorher, keine Marker übrig').toEqual(vorher);
});

test('#3516 AC-5: dauerhaft wachsende Seite ⇒ Fehler „Höhe … nicht stabil" nach höchstens ~15 s, Stile zurück', async ({ page }) => {
	test.setTimeout(60_000);
	await rahmenMitFixed(
		page,
		`<div data-testid="wachs-ziel" style="background:${farbe(INHALT)}"></div>
		<script>
			setInterval(() => {
				const d = document.createElement('div');
				d.setAttribute('data-testid', 'wachs');
				d.className = 'wachs';
				document.querySelector('[data-testid="wachs-ziel"]').appendChild(d);
			}, 200);
		</script>`,
		'',
		'.wachs { height: 50px; }'
	);
	await page.waitForTimeout(300);
	const vorher = await stileOhneWachs(page);
	const start = Date.now();
	const fehler = await fehlerVon(ganzseite(page, test.info().outputPath('wachsend-390.png')));
	const dauer = Date.now() - start;
	expect(fehler, 'Helfer muss scheitern, statt eine nie ruhige Seite zu fotografieren').not.toBeNull();
	expect(fehler?.message, 'Meldung nennt die Höhe').toMatch(/Höhe/);
	expect(fehler?.message, 'Meldung sagt „nicht stabil"').toMatch(/nicht stabil/);
	expect(dauer, 'Zeitgrenze ~15 s, nicht endlos').toBeLessThan(20_000);
	expect(await stileOhneWachs(page), 'style-Attribute nach Zeitüberschreitung exakt wie vorher').toEqual(vorher);
});

test('#3516 AC-6: nicht aufklappbarer verborgener Überlauf ⇒ Fehler „Überlauf", Stile zurück', async ({ page }) => {
	const ORIGINAL = 'height:100px;overflow-y:hidden';
	await rahmen(
		page,
		`<div data-testid="trotzig" style="${ORIGINAL}"><div style="height:400px;background:${farbe(UNTEN)}">400 px</div></div>
		<script>
			const el = document.querySelector('[data-testid="trotzig"]');
			new MutationObserver(() => {
				const cs = getComputedStyle(el);
				if (cs.overflowY === 'hidden' && cs.height === '100px') return;
				el.style.setProperty('overflow-y', 'hidden', 'important');
				el.style.setProperty('height', '100px', 'important');
			}).observe(el, { attributes: true, attributeFilter: ['style'] });
		</script>`
	);
	// Aufbau: ein Aufklapp-Versuch wird vom Seiten-Skript zurückgenommen, die Wiederherstellung nicht.
	const versuch = await page.getByTestId('trotzig').evaluate(async (el) => {
		el.style.setProperty('height', 'auto', 'important');
		el.style.setProperty('max-height', 'none', 'important');
		el.style.setProperty('overflow', 'visible', 'important');
		await new Promise((r) => setTimeout(r, 50));
		return { overflowY: getComputedStyle(el).overflowY, scroll: el.scrollHeight, client: el.clientHeight };
	});
	expect(versuch.overflowY, 'Aufbau: Seiten-Skript setzt overflow-y:hidden wieder ein').toBe('hidden');
	expect(versuch.scroll, 'Aufbau: echter verborgener Überlauf bleibt').toBeGreaterThan(versuch.client + 1);
	await page.getByTestId('trotzig').evaluate(async (el, alt) => {
		el.setAttribute('style', alt);
		await new Promise((r) => setTimeout(r, 50));
	}, ORIGINAL);
	expect(await page.getByTestId('trotzig').getAttribute('style'), 'Aufbau: Originalstil bleibt stehen').toBe(ORIGINAL);

	const vorher = await alleStile(page);
	const fehler = await fehlerVon(ganzseite(page, test.info().outputPath('ueberlauf-390.png')));
	expect(fehler, 'Helfer muss scheitern, statt ein abgeschnittenes Bild zu liefern').not.toBeNull();
	expect(fehler?.message, 'Meldung nennt den Überlauf').toMatch(/Überlauf/);
	expect(await alleStile(page), 'style-Attribute nach Fehlschlag exakt wie vorher').toEqual(vorher);
});

test('#3516 AC-7: Seite wächst während des Fotos ⇒ Fehler „hoch", Stile zurück', async ({ page }) => {
	await rahmenMitFixed(
		page,
		`<div style="height:2000px;background:${farbe(INHALT)}">langer Inhalt</div>
		<script>
			window.__gzScharf = () => addEventListener('resize', () => {
				if (window.__gzGewachsen) return;
				window.__gzGewachsen = true;
				const d = document.createElement('div');
				d.setAttribute('data-testid', 'wachs');
				d.className = 'wachs';
				document.querySelector('main').appendChild(d);
			});
		</script>`,
		'',
		`.wachs { height: 600px; background: ${farbe(UNTEN)}; }`
	);
	await page.waitForTimeout(500);
	await page.evaluate(() => (window as unknown as { __gzScharf: () => void }).__gzScharf());
	const vorher = await stileOhneWachs(page);
	const fehler = await fehlerVon(ganzseite(page, test.info().outputPath('waehrend-foto-390.png')));
	// Aufbau: das Foto hat das Wachstum wirklich ausgelöst (sonst bewiese der Fall nichts).
	expect(await page.getByTestId('wachs').count(), 'Aufbau: resize während des Fotos hat Inhalt angehängt').toBe(1);
	expect(fehler, 'Helfer darf das verfälschte Bild nicht zurückgeben').not.toBeNull();
	expect(fehler?.message, 'Meldung sagt „hoch"').toMatch(/hoch/);
	expect(await stileOhneWachs(page), 'style-Attribute nach Fehlschlag exakt wie vorher').toEqual(vorher);
});

test('#3516 AC-8: statische Desktop-Seite ⇒ Foto byte-gleich zum bisherigen Ablauf, Stile unverändert', async ({ page }) => {
	await rahmen(page, WISCHLEISTE);
	await page.setViewportSize({ width: 1280, height: 900 });
	const vorher = await alleStile(page);
	const alt = await fotoOhneAusblenden(page);
	const datei = test.info().outputPath('statisch-1280.png');
	const { breite, hoehe } = await ganzseite(page, datei);
	expect(breite, 'Breitenprüfung #2953 unverändert').toBe(1280);
	expect(hoehe, 'volle Seite wie im bisherigen Ablauf').toBe(pngHoehe(alt));
	expect(readFileSync(datei).equals(alt), 'Foto byte-gleich zum bisherigen Ablauf').toBe(true);
	expect(await alleStile(page), 'Stile unverändert').toEqual(vorher);
});

// ─────────────────────────────────────────────────────────────────────────────────────────────────
// Issue #3516 — Adversary-Findings F001–F005 (docs/artifacts/fix-3516-ganzseite-hoehe/adversary-dialog.md)
// Jeder Fall ist gegen die zugehörige Verfälschung des Helfers rot nachgewiesen:
//   - F001: fixed-Ausnahme beim Aufklappen entfernt ⇒ die fixed-Seitenleiste wird aufgeklappt
//     (Seiten-Skript misst Höhenzuwachs) und ihr style endet mit `visibility: hidden` (der Aufklapp-
//     Marker sichert den schon ausgeblendeten Stil und überschreibt die #3013-Wiederherstellung).
//   - F002: `hidden`/`clip` aus der Kandidatenliste ⇒ Container bleibt zu, Farbe fehlt / Fehler.
//   - F003: MAX_DURCHLAEUFE = 1 ⇒ der äußere Scroller läuft erst nach dem Aufklappen des inneren über
//     und bleibt zu ⇒ Fehler „Überlauf" statt vollem Bild.
//   - F004: Formularfeld-Ausnahme entfernt ⇒ Falschalarm „Überlauf in textarea".
//   - F005: Überlauf-Zusicherung nach dem Foto entfernt ⇒ das verfälschte Bild kommt zurück. Auslöser
//     wie AC-7: der `resize` beim internen Vergrößern des Viewports während `fullPage` lädt Inhalt in
//     ein bis dahin nicht überlaufendes `overflow: hidden`-Element nach (Dokumenthöhe bleibt gleich).
// ─────────────────────────────────────────────────────────────────────────────────────────────────

test('#3516 F001: fixed-Seitenleiste mit eigenem Überlauf wird nicht aufgeklappt, style byte-identisch', async ({ page }) => {
	await rahmenMitFixed(
		page,
		MIT_LEISTE,
		`<aside data-testid="seitenleiste" style="position:fixed;top:0;left:0;width:120px;height:200px;overflow-y:auto">
			<div style="height:2000px;background:${farbe(LEISTE)}">Seitenleiste</div>
		</aside>
		<script>
			window.__gzLeisteMax = 0;
			new ResizeObserver(() => {
				window.__gzLeisteMax = Math.max(window.__gzLeisteMax, document.querySelector('[data-testid="seitenleiste"]').getBoundingClientRect().height);
			}).observe(document.querySelector('[data-testid="seitenleiste"]'));
		</script>`
	);
	await page.waitForTimeout(100);
	const vorher = await alleStile(page);
	await ganzseite(page, test.info().outputPath('fixed-scroller-390.png'));
	expect(await page.evaluate(() => (window as unknown as { __gzLeisteMax: number }).__gzLeisteMax), 'fixed-Seitenleiste blieb 200 px hoch').toBe(200);
	expect(await page.getByTestId('seitenleiste').getAttribute('style'), 'style der Seitenleiste byte-identisch').toBe(
		vorher.find((e) => e.testid === 'seitenleiste')?.style
	);
	expect(await sichtbarkeit(page, 'seitenleiste'), 'Seitenleiste wieder sichtbar').toBe('visible');
	expect(await alleStile(page), 'alle style-Attribute exakt wie vorher').toEqual(vorher);
});

for (const art of ['hidden', 'clip'] as const) {
	test(`#3516 F002: overflow-y:${art}-Container wird aufgeklappt, unterster Block im Bild`, async ({ page }) => {
		await rahmen(page, SCROLLBOX.replace('overflow-y:auto', `overflow-y:${art}`));
		const vorher = await alleStile(page);
		const datei = test.info().outputPath(`${art}-390.png`);
		const { hoehe } = await ganzseite(page, datei);
		const bild = readFileSync(datei);
		expect(hoehe, 'Rückgabe-Höhe = volle Seite').toBe(SCROLL_INHALT);
		const { treffer, werte } = await pixel(page, bild, UNTEN, [{ x: Math.floor(VIEWPORT.width / 2), y: SCROLL_INHALT - 50 }]);
		expect(treffer, 'unterster Block im Bild').toBeGreaterThan(1000);
		expect(werte[0], 'unterster Block liegt am Bildende').toEqual(UNTEN);
		expect(await alleStile(page), 'style-Attribute exakt wie vorher').toEqual(vorher);
	});
}

test('#3516 F003: verschachtelte Scroller (400 px > 300 px > 1500 px) werden beide aufgeklappt', async ({ page }) => {
	await rahmen(
		page,
		`<div data-testid="aussen" style="height:400px;overflow-y:auto">
			<div data-testid="innen" style="height:300px;overflow-y:auto">
				<div style="height:${SCROLL_INHALT - 100}px;background:${farbe(INHALT)}">innerster Inhalt</div>
				<div style="height:100px;background:${farbe(UNTEN)}">unterster Block</div>
			</div>
		</div>`
	);
	const vorher = await alleStile(page);
	const datei = test.info().outputPath('verschachtelt-390.png');
	const { hoehe } = await ganzseite(page, datei);
	const bild = readFileSync(datei);
	expect(hoehe, 'Rückgabe-Höhe = volle Seite').toBe(SCROLL_INHALT);
	expect(pngHoehe(bild), 'PNG-Höhe = volle Seite').toBe(SCROLL_INHALT);
	const { werte } = await pixel(page, bild, UNTEN, [{ x: Math.floor(VIEWPORT.width / 2), y: SCROLL_INHALT - 50 }]);
	expect(werte[0], 'unterster Block des innersten Inhalts im Bild').toEqual(UNTEN);
	expect(await alleStile(page), 'style-Attribute exakt wie vorher').toEqual(vorher);
});

test('#3516 F004: textarea mit internem Scrollen ist kein verborgener Überlauf, Stile zurück', async ({ page }) => {
	const text = Array.from({ length: 60 }, (_, i) => `Zeile ${i + 1}`).join('\n');
	// Zwei Felder: Chromium schreibt beim fullPage-Foto das style-Attribut einer textarea selbst um (fehlendes
	// wird "", `width:200px` wird `width: 200px;`; per Sonde mit bloßem page.screenshot belegt). Der Helfer
	// sichert es vorab; beide Fälle (ohne und mit Inline-style) müssen danach byte-identisch sein.
	await rahmen(
		page,
		`<textarea data-testid="feld" rows="3" cols="24">${text}</textarea>
		<textarea data-testid="feld-stil" rows="3" style="width:200px">${text}</textarea>${MIT_LEISTE}`
	);
	const umfang = await page.getByTestId('feld').evaluate((el) => ({ scroll: el.scrollHeight, client: el.clientHeight }));
	expect(umfang.scroll, 'Aufbau: textarea scrollt intern').toBeGreaterThan(umfang.client + 100);
	const vorher = await alleStile(page);
	const fehler = await fehlerVon(ganzseite(page, test.info().outputPath('textarea-390.png')));
	expect(fehler?.message ?? null, 'kein Falschalarm wegen des Textfelds').toBeNull();
	expect(await alleStile(page), 'style-Attribute exakt wie vorher').toEqual(vorher);
});

test('#3516 F005: Inhalt lädt während des Fotos in ein verborgenes Element ⇒ Fehler „Überlauf", Stile zurück', async ({ page }) => {
	await rahmenMitFixed(
		page,
		`<div style="height:2000px;background:${farbe(INHALT)}">langer Inhalt</div>
		<div data-testid="versteck" style="height:300px;overflow-y:hidden"><div style="height:100px">kurz</div></div>
		<script>
			window.__gzScharf = () => addEventListener('resize', () => {
				if (window.__gzGewachsen) return;
				window.__gzGewachsen = true;
				const d = document.createElement('div');
				d.setAttribute('data-testid', 'wachs');
				d.className = 'wachs';
				document.querySelector('[data-testid="versteck"]').appendChild(d);
			});
		</script>`,
		'',
		`.wachs { height: 600px; background: ${farbe(UNTEN)}; }`
	);
	await page.waitForTimeout(500);
	await page.evaluate(() => (window as unknown as { __gzScharf: () => void }).__gzScharf());
	const vorher = await stileOhneWachs(page);
	const inhaltVorher = await page.getByTestId('main').evaluate((el) => el.scrollHeight);
	const fehler = await fehlerVon(ganzseite(page, test.info().outputPath('versteck-390.png')));
	// Aufbau: das Foto hat das Nachladen ausgelöst, die Dokumenthöhe blieb gleich (die Höhen-Nachkontrolle greift nicht).
	expect(await page.getByTestId('wachs').count(), 'Aufbau: resize während des Fotos hat Inhalt angehängt').toBe(1);
	expect(await page.getByTestId('main').evaluate((el) => el.scrollHeight), 'Aufbau: Seiteninhalt nicht höher geworden').toBe(inhaltVorher);
	expect(fehler, 'Helfer darf das verfälschte Bild nicht zurückgeben').not.toBeNull();
	expect(fehler?.message, 'Meldung nennt den Überlauf').toMatch(/Überlauf/);
	expect(await stileOhneWachs(page), 'style-Attribute nach Fehlschlag exakt wie vorher').toEqual(vorher);
});

// ─────────────────────────────────────────────────────────────────────────────────────────────────
// Issue #4034 — `fotografiere`: genau der Chromium-Übergangsfehler wird einmal wiederholt, sonst nichts.
// ─────────────────────────────────────────────────────────────────────────────────────────────────

/** Seite, deren erster `screenshot`-Aufruf mit `meldung` scheitert (echte Seite, nur der erste Aufruf wird abgefangen). */
function ersterFotoScheitert(page: Page, meldung: string, immer = false): { seite: Page; aufrufe: () => number } {
	let n = 0;
	const seite = new Proxy(page, {
		get(ziel, name) {
			if (name !== 'screenshot') {
				const wert = Reflect.get(ziel, name);
				return typeof wert === 'function' ? wert.bind(ziel) : wert;
			}
			return async (...args: Parameters<Page['screenshot']>) => {
				n++;
				if (immer || n === 1) throw new Error(meldung);
				return ziel.screenshot(...args);
			};
		},
	});
	return { seite, aufrufe: () => n };
}

test('#4034 F-1: „Unable to capture screenshot“ beim ersten Foto ⇒ genau ein zweiter Versuch liefert das Bild', async ({ page }) => {
	await rahmen(page, WISCHLEISTE);
	const { seite, aufrufe } = ersterFotoScheitert(page, 'page.screenshot: Protocol error (Page.captureScreenshot): Unable to capture screenshot');
	const bild = await fotografiere(seite);
	expect(aufrufe(), 'erster Versuch gescheitert, zweiter erfolgreich').toBe(2);
	expect(pngBreite(bild), 'echtes Bild in Viewport-Breite').toBe(390);
});

test('#4034 F-2: scheitert auch der zweite Versuch, oder ist es ein anderer Fehler, wirft der Helfer unverändert', async ({ page }) => {
	await rahmen(page, WISCHLEISTE);
	const dauerhaft = ersterFotoScheitert(page, 'Unable to capture screenshot', true);
	await expect(fotografiere(dauerhaft.seite)).rejects.toThrow('Unable to capture screenshot');
	expect(dauerhaft.aufrufe(), 'nur ein einziger Wiederholungsversuch').toBe(2);
	const fremd = ersterFotoScheitert(page, 'Target page, context or browser has been closed');
	await expect(fotografiere(fremd.seite)).rejects.toThrow('Target page, context or browser has been closed');
	expect(fremd.aufrufe(), 'fremde Fehler werden nicht wiederholt').toBe(1);
});
