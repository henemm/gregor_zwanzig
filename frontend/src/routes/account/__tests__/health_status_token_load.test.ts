// Issue #3854 — Kontoseite: /api/health liefert die Version nur noch mit
// Status-Token. Spec: docs/specs/modules/health_status_token.md — AC-6.
//
// Die echte `load()` aus account/+page.server.ts wird aufgerufen, nur die
// Netzgrenze (`fetch`) ist durch einen aufzeichnenden Doppelgaenger ersetzt,
// der sich wie das neue Backend verhaelt: Detailfelder (version) gibt es nur
// mit gueltigem X-GZ-Status-Token. `$env/dynamic/private` reicht process.env
// durch (test-env-dynamic-private-stub-hooks.mjs), das Token wird also dort
// gesetzt, wo es in Produktion herkommt: in der Server-Umgebung.
//
// Erwartung:
//   - der Health-Aufruf traegt X-GZ-Status-Token = GZ_STATUS_TOKEN,
//   - kein anderer Aufruf traegt das Token (weder Header noch URL),
//   - die an den Browser gehenden Daten enthalten das Token nirgends,
//   - die Versionsanzeige bleibt (health.version vorhanden).
//
// Ausfuehren:
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types --test \
//     src/routes/account/__tests__/health_status_token_load.test.ts

import { test, describe, before, after, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import { register } from 'node:module';

register(new URL('../../../../test-env-dynamic-private-stub-hooks.mjs', import.meta.url));

const { load } = (await import('../+page.server.ts')) as any;

const TOKEN = 'kontoseite-status-token-3854-0123456789abcdef';
const VERSION = '0.1.0';

interface Aufruf {
	url: string;
	headers: Record<string, string>;
}
let aufrufe: Aufruf[] = [];

function headerObjekt(init?: any): Record<string, string> {
	const roh = init?.headers;
	if (!roh) return {};
	if (typeof roh.forEach === 'function' && !(roh instanceof Array)) {
		const out: Record<string, string> = {};
		roh.forEach((v: string, k: string) => {
			out[k.toLowerCase()] = String(v);
		});
		return out;
	}
	const out: Record<string, string> = {};
	for (const [k, v] of Object.entries(roh)) out[k.toLowerCase()] = String(v);
	return out;
}

async function fetchDouble(input: any, init?: any) {
	const url = String(input);
	const headers = headerObjekt(init);
	aufrufe.push({ url, headers });
	if (url.endsWith('/api/health')) {
		// Verhalten des Backends nach #3854: Details nur mit gueltigem Token.
		const body =
			headers['x-gz-status-token'] === TOKEN
				? { status: 'ok', version: VERSION, python_core: 'ok', commit: 'abc1234', webauthn_rpid: 'localhost' }
				: { status: 'ok' };
		return { ok: true, status: 200, json: async () => body };
	}
	return { ok: false, status: 404, json: async () => ({}) };
}

const event = () => ({
	cookies: { get: (name: string) => (name === 'gz_session' ? 'sess-3854' : undefined) }
});

let originalFetch: typeof globalThis.fetch;
let originalToken: string | undefined;
before(() => {
	originalFetch = globalThis.fetch;
	originalToken = process.env.GZ_STATUS_TOKEN;
	globalThis.fetch = fetchDouble as unknown as typeof globalThis.fetch;
});
after(() => {
	globalThis.fetch = originalFetch;
	if (originalToken === undefined) delete process.env.GZ_STATUS_TOKEN;
	else process.env.GZ_STATUS_TOKEN = originalToken;
});
beforeEach(() => {
	aufrufe = [];
	process.env.GZ_STATUS_TOKEN = TOKEN;
});

describe('#3854 AC-6 — Kontoseite holt /api/health mit Status-Token', () => {
	test('Health-Aufruf traegt X-GZ-Status-Token aus GZ_STATUS_TOKEN, Version bleibt sichtbar', async () => {
		const result: any = await load(event());
		const health = aufrufe.filter((a) => a.url.endsWith('/api/health'));
		assert.equal(health.length, 1, 'genau ein Health-Aufruf erwartet');
		assert.equal(
			health[0].headers['x-gz-status-token'],
			TOKEN,
			'der Health-Aufruf muss den Header X-GZ-Status-Token mit dem Wert aus GZ_STATUS_TOKEN tragen'
		);
		assert.equal(result?.health?.version, VERSION, 'Versionsanzeige v{version} muss erhalten bleiben');
	});

	test('kein anderer Aufruf traegt das Token (weder Header noch URL)', async () => {
		await load(event());
		const andere = aufrufe.filter((a) => !a.url.endsWith('/api/health'));
		assert.ok(andere.length > 0, 'Testaufbau: load() muss weitere Endpunkte abrufen');
		for (const a of andere) {
			assert.equal(a.headers['x-gz-status-token'], undefined, `Token darf nicht an ${a.url} gehen`);
			assert.ok(!a.url.includes(TOKEN), `Token darf nicht in der URL ${a.url} stehen`);
			for (const [k, v] of Object.entries(a.headers)) {
				assert.ok(!v.includes(TOKEN), `Token steckt im Header ${k} von ${a.url}`);
			}
		}
	});

	test('die an den Browser gehenden Daten enthalten das Token nicht', async () => {
		const result: any = await load(event());
		const serialisiert = JSON.stringify(result);
		assert.ok(!serialisiert.includes(TOKEN), 'Status-Token darf nicht in den Seitendaten stehen');
	});

	test('Session-Cookie bleibt an allen Aufrufen erhalten', async () => {
		await load(event());
		for (const a of aufrufe) {
			assert.equal(a.headers['cookie'], 'gz_session=sess-3854', `Cookie fehlt an ${a.url}`);
		}
	});

	test('ohne konfiguriertes Token wird kein leerer Token-Header gesendet', async () => {
		delete process.env.GZ_STATUS_TOKEN;
		await load(event());
		const health = aufrufe.filter((a) => a.url.endsWith('/api/health'));
		assert.equal(health.length, 1);
		assert.equal(
			health[0].headers['x-gz-status-token'],
			undefined,
			'ohne GZ_STATUS_TOKEN kein X-GZ-Status-Token-Header (Spec: nur wenn gesetzt)'
		);
	});
});
