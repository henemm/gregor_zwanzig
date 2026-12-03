// Staging-Nachweis Issue #2935 — Neuanlage: Schalter „Amtliche Warnungen“ und Briefing stimmen überein.
// Spec: docs/specs/fast/fix-2935-amtliche-warnungen-neuanlage.md (AC-1..AC-4).
//
// Gemeldet: nach der Neuanlage stand official_warnings.enabled=false und official_alerts_enabled
// blieb leer; der Reiter Wetter zeigte „aus“, das Briefing holte die Warnungen trotzdem.
// Der Test legt Trip und Orts-Briefing über die normale API des Prüfkontos an, OHNE Angaben zu
// amtlichen Warnungen (official_alerts_enabled / official_warnings / official_alert_triggers_enabled
// fehlen im Rumpf), liest sie zurück und prüft den Reiter Wetter. Nur testids (Lauf DE und EN),
// kein Mock, kein page.route, nur Staging. Abräumen im finally und Nachweis „weg“ per GET;
// zusätzlich unabhängige Aufräum-Kontrolle über die Listen als letzter Test.

import { test, expect, type APIRequestContext } from '@playwright/test';
import { assertNotProdBaseURL } from './prodUrlGuard';
import { E2E_TEST_PREFIX } from './helpers';
import { WT, oeffneWetter } from './s3a2794-teil3.helpers';

type Warnfelder = { official_alerts_enabled?: boolean; official_warnings?: { enabled?: boolean } | null };

const suffix = () => `${Date.now()}-${Math.floor(Math.random() * 1_000_000)}`;

async function lies(request: APIRequestContext, pfad: string): Promise<Warnfelder> {
	const res = await request.get(pfad);
	expect(res.ok(), `GET ${pfad} HTTP ${res.status()}`).toBeTruthy();
	return (await res.json()) as Warnfelder;
}

/** Beide Felder gesetzt und gleich (true) — die Regel, die Editor und Briefing gemeinsam lesen. */
function pruefeBeideAn(stand: Warnfelder, was: string): void {
	console.log(
		`[#2935] ${was}: official_alerts_enabled=${stand.official_alerts_enabled}, ` +
			`official_warnings=${JSON.stringify(stand.official_warnings)}`
	);
	expect(stand.official_alerts_enabled, `${was}: official_alerts_enabled`).toBe(true);
	expect(stand.official_warnings?.enabled, `${was}: official_warnings.enabled`).toBe(true);
}

/** AC-4: abräumen und belegen, dass das Objekt weg ist. */
async function raeumeAb(request: APIRequestContext, pfad: string): Promise<void> {
	const del = await request.delete(pfad);
	console.log(`[#2935] DELETE ${pfad} -> HTTP ${del.status()}`);
	expect([200, 204, 404], `DELETE ${pfad}`).toContain(del.status());
	const nach = await request.get(pfad);
	expect(nach.status(), `GET ${pfad} nach dem Abräumen`).toBe(404);
}

test.beforeEach(async ({ baseURL }) => {
	assertNotProdBaseURL(baseURL ?? '');
});

test('#2935 AC-1/AC-2/AC-4: neuer Trip — beide Felder an, Schalter im Reiter Wetter an', async ({
	page,
	request
}) => {
	const s = suffix();
	const id = `e2e-gz-2935-${s}`;
	const pfad = `/api/trips/${id}`;
	let angelegt = false;
	try {
		const res = await request.post('/api/trips', {
			data: {
				id,
				name: `${E2E_TEST_PREFIX}2935-Trip-${s}`,
				region: 'Korsika',
				stages: [
					{
						id: 's1',
						name: 'Tag 1',
						date: '2027-08-01',
						waypoints: [
							{ id: 'a', name: 'a', lat: 42.0, lon: 9.0, elevation_m: 800 },
							{ id: 'b', name: 'b', lat: 42.04, lon: 9.0, elevation_m: 1200 }
						]
					}
				]
			}
		});
		expect(res.ok(), `POST /api/trips HTTP ${res.status()} — ${await res.text()}`).toBeTruthy();
		angelegt = true;

		// AC-1: gespeicherter Stand, den das Briefing liest.
		pruefeBeideAn(await lies(request, pfad), 'Trip');

		// AC-2: Reiter Wetter zeigt denselben Stand.
		const reiter = await oeffneWetter(page, 'route', id);
		await expect(reiter.getByTestId(WT.warnungen), 'Schalter Amtliche Warnungen').toHaveAttribute(
			'aria-checked',
			'true'
		);
	} finally {
		if (angelegt) await raeumeAb(request, pfad);
	}
});

test('#2935 AC-3/AC-4: neues Orts-Briefing — beide Felder an', async ({ request }) => {
	const s = suffix();
	let ortPfad: string | null = null;
	let presetPfad: string | null = null;
	try {
		const ort = await request.post('/api/locations', {
			data: { name: `${E2E_TEST_PREFIX}2935-Ort-${s}`, lat: 47.26, lon: 11.39 }
		});
		expect(ort.ok(), `POST /api/locations HTTP ${ort.status()} — ${await ort.text()}`).toBeTruthy();
		const ortId = ((await ort.json()) as { id: string }).id;
		ortPfad = `/api/locations/${ortId}`;

		const res = await request.post('/api/compare/presets', {
			data: {
				name: `${E2E_TEST_PREFIX}2935-Orts-Briefing-${s}`,
				location_ids: [ortId],
				profil: 'allgemein',
				schedule: 'manual'
			}
		});
		expect(res.ok(), `POST /api/compare/presets HTTP ${res.status()} — ${await res.text()}`).toBeTruthy();
		presetPfad = `/api/compare/presets/${((await res.json()) as { id: string }).id}`;

		// AC-3
		pruefeBeideAn(await lies(request, presetPfad), 'Orts-Briefing');
	} finally {
		// Preset vor dem Ort (Preset referenziert den Ort); der Ort wird auch dann
		// abgeräumt, wenn der Preset-Nachweis scheitert.
		try {
			if (presetPfad) await raeumeAb(request, presetPfad);
		} finally {
			if (ortPfad) await raeumeAb(request, ortPfad);
		}
	}
});

// AC-4 unabhängig vom finally der Tests (Adversary F001): läuft als letzter Test der Datei
// (workers 1, Reihenfolge der Datei). Sucht über die Listen ALLE Reste dieses Tickets — auch
// Waisen, deren POST serverseitig anlegte, deren Antwort aber scheiterte —, räumt sie ab und
// lässt den Lauf scheitern, wenn etwas übrig war. Reihenfolge: Presets/Trips vor Orten.
test('#2935 AC-4 Aufräum-Kontrolle: kein Testobjekt 2935 bleibt zurück', async ({ request }) => {
	const istRest = (o: { id?: string; name?: string }) =>
		(o.name ?? '').startsWith(`${E2E_TEST_PREFIX}2935-`) || (o.id ?? '').startsWith('e2e-gz-2935-');
	const reste: string[] = [];
	for (const liste of ['/api/compare/presets', '/api/trips', '/api/locations']) {
		const res = await request.get(liste);
		expect(res.ok(), `GET ${liste} HTTP ${res.status()}`).toBeTruthy();
		const objekte = (await res.json()) as Array<{ id?: string; name?: string }>;
		for (const o of objekte.filter(istRest)) {
			reste.push(`${liste}/${o.id} (${o.name})`);
			const del = await request.delete(`${liste}/${o.id}`);
			console.log(`[#2935 Aufräumen] Rest DELETE ${liste}/${o.id} -> HTTP ${del.status()}`);
		}
	}
	console.log(`[#2935 Aufräumen] Reste: ${JSON.stringify(reste)}`);
	expect(reste, 'AC-4: kein Testobjekt dieses Tickets bleibt nach den Tests liegen').toEqual([]);
});
