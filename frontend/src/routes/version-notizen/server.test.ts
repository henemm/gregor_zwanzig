// Issue #4150 (Epic #4120, S3) — Route /version-notizen: ohne Anmeldung, nur oeffentliche
// Neuigkeitstexte, nie zwischengespeichert, am Service Worker vorbei.
// Spec: docs/specs/modules/was_ist_neu.md (AC-20)
//
// Der ECHTE `handle` (Anmeldeschranke) und der ECHTE `GET`-Handler laufen mit echtem Request.
//
//   cd frontend && npm test -- src/routes/version-notizen/server.test.ts

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { createHmac } from 'node:crypto';
import { readFileSync } from 'node:fs';
import { register } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';
import path from 'node:path';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const FRONTEND = path.resolve(HERE, '../../..');
const base = pathToFileURL(FRONTEND + '/').href;
register(pathToFileURL(path.join(FRONTEND, 'test-env-dynamic-private-stub-hooks.mjs')).href, base);
register(pathToFileURL(path.join(FRONTEND, 'test-app-environment-stub-hooks.mjs')).href, base);

const SECRET = 'a-genuinely-random-forty-char-secret-12';
process.env.GZ_SESSION_SECRET = SECRET;
delete process.env.GZ_TEST_FIXTURE_DIR;

const { GET } = await import(pathToFileURL(path.join(FRONTEND, 'src/routes/version-notizen/+server.ts')).href);
const { handle } = await import(
	pathToFileURL(path.join(FRONTEND, 'src/hooks.server.ts')).href + '?case=version-notizen-4150'
);

function sitzung(userId: string): string {
	const sig = createHmac('sha256', SECRET).update(`${userId}:s1:1700000000`).digest('hex');
	return `${userId}.s1.1700000000.${sig}`;
}

/** Durch die echte Anmeldeschranke zum echten GET-Handler. */
async function rufe(pfad: string, cookies: Record<string, string> = {}, acceptLanguage = '') {
	const url = new URL(`http://localhost${pfad}`);
	const locals: Record<string, unknown> = {};
	const event = {
		url,
		locals,
		request: new Request(url, { headers: acceptLanguage ? { 'accept-language': acceptLanguage } : {} }),
		cookies: { get: (n: string) => cookies[n] }
	};
	const resolve = async (ev: typeof event) => GET(ev as never);
	try {
		return (await handle({ event, resolve } as never)) as Response;
	} catch (e) {
		const r = e as { status?: number; location?: string };
		if (typeof r.status === 'number') return new Response(null, { status: r.status, headers: { location: r.location ?? '' } });
		throw e;
	}
}

test('AC-20: ohne Sitzung -> 200 JSON, keine Weiterleitung, no-store', async () => {
	const res = await rufe('/version-notizen?lang=de');
	assert.equal(res.status, 200);
	assert.equal(res.headers.get('location'), null);
	assert.match(res.headers.get('cache-control') ?? '', /no-store/);
	assert.match(res.headers.get('content-type') ?? '', /application\/json/);
	const k = await res.json();
	assert.equal(typeof k.build, 'string');
	assert.ok(k.build.length > 0);
	assert.equal(k.lang, 'de');
	assert.ok(k.eintraege.length >= 1);
	assert.equal(typeof k.eintraege[0].satz, 'string');
});

test('AC-20: zweiter Nutzer und Besucher sehen dieselbe Antwort, kein Nutzerbezug', async () => {
	const a = await (await rufe('/version-notizen?lang=de')).text();
	const b = await (await rufe('/version-notizen?lang=de', { gz_session: sitzung('nutzer-b') })).text();
	const c = await (await rufe('/version-notizen?lang=de', { gz_session: sitzung('nutzer-c') })).text();
	assert.equal(a, b);
	assert.equal(b, c);
	assert.doesNotMatch(a, /nutzer-/);
});

test('Sprache: ?lang=en liefert englische Saetze, ohne Angabe gilt die Browsersprache, unbekannt -> de', async () => {
	const de = await (await rufe('/version-notizen?lang=de')).json();
	const en = await (await rufe('/version-notizen?lang=en')).json();
	assert.equal(en.lang, 'en');
	assert.notEqual(en.eintraege[0].satz, de.eintraege[0].satz);
	assert.equal((await (await rufe('/version-notizen', {}, 'en-US,en;q=0.9')).json()).lang, 'en');
	assert.equal((await (await rufe('/version-notizen?lang=fr')).json()).lang, 'de');
});

test('Nachbarpfade bleiben geschuetzt (kein startsWith)', async () => {
	const res = await rufe('/version-notizen/x');
	assert.equal(res.status, 302);
	assert.match(res.headers.get('location') ?? '', /\/login/);
});

test('Route liegt ausserhalb /api und der Service Worker legt sie nicht ab (Regel 5: nur Netz)', () => {
	const sw = readFileSync(path.join(FRONTEND, 'src/service-worker.ts'), 'utf-8');
	const programmpfade = /PROGRAMMPFADE\s*=\s*new Set\(([\s\S]*?)\)/.exec(sw)?.[1] ?? '';
	assert.doesNotMatch(programmpfade, /version-notizen/);
	assert.doesNotMatch(sw, /version-notizen/, 'der Worker bleibt unveraendert');
});
