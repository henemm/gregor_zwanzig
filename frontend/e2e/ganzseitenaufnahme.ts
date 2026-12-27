// Gemeinsamer Ganzseiten-Aufnahme-Helfer der Bildabgleich-Testskripte (Issue #2953).
//
// Spec: docs/specs/fast/fix-2953-aufnahme-breite.md
//
// `.h-screen` und `main.overflow-auto` begrenzen die Seite auf den Viewport; für eine Ganzseitenaufnahme
// werden Höhe und Overflow nur zur Aufnahmezeit aufgehoben. `min-width: 0` verhindert, dass `<main>`
// (Flex-Element) ohne `overflow: auto` auf die min-content-Breite seines Inhalts wächst — sonst wäre die
// 390-px-Aufnahme z. B. 526–537 px breit. Eine Aufnahme, deren Breite vom Viewport abweicht, schlägt fehl.
//
// Issue #3013 — Spec: docs/specs/modules/ganzseitenaufnahme_fixed_ausblenden.md
// Alle Elemente unter `body` mit berechnetem `position: fixed` (untere Handy-Navigation, Hinweisleisten,
// Toasts) werden zur Aufnahmezeit per `visibility: hidden !important` ausgeblendet (Layout bleibt, kein
// `display: none`) und im `finally` über den eigenen Marker `data-gz-aufnahme-fixed` exakt
// wiederhergestellt; ein ursprünglich fehlendes `style`-Attribut wird wieder entfernt. Grenzen:
//   - sticky bleibt bewusst sichtbar (liegt im Fluss, gehört zum Seiteninhalt).
//   - Offene Dialoge (`dialog-content`, `dialog-overlay`) sind fixed und würden mit ausgeblendet —
//     Dialog-Aufnahmen gehören in ein Viewport-Foto, nicht in `ganzseite()`.
//   - Ein Kind mit eigenem `visibility: visible` in einer ausgeblendeten Leiste schiene durch (in der App
//     nicht vorhanden).
//   - Ohne fixed-Elemente (Mockup-Seite, Desktop 1280) ändert der Schritt am Foto nichts.
//
// Issue #3516 — Spec: docs/specs/modules/fix_3516_ganzseite_hoehe.md
// Der Reiter-Inhalt lädt nach dem Sichtbarwerden asynchron nach; ein sofortiges Foto war nur
// bildschirmhoch. Der Helfer wartet deshalb, bis `document.documentElement.scrollHeight` und
// `document.body.scrollHeight` (die Dokumenthöhe ist auf die Viewport-Höhe geklemmt) RUHE_MS lang
// unverändert blieben (Takt TAKT_MS), klappt danach jeden scrollenden Bereich ohne fixed auf
// (`overflow-y` auto/scroll/hidden/clip mit `scrollHeight > clientHeight`; Marker `data-gz-aufnahme`
// nur, wenn noch nicht gesetzt) und wiederholt Warten + Aufklappen, bis keine neuen Kandidaten mehr
// kommen (höchstens MAX_DURCHLAEUFE, gemeinsame Zeitgrenze GRENZE_MS). Er wirft statt ein verfälschtes
// Bild zu liefern, wenn die Höhe nicht stabil wird, ein verborgener senkrechter Überlauf übrig bleibt
// oder das PNG nicht so hoch ist wie das Dokument nach dem Foto (Inhalt wuchs während des Fotos).
// Auf einer statischen Seite ohne Scroller ändert sich nur der Zeitpunkt, nicht das Bild.
//
// Nachbesserung nach Adversary-Findings (#3516, über die Spec hinaus, ohne ihr zu widersprechen):
//   - Formularfelder (`textarea`, `input`, `select`; Konstante FORMULARFELDER) scrollen ihren Wert intern; das ist
//     kein abgeschnittener Seiteninhalt. Sie werden weder aufgeklappt noch als verborgener Überlauf
//     gemeldet (sonst Falschalarm auf jeder Seite mit langem Textfeld, F004).
//   - Endet die Schleife nach MAX_DURCHLAEUFE mit neu aufgeklappten Elementen, wird noch einmal auf
//     Ruhe gewartet, bevor die Überlauf-Zusicherung läuft (F003).
//   - Die Überlauf-Zusicherung läuft nach dem Foto ein zweites Mal: ein bis dahin nicht überlaufendes
//     `overflow: hidden`-Element, in das während des Fotos Inhalt nachlädt, ändert die Dokumenthöhe
//     nicht und entginge sonst der Höhen-Nachkontrolle (F005).

import type { Page } from '@playwright/test';
import path from 'node:path';

/** #3516: Messtakt, Ruhefenster und Zeitgrenze der Höhenstabilität (ms); Obergrenze der Aufklapp-Durchläufe. */
const TAKT_MS = 100;
const RUHE_MS = 1000;
const GRENZE_MS = 15_000;
const MAX_DURCHLAEUFE = 10;

/** #3516 (F004): Formularfelder mit eigenem internem Scrollen — kein Seiteninhalt-Scroller. */
const FORMULARFELDER = 'textarea, input, select';

const VERFAELSCHT = 'verfälschte Aufnahme, nicht an den Bildprüfer geben';

/** PNG-Breite und -Höhe aus dem IHDR-Kopf (Bytes 16–19 bzw. 20–23). */
function pngMasse(b: Buffer): { breite: number; hoehe: number } {
	return { breite: b.readUInt32BE(16), hoehe: b.readUInt32BE(20) };
}

const dokHoehe = (page: Page): Promise<number> => page.evaluate(() => document.documentElement.scrollHeight);

/**
 * Messwert der Höhenstabilität: Dokumenthöhe UND Inhaltshöhe von `body`. Die Dokumenthöhe allein ist nach
 * unten auf die Viewport-Höhe geklemmt — wächst eine kurze Seite unterhalb dieser Grenze (wie im
 * Abnahme-Lauf #3009: 900 px, dann nachgeladen), sähe sie sonst fälschlich ruhig aus.
 */
const hoehenMessung = (page: Page): Promise<string> =>
	page.evaluate(() => `${document.documentElement.scrollHeight}/${document.body.scrollHeight}`);

/** #3516: wartet, bis die Höhe RUHE_MS unverändert blieb; nach `frist` (Date.now-Zeitpunkt) Fehler. */
async function warteAufRuhe(page: Page, frist: number, name: string): Promise<void> {
	let letzte = await hoehenMessung(page);
	let seit = Date.now();
	while (Date.now() - seit < RUHE_MS) {
		if (Date.now() > frist) {
			throw new Error(`#3516: ${name} — Höhe nicht stabil innerhalb ${GRENZE_MS / 1000} s (Dokument/Inhalt zuletzt ${letzte} px) — ${VERFAELSCHT}`);
		}
		await page.waitForTimeout(TAKT_MS);
		const messung = await hoehenMessung(page);
		if (messung !== letzte) {
			letzte = messung;
			seit = Date.now();
		}
	}
}

/** #3516: klappt alle senkrecht scrollenden Elemente ohne fixed auf; gibt die Zahl neu markierter Elemente zurück. */
const aufklappen = (page: Page): Promise<number> =>
	page.evaluate((formularfelder) => {
		let neu = 0;
		for (const el of Array.from(document.body.querySelectorAll<HTMLElement>('*'))) {
			if (el.matches(formularfelder)) continue;
			const cs = getComputedStyle(el);
			if (cs.position === 'fixed' || !['auto', 'scroll', 'hidden', 'clip'].includes(cs.overflowY)) continue;
			if (el.scrollHeight <= el.clientHeight) continue;
			// Marker vor der ersten Stiländerung und nur einmal: der Ursprungs-Stil wird nie überschrieben.
			if (!el.hasAttribute('data-gz-aufnahme')) {
				el.dataset.gzAufnahme = el.getAttribute('style') ?? '';
				neu++;
			}
			el.style.setProperty('height', 'auto', 'important');
			el.style.setProperty('max-height', 'none', 'important');
			el.style.setProperty('overflow', 'visible', 'important');
		}
		return neu;
	}, FORMULARFELDER);

/** #3516: Name des ersten Elements (ohne fixed) mit verbliebenem verborgenem senkrechtem Überlauf, sonst null. */
const verborgenerUeberlauf = (page: Page): Promise<string | null> =>
	page.evaluate((formularfelder) => {
		for (const el of Array.from(document.body.querySelectorAll<HTMLElement>('*'))) {
			if (el.matches(formularfelder)) continue;
			const cs = getComputedStyle(el);
			if (cs.position === 'fixed' || cs.overflowY === 'visible') continue;
			if (el.scrollHeight <= el.clientHeight + 1) continue;
			const klasse = typeof el.className === 'string' && el.className ? `.${el.className.trim().split(/\s+/).join('.')}` : '';
			return `${el.tagName.toLowerCase()}${el.id ? `#${el.id}` : ''}${klasse} (${el.scrollHeight} px Inhalt, ${el.clientHeight} px sichtbar)`;
		}
		return null;
	}, FORMULARFELDER);

/** #3516: wirft, wenn ein verborgener senkrechter Überlauf übrig ist (`wann`: Zeitpunkt der Prüfung). */
async function pruefeUeberlauf(page: Page, name: string, wann: string): Promise<void> {
	const rest = await verborgenerUeberlauf(page);
	if (rest !== null) throw new Error(`#3516: ${name} — verborgener Überlauf ${wann} in ${rest} lässt sich nicht aufklappen — ${VERFAELSCHT}`);
}

/** #3516: Höhenstabilität und Aufklappen im Wechsel, bis beide ruhig sind; danach Überlauf-Zusicherung. */
async function vollstaendigMachen(page: Page, name: string): Promise<void> {
	const frist = Date.now() + GRENZE_MS;
	let ruhig = false;
	for (let durchlauf = 0; durchlauf < MAX_DURCHLAEUFE; durchlauf++) {
		await warteAufRuhe(page, frist, name);
		if ((await aufklappen(page)) === 0) {
			ruhig = true;
			break;
		}
	}
	// F003: der letzte Durchlauf hat noch aufgeklappt — dessen Folgen erst ausklingen lassen.
	if (!ruhig) await warteAufRuhe(page, frist, name);
	await pruefeUeberlauf(page, name, 'vor dem Foto');
}

/** Nachkontrolle der Aufnahme: Höhe gleich Dokumenthöhe nach dem Foto (#3516), Breite gleich Viewport (#2953). */
async function pruefeMasse(page: Page, masse: { breite: number; hoehe: number }, name: string): Promise<{ breite: number; hoehe: number }> {
	// #3516: wuchs der Inhalt während des Fotos, ist das Bild weniger hoch als das Dokument.
	const dokument = await dokHoehe(page);
	if (Math.abs(masse.hoehe - dokument) > 1) {
		throw new Error(`#3516: ${name} ist ${masse.hoehe} px hoch, das Dokument nach dem Foto ${dokument} px — ${VERFAELSCHT}`);
	}
	const soll = page.viewportSize()?.width;
	if (soll === undefined) throw new Error(`#2953: ${name} — Viewport-Breite unbekannt, Bildbreite nicht prüfbar`);
	if (masse.breite !== soll) {
		throw new Error(`#2953: ${name} ist ${masse.breite} px breit statt ${soll} px (Viewport) — ${VERFAELSCHT}`);
	}
	return masse;
}

/**
 * #4034: Ganzseiten-Foto, das einen Übergangsfehler von Chromium übersteht. Unmittelbar nach einem Viewport-Wechsel
 * oder Stiländerung lieferte `Page.captureScreenshot` in der CI am 2026-12-26 in zwei verschiedenen Läufen je einen Fall
 * (AX-5 und AC-8 dieser Datei, beide direkt nach `setViewportSize`) „Unable to capture screenshot“, obwohl die Seite in 150/150 lokalen
 * Läufen und unter Volllast fehlerfrei fotografierbar war. Deshalb: erst zwei gezeichnete Bilder abwarten, dann
 * fotografieren; scheitert es trotzdem genau mit dieser Meldung, einmal nach erneutem Abwarten wiederholen und das
 * laut protokollieren. Jede andere Meldung und jeder zweite Fehlschlag wirft unverändert, an den Zusicherungen ändert sich nichts.
 */
export async function fotografiere(page: Page, optionen: { path?: string } = {}): Promise<Buffer> {
	const frames = (): Promise<void> => page.evaluate(() => new Promise<void>((ok) => requestAnimationFrame(() => requestAnimationFrame(() => ok()))));
	await frames();
	try {
		return await page.screenshot({ ...optionen, fullPage: true });
	} catch (fehler) {
		if (!String(fehler).includes('Unable to capture screenshot')) throw fehler;
		console.warn(`#4034: Page.captureScreenshot schlug einmal fehl (${String(fehler).split('\n')[0]}) — wiederhole nach zwei Bildern`);
		await frames();
		return await page.screenshot({ ...optionen, fullPage: true });
	}
}

/** Ganzseitenaufnahme trotz `.h-screen`/`main.overflow-auto`: nur zur Aufnahmezeit aufheben, danach exakt zurück. */
export async function ganzseite(page: Page, datei: string): Promise<{ breite: number; hoehe: number }> {
	try {
		// Innerhalb des try: bricht dieser Schritt mittendrin ab, nimmt das finally jede schon gesetzte Änderung zurück
		// (der Marker wird je Element vor der ersten Stiländerung gesetzt).
		await page.evaluate((formularfelder) => {
			// F004: Chromium schreibt beim fullPage-Foto das style-Attribut einer textarea selbst um (fehlendes
			// wird zu "", `width:200px` zu `width: 200px;`; per Sonde mit bloßem page.screenshot belegt). Damit
			// auch Formularfelder danach exakt ihren Ursprungs-Stil tragen, wird er vorab gesichert (JSON wie #3013).
			for (const el of Array.from(document.body.querySelectorAll<HTMLElement>(formularfelder))) {
				el.dataset.gzAufnahmeFeld = JSON.stringify(el.getAttribute('style'));
			}
			const ziele = [document.documentElement, document.body, ...Array.from(document.querySelectorAll<HTMLElement>('.h-screen, main'))];
			for (const el of ziele) {
				el.dataset.gzAufnahme = el.getAttribute('style') ?? '';
				el.style.setProperty('height', 'auto', 'important');
				el.style.setProperty('max-height', 'none', 'important');
				el.style.setProperty('overflow', 'visible', 'important');
				el.style.setProperty('min-width', '0', 'important');
			}
			// #3013: fest positionierte Elemente nach berechnetem Stil (keine Selektorliste) ausblenden.
			// Nach dem Rahmen-Block, damit die Wiederherstellung LIFO erst diesen Marker, dann `data-gz-aufnahme` löst.
			for (const el of Array.from(document.body.querySelectorAll<HTMLElement>('*'))) {
				if (getComputedStyle(el).position !== 'fixed') continue;
				// JSON hält „kein style-Attribut" (null) und leeres style ("") auseinander.
				el.dataset.gzAufnahmeFixed = JSON.stringify(el.getAttribute('style'));
				el.style.setProperty('visibility', 'hidden', 'important');
			}
		}, FORMULARFELDER);
		const name = path.basename(datei);
		await vollstaendigMachen(page, name);
		const bild = await fotografiere(page, { path: datei });
		const masse = await pruefeMasse(page, pngMasse(bild), name);
		// F005: Inhalt, der während des Fotos in ein verborgenes Element nachlud, ändert die Dokumenthöhe nicht.
		await pruefeUeberlauf(page, name, 'nach dem Foto');
		return masse;
	} finally {
		await page.evaluate(() => {
			// Zuerst #3013 (zuletzt gesetzt), dann die Rahmen-Stile: so endet ein Element mit beiden Markern exakt im Ursprung.
			for (const el of Array.from(document.querySelectorAll<HTMLElement>('[data-gz-aufnahme-fixed]'))) {
				const alt = JSON.parse(el.dataset.gzAufnahmeFixed ?? 'null') as string | null;
				if (alt === null) el.removeAttribute('style');
				else el.setAttribute('style', alt);
				delete el.dataset.gzAufnahmeFixed;
			}
			for (const el of Array.from(document.querySelectorAll<HTMLElement>('[data-gz-aufnahme]'))) {
				const alt = el.dataset.gzAufnahme ?? '';
				if (alt) el.setAttribute('style', alt);
				else el.removeAttribute('style');
				delete el.dataset.gzAufnahme;
			}
			// F004: Formularfelder (Marker vor allen anderen gesetzt, also Ursprungs-Stil) zuletzt.
			for (const el of Array.from(document.querySelectorAll<HTMLElement>('[data-gz-aufnahme-feld]'))) {
				const alt = JSON.parse(el.dataset.gzAufnahmeFeld ?? 'null') as string | null;
				if (alt === null) el.removeAttribute('style');
				else el.setAttribute('style', alt);
				delete el.dataset.gzAufnahmeFeld;
			}
		});
	}
}
