// TDD RED — Issue #4133: /datenschutz ist ohne Anmeldung erreichbar, Nachbarpfade
// bleiben geschuetzt. Routing im ECHTEN `handle` (Muster
// hooks.server.funktionen_oeffentlich.test.ts).
// Spec: docs/specs/fast/datenschutzseite-app-4133.md (AC-1, AC-2, AC-3)
//
// RED HEUTE: /datenschutz steht in keiner Liste oeffentlicher Pfade, ausgeloggt
// leitet `handle` auf /login um.
//
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types \
//     --test src/hooks.server.datenschutz_oeffentlich.test.ts

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHmac } from 'node:crypto';
import { register } from 'node:module';

register('../test-env-dynamic-private-stub-hooks.mjs', import.meta.url);

const SECRET = 'a-genuinely-random-forty-char-secret-12';
process.env.GZ_SESSION_SECRET = SECRET;
delete process.env.GZ_TEST_FIXTURE_DIR;

// @ts-expect-error Cache-Busting-Query, zur Laufzeit vom Stub-Hook aufgeloest
const { handle } = await import('./hooks.server.ts?case=datenschutz-4133');

function sitzungFuer(userId: string): string {
	const sid = 'sess1';
	const ts = 1700000000;
	const sig = createHmac('sha256', SECRET).update(`${userId}:${sid}:${ts}`).digest('hex');
	return `${userId}.${sid}.${ts}.${sig}`;
}

type Ergebnis = { status: number; location?: string; headers?: Headers; locals: Record<string, unknown> };

async function rufe(pfad: string, cookies: Record<string, string> = {}): Promise<Ergebnis> {
	const url = new URL(`http://localhost${pfad}`);
	const locals: Record<string, unknown> = {};
	const event = {
		url,
		locals,
		request: new Request(url),
		cookies: { get: (n: string) => cookies[n] }
	};
	const resolve = async () =>
		new Response('<html></html>', { status: 200, headers: { 'content-type': 'text/html' } });
	try {
		const res: Response = await handle({ event, resolve } as unknown as Parameters<typeof handle>[0]);
		return { status: res.status, headers: res.headers, locals };
	} catch (e) {
		const r = e as { status?: number; location?: string };
		if (typeof r.status === 'number') return { status: r.status, location: r.location, locals };
		throw e;
	}
}

test('AC-1: ausgeloggt auf /datenschutz -> 200, keine Umleitung, kein userId, kein Mandant, no-cache', async () => {
	const r = await rufe('/datenschutz');
	assert.equal(r.status, 200, '/datenschutz muss ohne Login offen sein');
	assert.equal(r.location, undefined, 'keine Weiterleitung auf /login');
	assert.equal(r.locals.userId, undefined, 'kein userId');
	assert.equal(r.headers!.get('x-gz-mandant'), null, 'kein Mandant-Header');
	assert.equal(r.headers!.get('cache-control'), 'no-cache');
});

test('AC-1: Query aendert nichts, ungueltige Sitzung wird wie ausgeloggt behandelt', async () => {
	assert.equal((await rufe('/datenschutz?lang=en')).status, 200);
	const r = await rufe('/datenschutz', { gz_session: 'x.y.1.deadbeef' });
	assert.equal(r.status, 200);
	assert.equal(r.locals.userId, undefined);
	assert.equal(r.headers!.get('x-gz-mandant'), null);
});

test('AC-2: ausgeloggt mit Cookie gz_lang=en -> 200 und Sprache en', async () => {
	const r = await rufe('/datenschutz', { gz_lang: 'en' });
	assert.equal(r.status, 200);
	assert.equal(r.locals.lang, 'en');
	const d = await rufe('/datenschutz', { gz_lang: 'de' });
	assert.equal(d.status, 200);
	assert.equal(d.locals.lang, 'de');
});

test('AC-3: angemeldet auf /datenschutz -> 200 mit userId', async () => {
	const r = await rufe('/datenschutz', { gz_session: sitzungFuer('nutzer-a') });
	assert.equal(r.status, 200);
	assert.equal(r.locals.userId, 'nutzer-a');
});

test('AC-3: Nachbarpfade bleiben geschuetzt (302 /login)', async () => {
	for (const p of ['/datenschutz/x', '/datenschutz/', '/datenschutzx', '/Datenschutz', '/datenschutz/konto']) {
		const r = await rufe(p);
		assert.equal(r.status, 302, `${p} muss umleiten`);
		assert.equal(r.location, '/login', `${p} -> /login`);
	}
	// Gegenprobe im selben Aufbau: der offene Pfad ist wirklich offen
	assert.equal((await rufe('/datenschutz')).status, 200, '/datenschutz selbst muss offen sein');
});
