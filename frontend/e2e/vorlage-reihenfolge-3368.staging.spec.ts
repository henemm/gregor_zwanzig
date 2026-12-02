// Staging-Abnahme Issue #3368 — „Vorlage übernehmen“ und „Zurücksetzen“ im Hub, Reiter Wetter, übernehmen
// auch die REIHENFOLGE der Vorlage, wenn das Abo schon eine eigene Metrik-Liste mit anderer Folge hat
// (Spec docs/specs/modules/fix_3368_vorlage_reihenfolge.md, AC-1, AC-2, AC-6).
//
// Messaufbau: jeder Fall legt sein Wegwerf-Abo per API an (Präfix E2E-GZ-3368-) mit einer eigenen Liste in der
// UMGEKEHRTEN Folge der Ziel-Vorlage. Dann echter Klick im Hub („Vorlage übernehmen“ über Picker → Option →
// Bestätigen bzw. „Zurücksetzen“), Warten auf den Schreibvorgang des Reiters, Zurücklesen des gespeicherten
// Stands per GET (Login-Cookie des Setup-Projekts). Geprüft wird die Folge der Vorlagen-Größen im gespeicherten
// Stand: Trip `display_config.metrics[]` (Listenfolge UND Folge nach `order`, nach der die Mail sortiert, mit
// `bucket: primary`), Orts-Vergleich `display_config.active_metrics`. Abgeleitete Kind-Größen und im Kontext nicht
// ausgebbare Größen fallen aus dem Vergleich heraus (Schnittmenge mit der Vorlage). Sprachunabhängig: nur testids
// und API. Aufräumen je Fall im finally, dazu ein Sammel-Aufräumen nach Präfix in afterAll (Reste abgebrochener Läufe).
//
//   ssh henemm-pruefen spec-run playwright.3368-vorlage-reihenfolge.staging.config.ts e2e/vorlage-reihenfolge-3368.staging.spec.ts [--lang en]

import { test, expect, type APIRequestContext, type Locator, type Page } from '@playwright/test';
import { assertNotProdBaseURL } from './prodUrlGuard';
import { cleanupTracked, createTestLocation, seedHub, type HubKind, type SeededHub } from './helpers';
import {
	DESKTOP, WT, aktiveDerVorlage, oeffneWetter, seedWetter, stand, vorlageImReiterWaehlen, vorlagen, warteAufSpeichern, type Json
} from './s3a2794-teil3.helpers';
import { DERIVED_METRIC_RULES } from '../src/lib/components/trip-detail/metricsEditor.ts';

test.describe.configure({ mode: 'serial' });

const PRAEFIX = 'E2E-GZ-3368-';
const START_VORLAGE = 'alpen-trekking';
const einName = (k: string) => `${PRAEFIX}${k}-${Date.now().toString(36)}`;

test.beforeAll(() => {
	assertNotProdBaseURL(process.env.GZ_SVELTE_BASE ?? 'https://staging.gregor20.henemm.com');
});

/** Ziel-Vorlage: eine Systemvorlage ≠ Startvorlage mit genügend aktiven Größen (bevorzugt skitouren, radtour). */
async function zielVorlage(request: APIRequestContext): Promise<{ id: string; folge: string[] }> {
	const alle = await vorlagen(request);
	const kandidaten = ['skitouren', 'radtour', ...Object.keys(alle)];
	const id = kandidaten.find((k) => k !== START_VORLAGE && alle[k] && aktiveDerVorlage(alle[k]).length >= 4);
	expect(id, 'Messaufbau: keine zweite Systemvorlage mit ≥4 aktiven Größen').toBeTruthy();
	return { id: id!, folge: aktiveDerVorlage(alle[id!]) };
}

const istKind = (id: string) => DERIVED_METRIC_RULES.some((r) => r.child === id);
const hatKinder = (id: string) => DERIVED_METRIC_RULES.some((r) => r.parent === id);

/** Trip: gewählte Größen in Listenfolge und in Folge nach `order` (Mail), dazu die Einträge selbst. */
function tripFolgen(s: Json): { liste: string[]; mail: string[]; eintraege: Json[] } {
	const eintraege = ((s.display_config?.metrics ?? []) as Json[]).filter((m) => m && m.enabled !== false);
	const liste = [...new Set(eintraege.map((m) => m.metric_id as string))];
	const mail = [
		...new Set(
			eintraege
				.map((m, i) => ({ m, i }))
				.sort((a, b) => (a.m.order ?? Infinity) - (b.m.order ?? Infinity) || a.i - b.i)
				.map(({ m }) => m.metric_id as string)
		)
	];
	return { liste, mail, eintraege };
}

/** Orts-Vergleich: Größen der `active_metrics` in Listenfolge (Auswertungen einer Größe einmal gezählt). */
function vergleichFolge(s: Json): string[] {
	const roh = (s.display_config?.active_metrics ?? []) as Json[];
	return [...new Set(roh.map((m) => (typeof m === 'string' ? m : m.metric_id) as string))];
}

/** Schnittmenge mit der Vorlage: [gespeicherte Folge, erwartete Vorlagen-Folge]. */
function gegenVorlage(gespeichert: string[], vorlage: string[]): [string[], string[]] {
	return [gespeichert.filter((id) => vorlage.includes(id)), vorlage.filter((id) => gespeichert.includes(id))];
}

/** Startet das Warten auf den Schreibvorgang des Reiters VOR der Aktion, führt sie aus, wartet auf HTTP ok. */
async function mitSpeichern(page: Page, kind: HubKind, id: string, aktion: () => Promise<void>): Promise<void> {
	const speichern = warteAufSpeichern(page, kind, id);
	await aktion();
	await speichern;
}

async function pruefeTripInVorlagenFolge(page: Page, id: string, vorlage: string[], ac: string): Promise<void> {
	const { liste, mail, eintraege } = tripFolgen(await stand(page.request, 'route', id));
	const [listeIst, soll] = gegenVorlage(liste, vorlage);
	expect(soll.length, `${ac}: zu wenige Vorlagen-Größen gespeichert`).toBeGreaterThanOrEqual(3);
	expect(listeIst, `${ac}: gespeicherte Folge (metrics[]) nicht in Vorlagen-Folge`).toEqual(soll);
	expect(gegenVorlage(mail, vorlage)[0], `${ac}: Folge nach order (Mail) nicht in Vorlagen-Folge`).toEqual(soll);
	for (const e of eintraege.filter((m) => vorlage.includes(m.metric_id))) {
		expect(e.bucket, `${ac}: ${e.metric_id} ohne bucket primary`).toBe('primary');
		expect(typeof e.order, `${ac}: ${e.metric_id} ohne order`).toBe('number');
	}
}

test.afterAll(async ({ request }) => {
	// Sammel-Aufräumen: alles mit Präfix E2E-GZ-3368- (auch Reste abgebrochener Läufe), Abos vor Orten.
	await cleanupTracked(request);
	for (const pfad of ['/api/compare/presets', '/api/trips', '/api/locations']) {
		const r = await request.get(pfad).catch(() => null);
		if (!r || !r.ok()) continue;
		const liste = (await r.json().catch(() => [])) as Json;
		for (const o of Array.isArray(liste) ? liste : []) {
			if (typeof o?.name === 'string' && o.name.startsWith(PRAEFIX) && o.id) {
				const d = await request.delete(`${pfad}/${o.id}`).catch(() => null);
				if (d && !d.ok() && d.status() !== 404) console.error(`[e2e-cleanup-3368] DELETE ${pfad}/${o.id} -> HTTP ${d.status()}`);
			}
		}
	}
});

test('AC-1 (Trip): „Vorlage übernehmen“ bei eigener Liste speichert die Vorlagen-Folge', async ({ page }) => {
	await page.setViewportSize(DESKTOP);
	const ziel = await zielVorlage(page.request);
	const eigene = [...ziel.folge].reverse();
	const hub = await seedWetter(page.request, 'route', { vorlageId: START_VORLAGE, auswahl: eigene, extra: { name: einName('ac1-trip') } });
	try {
		const vorher = tripFolgen(await stand(page.request, 'route', hub.id)).liste;
		const [vorherIst, soll] = gegenVorlage(vorher, ziel.folge);
		expect(soll.length, 'AC-1 Messaufbau: zu wenige Größen').toBeGreaterThanOrEqual(3);
		expect(vorherIst, 'AC-1 Messaufbau: eigene Liste hat schon die Vorlagen-Folge').not.toEqual(soll);

		await oeffneWetter(page, 'route', hub.id);
		await mitSpeichern(page, 'route', hub.id, () => vorlageImReiterWaehlen(page, ziel.id));

		await pruefeTripInVorlagenFolge(page, hub.id, ziel.folge, 'AC-1');
	} finally {
		await hub.aufraeumen();
	}
});

test('AC-6 (Trip): Klick auf „Zurücksetzen“ bei eigener Liste speichert die Vorlagen-Folge', async ({ page }) => {
	await page.setViewportSize(DESKTOP);
	const ziel = await zielVorlage(page.request);
	// Vorlage gilt schon; eigene Liste in umgekehrter Folge, eine schlichte Größe fehlt (Abweichung, damit
	// „Zurücksetzen“ angeboten wird). Ohne Kind-Bezug, damit das Fehlen keine weiteren Größen mitzieht.
	const weg = [...ziel.folge].reverse().find((id) => !istKind(id) && !hatKinder(id));
	expect(weg, 'AC-6 Messaufbau: keine Größe ohne Kind-Bezug in der Vorlage').toBeTruthy();
	const eigene = [...ziel.folge].reverse().filter((id) => id !== weg);
	const hub = await seedWetter(page.request, 'route', { vorlageId: ziel.id, auswahl: eigene, extra: { name: einName('ac6-trip') } });
	try {
		const vorher = tripFolgen(await stand(page.request, 'route', hub.id)).liste;
		const [vorherIst, soll] = gegenVorlage(vorher, ziel.folge);
		expect(soll.length, 'AC-6 Messaufbau: zu wenige Größen').toBeGreaterThanOrEqual(3);
		expect(vorherIst, 'AC-6 Messaufbau: eigene Liste hat schon die Vorlagen-Folge').not.toEqual(soll);

		const reiter: Locator = await oeffneWetter(page, 'route', hub.id);
		const zuruecksetzen = reiter.getByTestId(WT.zuruecksetzen);
		await expect(zuruecksetzen, 'AC-6 Messaufbau: „Zurücksetzen“ nicht angeboten').toBeVisible();
		await mitSpeichern(page, 'route', hub.id, () => zuruecksetzen.click());

		await pruefeTripInVorlagenFolge(page, hub.id, ziel.folge, 'AC-6');
		const nachher = tripFolgen(await stand(page.request, 'route', hub.id)).liste;
		expect(nachher, 'AC-6: zurückgesetzte Größe fehlt weiter').toContain(weg);
	} finally {
		await hub.aufraeumen();
	}
});

test('AC-2 (Orts-Vergleich): „Vorlage übernehmen“ bei eigener active_metrics-Liste speichert die Vorlagen-Folge', async ({ page }) => {
	await page.setViewportSize(DESKTOP);
	const ziel = await zielVorlage(page.request);
	const eigene = [...ziel.folge].reverse();
	const orte: string[] = [];
	let hub: SeededHub | null = null;
	try {
		for (let i = 0; i < 2; i++) {
			orte.push((await createTestLocation(page.request, { name: einName(`ort${i}`), lat: 47.1 + i * 0.1, lon: 11.2 + i * 0.1 })).id);
		}
		hub = await seedHub(page.request, 'vergleich', {
			extra: {
				name: einName('ac2-vergleich'),
				location_ids: orte,
				display_config: {
					ampel: { template: START_VORLAGE },
					active_metrics: eigene.map((metric_id) => ({ metric_id, aggregation: 'max' }))
				}
			}
		});
		const id = hub.id;

		// Messaufbau gegen die Größen, die der Vergleich als Zeilen zeigt (eigener Katalog).
		const reiter = await oeffneWetter(page, 'vergleich', id);
		const zeilen = await reiter
			.locator('.wt-zeile[data-testid^="wetter-zeile-"]')
			.evaluateAll((els) => els.map((e) => (e.getAttribute('data-testid') ?? '').replace(/^wetter-zeile-/, '')));
		const vorlageImVergleich = ziel.folge.filter((m) => zeilen.includes(m));
		expect(vorlageImVergleich.length, 'AC-2 Messaufbau: zu wenige Vorlagen-Größen im Vergleich').toBeGreaterThanOrEqual(3);
		const [vorherIst, sollVorher] = gegenVorlage(vergleichFolge(await stand(page.request, 'vergleich', id)), vorlageImVergleich);
		expect(vorherIst, 'AC-2 Messaufbau: eigene Liste hat schon die Vorlagen-Folge').not.toEqual(sollVorher);

		await mitSpeichern(page, 'vergleich', id, () => vorlageImReiterWaehlen(page, ziel.id));

		const [ist, soll] = gegenVorlage(vergleichFolge(await stand(page.request, 'vergleich', id)), ziel.folge);
		expect(soll.length, 'AC-2: zu wenige Vorlagen-Größen gespeichert').toBeGreaterThanOrEqual(3);
		expect(ist, 'AC-2: gespeicherte active_metrics nicht in Vorlagen-Folge').toEqual(soll);
	} finally {
		if (hub) await hub.aufraeumen();
		for (const o of orte) await page.request.delete(`/api/locations/${o}`).catch(() => {});
	}
});
