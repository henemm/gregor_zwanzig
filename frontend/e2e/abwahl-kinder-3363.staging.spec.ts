// Staging-Abnahme Issue #3363 — „−“ an Temperatur/gefühlter Temperatur nimmt die mitgelaufenen
// abgeleiteten Größen mit (Spec docs/specs/bugfix/bug_3363_abgeleitete_mit_abwaehlen.md, AC-1 bis AC-4).
//
// Jeder Fall legt sein eigenes Wegwerf-Objekt per API an (Präfix E2E-GZ-, eindeutiger Lauf-Suffix aus seedHub)
// und räumt es im finally wieder ab; Bestandsdaten werden nicht angefasst. Geprüft wird sprachunabhängig über
// testids (Zeilen des Reiters Wetter, auch nach Neuladen) und den gespeicherten Stand per GET. Die Mail folgt
// der gespeicherten Auswahl (Kerntest p5c mit echter Python-Ausgabe), daher kein Mailversand.
//
//   ssh henemm-pruefen spec-run playwright.3363-abwahl-kinder.staging.config.ts e2e/abwahl-kinder-3363.staging.spec.ts [--lang en]

import { test, expect, type Locator, type Page } from '@playwright/test';
import { assertNotProdBaseURL } from './prodUrlGuard';
import type { HubKind } from './helpers';
import {
	DESKTOP, WT, aktiveDerVorlage, auswahlImStand, oeffneWetter, seedWetter, stand, vorlagen, warteAufSpeichern, type Json
} from './s3a2794-teil3.helpers';

test.describe.configure({ mode: 'serial' });

const VORLAGE = 'alpen-trekking';
const TEMP = ['temperature', 'temperature_night', 'temperature_day_low', 'temperature_day_high'];
const GEFUEHLT = ['wind_chill', 'wind_chill_night', 'wind_chill_day_low', 'wind_chill_day_high'];

/** Reihenfolge der Auswahl im gespeicherten Abo (Trip: metrics[] enabled, Vergleich: active_metrics). */
function reihenfolge(kind: HubKind, s: Json): string[] {
	const dc = s.display_config ?? {};
	const ids =
		kind === 'route'
			? ((dc.metrics ?? []) as Json[]).filter((m) => m.enabled !== false).map((m) => m.metric_id)
			: ((dc.active_metrics ?? []) as Json[]).map((m) => (typeof m === 'string' ? m : m.metric_id));
	return [...new Set(ids)] as string[];
}

/** Grundauswahl der Vorlage ohne Temperatur- und Gefühlt-Familie (damit „+“ sie frisch hinzufügt). */
async function grundauswahl(page: Page): Promise<string[]> {
	const v = (await vorlagen(page.request))[VORLAGE];
	expect(v, `Vorlage ${VORLAGE} fehlt in /api/templates`).toBeTruthy();
	const basis = aktiveDerVorlage(v).filter((id) => !TEMP.includes(id) && !GEFUEHLT.includes(id));
	expect(basis.length, 'Messaufbau: Grundauswahl leer').toBeGreaterThan(1);
	return basis;
}

async function zeilenDa(reiter: Locator, ids: string[]): Promise<void> {
	for (const id of ids) await expect(reiter.getByTestId(WT.zeile(id)), `Zeile ${id} fehlt`).toBeVisible();
}
async function zeilenWeg(reiter: Locator, ids: string[]): Promise<void> {
	for (const id of ids) await expect(reiter.getByTestId(WT.zeile(id)), `Zeile ${id} noch da`).toHaveCount(0);
}

/** IDs der Metrik-Zeilen des Reiters in Anzeigereihenfolge. */
async function zeilenIds(reiter: Locator): Promise<string[]> {
	const ids = await reiter.locator('.wt-zeile[data-testid^="wetter-zeile-"]').evaluateAll((els) => els.map((e) => e.getAttribute('data-testid') ?? ''));
	return ids.map((t) => t.replace(/^wetter-zeile-/, ''));
}

/** Klick und Warten auf den erfolgreichen Schreibvorgang des Reiters. */
async function klickUndSpeichern(page: Page, kind: HubKind, id: string, knopf: Locator): Promise<void> {
	const speichern = warteAufSpeichern(page, kind, id);
	await knopf.click();
	await speichern;
}

test.beforeAll(() => {
	assertNotProdBaseURL(process.env.GZ_SVELTE_BASE ?? 'https://staging.gregor20.henemm.com');
});

test('AC-1 (Trip): „+“ Temperatur bringt Nacht-Tiefst/Tagestief/Tageshoch direkt dahinter, „−“ nimmt alle vier, auch nach Neuladen', async ({ page }) => {
	await page.setViewportSize(DESKTOP);
	const basis = await grundauswahl(page);
	const hub = await seedWetter(page.request, 'route', { vorlageId: VORLAGE, auswahl: basis });
	try {
		let reiter = await oeffneWetter(page, 'route', hub.id);
		await zeilenWeg(reiter, TEMP);

		await klickUndSpeichern(page, 'route', hub.id, reiter.getByTestId(WT.plus('temperature')));
		await zeilenDa(reiter, TEMP);
		let folge = reihenfolge('route', await stand(page.request, 'route', hub.id));
		expect(folge.slice(-4), 'AC-1 Messaufbau: Kinder nicht direkt hinter Temperatur').toEqual(TEMP);

		await klickUndSpeichern(page, 'route', hub.id, reiter.getByTestId(WT.entfernen('temperature')));
		await zeilenWeg(reiter, TEMP);
		const s = await stand(page.request, 'route', hub.id);
		folge = reihenfolge('route', s);
		for (const id of TEMP) expect(auswahlImStand('route', s), `AC-1: ${id} nach „−“ noch gespeichert`).not.toContain(id);
		expect(folge, 'AC-1: übrige Auswahl verändert').toEqual(basis);

		reiter = await oeffneWetter(page, 'route', hub.id);
		await zeilenWeg(reiter, TEMP);
		await zeilenDa(reiter, basis);
	} finally {
		await hub.aufraeumen();
	}
});

test('AC-2 (Trip): Nacht-Tiefst einzeln vor Temperatur bleibt nach „−“ an Temperatur', async ({ page }) => {
	await page.setViewportSize(DESKTOP);
	const basis = await grundauswahl(page);
	const auswahl = ['temperature_night', ...basis, 'temperature', 'temperature_day_low', 'temperature_day_high'];
	const hub = await seedWetter(page.request, 'route', { vorlageId: VORLAGE, auswahl });
	try {
		let reiter = await oeffneWetter(page, 'route', hub.id);
		await zeilenDa(reiter, TEMP);

		await klickUndSpeichern(page, 'route', hub.id, reiter.getByTestId(WT.entfernen('temperature')));
		await zeilenDa(reiter, ['temperature_night']);
		await zeilenWeg(reiter, ['temperature', 'temperature_day_low', 'temperature_day_high']);
		const s = await stand(page.request, 'route', hub.id);
		expect(reihenfolge('route', s), 'AC-2: gespeicherte Auswahl').toEqual(['temperature_night', ...basis]);

		reiter = await oeffneWetter(page, 'route', hub.id);
		await zeilenDa(reiter, ['temperature_night', ...basis]);
		await zeilenWeg(reiter, ['temperature', 'temperature_day_low', 'temperature_day_high']);
	} finally {
		await hub.aufraeumen();
	}
});

test('AC-3 (Trip): „−“ an gefühlter Temperatur nimmt die mitgelaufenen Kinder mit, das einzeln umgezogene bleibt', async ({ page }) => {
	await page.setViewportSize(DESKTOP);
	const basis = await grundauswahl(page);
	const hub = await seedWetter(page.request, 'route', { vorlageId: VORLAGE, auswahl: ['wind_chill_night', ...basis] });
	const mitgelaufen = ['wind_chill', 'wind_chill_day_low', 'wind_chill_day_high'];
	try {
		let reiter = await oeffneWetter(page, 'route', hub.id);
		await zeilenDa(reiter, ['wind_chill_night']);
		await zeilenWeg(reiter, mitgelaufen);

		await klickUndSpeichern(page, 'route', hub.id, reiter.getByTestId(WT.plus('wind_chill')));
		await zeilenDa(reiter, GEFUEHLT);
		let folge = reihenfolge('route', await stand(page.request, 'route', hub.id));
		expect(folge, 'AC-3 Messaufbau: „+“ gefühlte Temperatur').toEqual(['wind_chill_night', ...basis, ...mitgelaufen]);

		await klickUndSpeichern(page, 'route', hub.id, reiter.getByTestId(WT.entfernen('wind_chill')));
		await zeilenDa(reiter, ['wind_chill_night']);
		await zeilenWeg(reiter, mitgelaufen);
		folge = reihenfolge('route', await stand(page.request, 'route', hub.id));
		expect(folge, 'AC-3: gespeicherte Auswahl').toEqual(['wind_chill_night', ...basis]);

		reiter = await oeffneWetter(page, 'route', hub.id);
		await zeilenDa(reiter, ['wind_chill_night', ...basis]);
		await zeilenWeg(reiter, mitgelaufen);
	} finally {
		await hub.aufraeumen();
	}
});

test('AC-4 (Orts-Vergleich): „−“ an Temperatur entfernt nur die Temperatur', async ({ page }) => {
	await page.setViewportSize(DESKTOP);
	const basis = await grundauswahl(page);
	const auswahl = [...basis.slice(0, 1), 'temperature', ...basis.slice(1)];
	const hub = await seedWetter(page.request, 'vergleich', { vorlageId: VORLAGE, auswahl });
	try {
		let reiter = await oeffneWetter(page, 'vergleich', hub.id);
		await zeilenDa(reiter, ['temperature']);
		// Zeilen vor dem Klick (der Vergleich zeigt nur Größen seines Katalogs als Zeilen).
		const vorher = await zeilenIds(reiter);
		expect(vorher, 'AC-4 Messaufbau: zu wenige Zeilen').toContain('temperature');
		expect(vorher.length, 'AC-4 Messaufbau: zu wenige Zeilen').toBeGreaterThan(2);
		const rest = vorher.filter((id) => id !== 'temperature');

		await klickUndSpeichern(page, 'vergleich', hub.id, reiter.getByTestId(WT.entfernen('temperature')));
		await zeilenWeg(reiter, ['temperature']);
		expect(await zeilenIds(reiter), 'AC-4: mehr als die Temperatur entfernt').toEqual(rest);
		const nachher = reihenfolge('vergleich', await stand(page.request, 'vergleich', hub.id));
		expect(nachher, 'AC-4: Temperatur noch gespeichert').not.toContain('temperature');
		for (const id of rest) expect(nachher, `AC-4: ${id} mit entfernt`).toContain(id);

		reiter = await oeffneWetter(page, 'vergleich', hub.id);
		await zeilenWeg(reiter, ['temperature']);
		expect(await zeilenIds(reiter), 'AC-4: nach Neuladen').toEqual(rest);
	} finally {
		await hub.aufraeumen();
	}
});
