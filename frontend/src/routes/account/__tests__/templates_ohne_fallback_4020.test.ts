// TDD RED — Issue #4020 Scheibe A, AC-4: Konto-Seite ohne eingebaute Vorlagen.
// Spec: docs/specs/modules/ausnahmeliste_frontend_null_scheibe_a.md
//
// Die echte `load()` wird aufgerufen, nur `fetch` (Netzgrenze) ist ersetzt.
// RED heute: bei 500/Netzfehler liefert `load()` sieben eingebaute Vorlagen
// (FALLBACK_TEMPLATES) statt der leeren Liste.
//
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types --test \
//     src/routes/account/__tests__/templates_ohne_fallback_4020.test.ts

import { test, describe, before, after } from 'node:test';
import assert from 'node:assert/strict';
import { register } from 'node:module';

register(new URL('./server-load-resolve.hooks.mjs', import.meta.url));

const { load } = (await import('../+page.server.ts')) as any;

let antwort: 'zwei' | 'non-ok' | 'network-error' = 'zwei';
const API_VORLAGEN = [
	{ id: 'a', label: 'Vorlage A', metrics: ['temperature'] },
	{ id: 'b', label: 'Vorlage B', metrics: ['wind'] }
];

async function fetchDouble(input: any) {
	if (String(input).includes('/api/templates')) {
		if (antwort === 'network-error') throw new TypeError('fetch failed');
		if (antwort === 'non-ok') return { ok: false, status: 500, json: async () => ({}) };
		return { ok: true, status: 200, json: async () => API_VORLAGEN };
	}
	return { ok: false, status: 404, json: async () => ({}) };
}

const event = () => ({
	cookies: { get: (n: string) => (n === 'gz_session' ? 'sess-1' : undefined) }
});

let originalFetch: typeof globalThis.fetch;
before(() => {
	originalFetch = globalThis.fetch;
	globalThis.fetch = fetchDouble as unknown as typeof globalThis.fetch;
});
after(() => {
	globalThis.fetch = originalFetch;
});

describe('AC-4: Vorlagenliste kommt nur aus /api/templates', () => {
	test('API liefert zwei Vorlagen → genau diese zwei', async () => {
		antwort = 'zwei';
		const r: any = await load(event());
		assert.deepEqual(r.templates, API_VORLAGEN);
	});
	test('API antwortet 500 → leere Liste, keine eingebauten Vorlagen', async () => {
		antwort = 'non-ok';
		const r: any = await load(event());
		assert.deepEqual(r.templates, []);
	});
	test('Netzfehler → leere Liste, keine eingebauten Vorlagen', async () => {
		antwort = 'network-error';
		const r: any = await load(event());
		assert.deepEqual(r.templates, []);
	});
});
