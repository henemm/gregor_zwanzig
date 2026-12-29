// E2E — Issue #4127 (PWA-05, Epic #4125): Frische Daten bei Rueckkehr in die App.
//
// Fertig, wenn bei Rueckkehr neue Daten von selbst kommen, ohne Neuladen und ohne
// beim Tippen zu stoeren. Der Browser-Test belegt es an der Orte-Liste:
//   AC-1  Aenderung von aussen (zweiter Zugriff auf dieselben Daten) erscheint nach
//         Rueckkehr (visibilitychange/focus) ohne Neuladen der Seite.
//   AC-2  Steht der Nutzer in einem Feld, bleibt die Anzeige stehen; sie wird erst
//         nach dem Verlassen des Felds nachgezogen.
//   AC-3  Ohne Aenderung wird nichts neu geladen (nur der Stand-Abruf laeuft).
//
// Regeln: keine Uhr-Wartezeiten (gewartet wird auf die Antwort des Stand-Abrufs und
// auf sichtbare Folgen), Daten tragen das Praefix E2E-GZ- und werden geraeumt.

import { test, expect, type Page } from '@playwright/test';
import { cleanupTracked, createTestComparePreset, createTestLocation, createTestTrip } from './helpers';

test.afterEach(async ({ page }) => {
	await cleanupTracked(page.request);
});

/** Wartet auf die naechste Antwort des Stand-Abrufs (Beleg: die Rueckkehr hat nachgefragt). */
function standAntwort(page: Page) {
	return page.waitForResponse(
		(r) => new URL(r.url()).pathname === '/api/stand' && r.request().method() === 'GET'
	);
}

/** Simuliert die Rueckkehr in die App (Browser meldet Fokus und Sichtbarkeit). */
async function rueckkehr(page: Page) {
	await page.evaluate(() => {
		window.dispatchEvent(new Event('focus'));
		document.dispatchEvent(new Event('visibilitychange'));
	});
}

async function seiteOeffnen(page: Page, pfad = '/locations') {
	const ersterStand = standAntwort(page);
	await page.goto(pfad);
	await ersterStand; // Ausgangsstand ist geholt, der Baustein laeuft
	// Marke: ueberlebt nur, solange die Seite nicht neu geladen wird.
	await page.evaluate(() => {
		(window as unknown as { __ohneNeuladen: boolean }).__ohneNeuladen = true;
	});
}

test('AC-1: Aenderung von aussen erscheint bei Rueckkehr, ohne Neuladen der Seite', async ({ page }) => {
	await seiteOeffnen(page);
	const neu = await createTestLocation(page.request); // zweiter Zugriff auf dieselben Daten
	await expect(page.getByText(neu.name)).toHaveCount(0); // Anzeige ist noch der alte Stand

	const antwort = standAntwort(page);
	await rueckkehr(page);
	await antwort;

	await expect(page.getByText(neu.name).first()).toBeVisible();
	expect(await page.evaluate(() => (window as unknown as { __ohneNeuladen?: boolean }).__ohneNeuladen)).toBe(true);
});

test('AC-2: beim Tippen bleibt die Anzeige stehen und zieht nach dem Verlassen des Felds nach', async ({
	page
}) => {
	await seiteOeffnen(page);
	const suche = page.getByRole('textbox').first();
	await suche.focus();
	const neu = await createTestLocation(page.request);

	const antwort = standAntwort(page);
	await rueckkehr(page);
	await antwort; // der Dienst hat Neues gemeldet, die Seite hielt es zurueck
	await expect(suche).toBeFocused();
	await expect(page.getByText(neu.name)).toHaveCount(0);

	await suche.blur();
	await expect(page.getByText(neu.name).first()).toBeVisible();
	expect(await page.evaluate(() => (window as unknown as { __ohneNeuladen?: boolean }).__ohneNeuladen)).toBe(true);
});

test('AC-3: ohne Aenderung wird nichts neu geladen', async ({ page }) => {
	await seiteOeffnen(page);
	let datenAbrufe = 0;
	page.on('request', (r) => {
		if (r.url().includes('__data.json')) datenAbrufe++;
	});
	const antwort = standAntwort(page);
	await rueckkehr(page);
	await antwort;
	// Ein Nachweis durch Gegenprobe: eine echte Aenderung danach loest genau dann Laden aus.
	expect(datenAbrufe).toBe(0);
});

test('AC-4: auch Trip-Liste und Trip-Detail ziehen bei Rueckkehr nach', async ({ page }) => {
	await seiteOeffnen(page, '/trips');
	const trip = await createTestTrip(page.request);
	await rueckkehr(page);
	await expect(page.getByText(trip.name).filter({ visible: true }).first()).toBeVisible();

	await seiteOeffnen(page, `/trips/${trip.id}`);
	const antwort = await page.request.get(`/api/trips/${trip.id}`);
	const neuerName = `${trip.name}-neu`;
	const etag = antwort.headers()['etag'];
	const geaendert = await page.request.put(`/api/trips/${trip.id}`, {
		data: { ...(await antwort.json()), name: neuerName },
		headers: etag ? { 'If-Match': etag } : {}
	});
	expect(geaendert.ok()).toBe(true);
	await rueckkehr(page);
	await expect(page.getByText(neuerName).filter({ visible: true }).first()).toBeVisible();
	expect(await page.evaluate(() => (window as unknown as { __ohneNeuladen?: boolean }).__ohneNeuladen)).toBe(true);
});

test('AC-5: auch die Vergleichs-Liste zieht bei Rueckkehr nach', async ({ page }) => {
	const ort1 = await createTestLocation(page.request);
	const ort2 = await createTestLocation(page.request);
	await seiteOeffnen(page, '/compare');
	const vergleich = await createTestComparePreset(page.request, { locationIds: [ort1.id, ort2.id] });
	await rueckkehr(page);
	await expect(page.getByText(vergleich.name).filter({ visible: true }).first()).toBeVisible();
});
