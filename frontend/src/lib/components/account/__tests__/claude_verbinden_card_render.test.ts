// Issue #4132 (PWA-19): Karte „Mit Claude verbinden“ im Konto. Echter SSR-Render
// der echten Komponente (Vorbild premium_sms_link_card_render.test.ts), kein Mock.
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types \
//     --test src/lib/components/account/__tests__/claude_verbinden_card_render.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { register } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';
import path from 'node:path';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const FRONTEND = path.resolve(HERE, '../../../../..');
register(pathToFileURL(path.join(FRONTEND, 'test-svelte-ssr-hooks.mjs')).href, pathToFileURL(FRONTEND + '/').href);

const { render } = await import('svelte/server');
const Karte = (
	await import(pathToFileURL(path.join(FRONTEND, 'src/lib/components/account/ClaudeVerbindenCard.svelte')).href)
).default;

const ADRESSE = 'https://gregor20.henemm.com/api/mcp';
const anfang = (over = {}) => ({ freigegeben: true, adresse: ADRESSE, verbindungen: [], ...over });
const html = (a: unknown) => render(Karte, { props: { anfang: a } }).body;

describe('ClaudeVerbindenCard', () => {
	test('ohne Freigabe oder vor dem Laden ist nichts zu sehen', () => {
		assert.ok(!html(anfang({ freigegeben: false })).includes('claude-verbinden-card'));
		assert.ok(!html(undefined).includes('claude-verbinden-card'));
	});

	test('Anleitung nennt die Adresse und dass nur gelesen wird', () => {
		const h = html(anfang());
		assert.ok(h.includes('claude-anleitung'));
		assert.ok(h.includes(ADRESSE));
		assert.ok(h.includes('claude-adresse-kopieren'));
		assert.ok(h.includes('claude-nur-lesen'));
		assert.ok(h.includes('claude-keine'));
		assert.ok(!h.includes('claude-trennen'));
	});

	test('jede Verbindung hat einen Trennen-Knopf; „alle trennen“ erst ab zwei', () => {
		const v = (id: string) => ({ id, name: 'Claude', erneuert: '2026-12-01T10:00:00Z' });
		const eine = html(anfang({ verbindungen: [v('a')] }));
		assert.equal(eine.split('data-testid="claude-trennen"').length - 1, 1);
		assert.ok(!eine.includes('claude-alle-trennen'));
		const zwei = html(anfang({ verbindungen: [v('a'), v('b')] }));
		assert.equal(zwei.split('data-testid="claude-trennen"').length - 1, 2);
		assert.ok(zwei.includes('claude-alle-trennen'));
	});
});
