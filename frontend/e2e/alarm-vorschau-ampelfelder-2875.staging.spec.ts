// E2E (Staging) — Issue #2875: Alarm-Vorschau trägt den Ampel-Farbwechsel.
// Spec: docs/specs/fast/alarm-vorschau-ampelfelder.md — AC-1, AC-2 (kind=route), AC-3, AC-4, AC-5
//
//   Legt über die normale API des Prüfkontos einen Wegwerf-Trip an, ruft die Alarm-Vorschau
//   (POST /api/trips/{id}/alert-preview und POST /api/briefings/{id}/alert-preview?kind=route)
//   mit den Ampel-Feldern auf und prüft Ampel-Satz (Mail-Text, Telegram) und SMS-Farbpaar,
//   je Kontosprache de und en. Ohne Felder: kein Farbpaar (AC-4). Ungültige Felder: 422
//   ampel_feld_ungueltig (AC-5). Die Vorschau versendet nichts. Abräumen im finally, Kontosprache
//   wird wiederhergestellt. AC-6 (zwei Nutzer) und kind=vergleich belegt der Kern-Test.
//
//   cd frontend && npx playwright test --config playwright.2875.staging.config.ts

import { test, expect, type APIRequestContext } from '@playwright/test';
import { assertNotProdBaseURL } from './prodUrlGuard';
import { E2E_TEST_PREFIX } from './helpers';

const SEGMENT_TIMES = [{ segment_id: '1', start: '08:00', end: '12:00' }];
const STEIGEND = {
	metric: 'gust_max_kmh', old_value: 25.0, new_value: 72.0, delta: 47.0,
	threshold: 60.0, severity: 'major', direction: 'increase'
};
const FALLEND = {
	metric: 'gust_max_kmh', old_value: 72.0, new_value: 40.0, delta: -32.0,
	threshold: 60.0, severity: 'moderate', direction: 'decrease'
};
const FARBPAAR_RE = /:[GYOR-]>[GYOR-]/;

type Sprache = 'de' | 'en';
const FAELLE: {
	art: string; werte: object; von: string; bis: string; farbpaar: string;
	saetze: Record<Sprache, string[]>;
}[] = [
	{ art: 'verschaerfung', werte: STEIGEND, von: 'yellow', bis: 'orange', farbpaar: ':Y>O',
		saetze: { de: ['von gelb auf orange verschärft'], en: ['worsened from yellow to orange'] } },
	{ art: 'sprung', werte: STEIGEND, von: 'orange', bis: 'orange', farbpaar: ':O>O',
		saetze: { de: ['weiter orange, großer Sprung'], en: ['still orange, large jump'] } },
	{ art: 'entwarnung', werte: FALLEND, von: 'orange', bis: 'yellow', farbpaar: ':O>Y',
		saetze: { de: ['Entwarnung', 'von orange auf gelb entspannt'], en: ['All clear', 'eased from orange to yellow'] } }
];

const body = (change: object) => ({ changes: [{ ...change, segment_id: '1' }], segment_times: SEGMENT_TIMES });
const wege = (id: string) => [
	{ name: 'trip', pfad: `/api/trips/${id}/alert-preview` },
	{ name: 'route', pfad: `/api/briefings/${id}/alert-preview?kind=route` }
];

async function kontosprache(r: APIRequestContext): Promise<string> {
	const res = await r.get('/api/auth/profile');
	expect(res.ok(), `Profil lesen: HTTP ${res.status()}`).toBeTruthy();
	return ((await res.json()).language as string) || 'de';
}

async function legeTripAn(r: APIRequestContext, id: string): Promise<void> {
	const res = await r.post('/api/trips', {
		data: {
			id,
			name: `${E2E_TEST_PREFIX}2875-Trip-${id.slice(-8)}`,
			region: 'Tirol',
			stages: [{
				id: 'T1', name: 'Etappe 1', date: '2027-08-01',
				waypoints: [
					{ id: 'G1', name: 'Start', lat: 47.2692, lon: 11.4041, elevation_m: 600 },
					{ id: 'G2', name: 'Ziel', lat: 47.301, lon: 11.45, elevation_m: 1200 }
				]
			}]
		}
	});
	expect(res.ok(), `POST /api/trips HTTP ${res.status()} — ${await res.text()}`).toBeTruthy();
}

async function raeumeAb(r: APIRequestContext, id: string): Promise<void> {
	const del = await r.delete(`/api/trips/${id}`);
	expect([200, 204, 404], `DELETE Trip ${id}`).toContain(del.status());
	expect((await r.get(`/api/trips/${id}`)).status(), 'Trip nach dem Abräumen').toBe(404);
}

async function pruefe(r: APIRequestContext, id: string, sprache: Sprache): Promise<void> {
	for (const weg of wege(id)) {
		for (const f of FAELLE) {
			const res = await r.post(weg.pfad, {
				data: body({ ...f.werte, art: f.art, stufe_von: f.von, stufe_bis: f.bis })
			});
			const got = await res.json();
			expect(res.status(), `${sprache}/${weg.name}/${f.art}: ${JSON.stringify(got).slice(0, 400)}`).toBe(200);
			for (const satz of f.saetze[sprache]) {
				expect(got.email_plain, `${sprache}/${weg.name}/${f.art}: Mail-Text`).toContain(satz);
				expect(got.telegram, `${sprache}/${weg.name}/${f.art}: Telegram`).toContain(satz);
			}
			expect(got.sms, `${sprache}/${weg.name}/${f.art}: SMS`).toContain(f.farbpaar);
			console.log(`[#2875] ${sprache}/${weg.name}/${f.art}: SMS=${JSON.stringify(got.sms)}`);
		}
		// AC-4: ohne Ampel-Felder kein Farbpaar, kein Ampel-Satz.
		const ohne = await r.post(weg.pfad, { data: body(STEIGEND) });
		const o = await ohne.json();
		expect(ohne.status(), `${sprache}/${weg.name}/ohne Felder`).toBe(200);
		expect(o.sms, `${sprache}/${weg.name}/ohne Felder: SMS`).not.toMatch(FARBPAAR_RE);
		expect(o.email_plain).not.toContain(FAELLE[0].saetze[sprache][0]);
		// AC-5: ungültige Angaben => 422 ampel_feld_ungueltig, nie 500.
		const bad = await r.post(weg.pfad, {
			data: body({ ...STEIGEND, art: 'boom', stufe_von: 'yellow', stufe_bis: 'orange' })
		});
		const b = await bad.json();
		expect(bad.status(), `${sprache}/${weg.name}/ungültig: ${JSON.stringify(b)}`).toBe(422);
		expect(b.code, `${sprache}/${weg.name}/ungültig: code`).toBe('ampel_feld_ungueltig');
		expect(String(b.message ?? b.detail ?? ''), `${sprache}/${weg.name}/ungültig: Text`).not.toBe('');
	}
}

test.beforeEach(async ({ baseURL }) => {
	assertNotProdBaseURL(baseURL ?? '');
});

for (const sprache of ['de', 'en'] as const) {
	test(`#2875 (${sprache}): Alarm-Vorschau zeigt Ampel-Satz und SMS-Farbpaar`, async ({ page }) => {
		const r = page.request;
		const vorher = await kontosprache(r);
		const id = `e2e-gz-2875-${Date.now()}-${Math.floor(Math.random() * 1_000_000)}`;
		let angelegt = false;
		try {
			const res = await r.put('/api/auth/profile', { data: { language: sprache } });
			expect(res.ok(), `Sprache ${sprache} setzen: HTTP ${res.status()}`).toBeTruthy();
			await legeTripAn(r, id);
			angelegt = true;
			await pruefe(r, id, sprache);
		} finally {
			if (angelegt) await raeumeAb(r, id);
			await r.put('/api/auth/profile', { data: { language: vorher } }).catch(() => {});
		}
	});
}
