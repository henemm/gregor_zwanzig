// TDD RED — Issue #4133: /datenschutz rendert im Wurzel-Layout den oeffentlichen
// Zweig (ohne Seitenleiste, ohne untere Navigation, mit Footer) — ausgeloggt UND
// angemeldet. Wirkort ist der {#if}-Baum in `+layout.svelte` (`isLogin`), deshalb
// wird das ECHTE Layout serverseitig gerendert (Muster
// layout_funktionen_oeffentlich.test.ts, `$app/state` per layout-ssr-hooks.mjs).
// Spec: docs/specs/fast/datenschutzseite-app-4133.md (AC-1, AC-3)
//
// RED HEUTE: /datenschutz ist kein oeffentlicher Pfad des Layouts — es rendert
// ausgeloggt wie angemeldet das App-Geruest mit Seitenleiste.
//
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types \
//     --experimental-test-module-mocks --test src/routes/__tests__/layout_datenschutz_oeffentlich.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { register } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';
import path from 'node:path';

const HERE = path.dirname(fileURLToPath(import.meta.url));
// __tests__ -> routes -> src -> frontend
const FRONTEND = path.resolve(HERE, '../../..');
const base = pathToFileURL(FRONTEND + '/').href;
register(pathToFileURL(path.join(FRONTEND, 'test-svelte-ssr-hooks.mjs')).href, base);
register(pathToFileURL(path.join(FRONTEND, 'src/lib/components/trip-new/__tests__/ssrRunesHook.mjs')).href, base);
register(pathToFileURL(path.join(HERE, 'layout-ssr-hooks.mjs')).href, base);

const { render } = await import('svelte/server');
const Layout = (await import(pathToFileURL(path.join(FRONTEND, 'src/routes/+layout.svelte')).href)).default;

const MARKER = '<div data-testid="seiteninhalt">INHALT</div>';

/** Layout fuer einen Pfad rendern; Seiteninhalt = Marker. `userId` undefined = ausgeloggt. */
function layoutHtml(pathname: string, userId?: string): string {
	(globalThis as Record<string, unknown>).__gzLayoutTestPath = pathname;
	const { body } = render(Layout, {
		props: {
			children: (renderer: { push: (s: string) => void }) => renderer.push(MARKER),
			data: userId ? { userId, displayName: 'Anna' } : {}
		}
	});
	return body.replace(/<!--[\s\S]*?-->/g, '');
}

function pruefeOeffentlich(html: string, wo: string): void {
	assert.ok(html.includes('INHALT'), `${wo}: Seiteninhalt fehlt`);
	assert.ok(!html.includes('desktop-sidebar'), `${wo}: App-Seitenleiste gerendert`);
	assert.ok(!/bottom-?nav/i.test(html), `${wo}: untere App-Navigation gerendert`);
	assert.ok(html.includes('<footer'), `${wo}: Footer fehlt`);
	assert.ok(html.indexOf('INHALT') < html.indexOf('<footer'), `${wo}: Footer steht nicht NACH dem Seiteninhalt`);
	const footer = html.slice(html.indexOf('<footer'));
	assert.match(footer, /href="\/datenschutz"/, `${wo}: Footer verlinkt /datenschutz nicht`);
}

describe('AC-1/AC-3: /datenschutz im oeffentlichen Zweig des Layouts', () => {
	test('ausgeloggt: Inhalt mit Footer, ohne Seitenleiste und untere Navigation', () => {
		pruefeOeffentlich(layoutHtml('/datenschutz'), '/datenschutz (ausgeloggt)');
	});
	test('angemeldet: dieselbe Seite ohne Seitenleiste, mit Footer', () => {
		pruefeOeffentlich(layoutHtml('/datenschutz', 'user-a'), '/datenschutz (angemeldet)');
	});
});

describe('Gegenkontrolle: Nachbarpfade bekommen das App-Geruest', () => {
	for (const pfad of ['/datenschutz/x', '/datenschutzx', '/trips']) {
		test(`${pfad} angemeldet: Seitenleiste und <main>`, () => {
			const html = layoutHtml(pfad, 'user-a');
			assert.ok(html.includes('desktop-sidebar'), `${pfad}: Seitenleiste fehlt — Messaufbau erkennt das App-Geruest nicht`);
			assert.ok(html.includes('<main'), `${pfad}: <main> fehlt`);
		});
	}
});
