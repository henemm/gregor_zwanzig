// Issue #4128 (PWA-07), AC-9: Die App-interne Fehlerseite `+error.svelte` zeigt bei
// Status 500–599 den Störungstext aus dem Katalog; bei anderen Status (404, 403, ...)
// bleibt die bisherige Anzeige (Status als Überschrift, Fehlermeldung als Absatz).
// Wirkort ist die gerenderte Seite: das ECHTE `+error.svelte` wird serverseitig
// gerendert, `$app/state` per layout-ssr-hooks.mjs mit einstellbarem Status.
// Spec: docs/specs/modules/pwa_dienst_gestoert.md (AC-9)
//
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types \
//     --experimental-test-module-mocks --test src/routes/__tests__/error_seite_dienst_gestoert.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { register } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { readFileSync } from 'node:fs';
import path from 'node:path';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const FRONTEND = path.resolve(HERE, '../../..');
const base = pathToFileURL(FRONTEND + '/').href;
register(pathToFileURL(path.join(FRONTEND, 'test-svelte-ssr-hooks.mjs')).href, base);
register(pathToFileURL(path.join(FRONTEND, 'src/lib/components/trip-new/__tests__/ssrRunesHook.mjs')).href, base);
register(pathToFileURL(path.join(HERE, 'layout-ssr-hooks.mjs')).href, base);

const { render } = await import('svelte/server');
const ErrorSeite = (await import(pathToFileURL(path.join(FRONTEND, 'src/routes/+error.svelte')).href)).default;

const DE = JSON.parse(
	readFileSync(path.join(FRONTEND, 'src/lib/i18n/messages/de/fehler.json'), 'utf8')
) as Record<string, string>;

const g = globalThis as Record<string, unknown>;

/** Sichtbarer Text der gerenderten Fehlerseite für einen Status. */
function seite(status: number, message = 'Nicht gefunden'): { html: string; text: string } {
	g.__gzLayoutTestStatus = status;
	g.__gzLayoutTestError = { message };
	try {
		const { body } = render(ErrorSeite, { props: {} });
		const html = body.replace(/<!--[\s\S]*?-->/g, '');
		const text = html
			.replace(/<[^>]*>/g, ' ')
			.replace(/&quot;/g, '"')
			.replace(/&amp;/g, '&')
			.replace(/\s+/g, ' ')
			.trim();
		return { html, text };
	} finally {
		delete g.__gzLayoutTestStatus;
		delete g.__gzLayoutTestError;
	}
}

describe('AC-9: +error.svelte bei Dienst-Störung (5xx)', () => {
	for (const status of [500, 502, 503, 504, 599]) {
		test(`Status ${status}: Störungstitel, -text und -hinweis aus dem Katalog`, () => {
			const { html, text } = seite(status, 'Interner Fehler');
			assert.match(html, /data-testid="dienst-gestoert"/, `${status}: Störungsbereich fehlt`);
			assert.match(html, new RegExp(`<h1[^>]*>${DE['fehler.dienst_gestoert.titel']}</h1>`), `${status}: Überschrift „Dienst gestört“ fehlt`);
			assert.ok(text.includes(DE['fehler.dienst_gestoert.text']), `${status}: Störungstext fehlt`);
			assert.ok(text.includes(DE['fehler.dienst_gestoert.hinweis']), `${status}: Hinweis zu Alarmen fehlt`);
			assert.ok(!text.includes('Interner Fehler'), `${status}: technische Fehlermeldung sichtbar`);
			assert.ok(!new RegExp(`<h1[^>]*>${status}</h1>`).test(html), `${status}: nackter Statuscode als Überschrift`);
		});
	}
});

describe('AC-9: andere Status behalten die bisherige Anzeige', () => {
	for (const status of [404, 403, 400, 600]) {
		test(`Status ${status}: Statuscode als Überschrift, Meldung als Absatz, kein Störungstext`, () => {
			const { html, text } = seite(status, 'Nicht gefunden');
			assert.match(html, new RegExp(`<h1[^>]*>${status}</h1>`), `${status}: Statuscode-Überschrift fehlt`);
			assert.match(html, /<p[^>]*>Nicht gefunden<\/p>/, `${status}: Fehlermeldung fehlt`);
			assert.ok(!html.includes('data-testid="dienst-gestoert"'), `${status}: Störungsbereich gerendert`);
			assert.ok(!text.includes(DE['fehler.dienst_gestoert.titel']), `${status}: „Dienst gestört“ sichtbar`);
		});
	}
});
