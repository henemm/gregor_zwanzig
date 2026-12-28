// TDD RED — Issue #4020 Scheibe C1 (AC-1, AC-2): WIcon/AlertRow ohne Katalog-Kennungen.
// SPEC: docs/specs/fast/ausnahmeliste-frontend-scheibe-c1.md
// Echter SSR-Render (svelte/server).
//
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types \
//     --experimental-test-module-mocks --test \
//     src/lib/components/molecules/__tests__/alertrow_wicon_ohne_katalog_ids_4020.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { register } from 'node:module';
import { fileURLToPath, pathToFileURL } from 'node:url';
import path from 'node:path';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const FRONTEND = path.resolve(HERE, '../../../../..');
register(pathToFileURL(path.join(FRONTEND, 'test-svelte-ssr-hooks.mjs')).href, pathToFileURL(FRONTEND + '/').href);

const { render } = await import('svelte/server');
const load = async (rel: string) => (await import(pathToFileURL(path.join(FRONTEND, rel)).href)).default;
const WIcon = await load('src/lib/components/ui/wicon/WIcon.svelte');
const AlertRow = await load('src/lib/components/molecules/AlertRow.svelte');

const BLITZ = 'M12 14l-2 4h3l-2 4';
const WINDLINIEN = 'M3 8h11a3 3 0 1 0-3-3M3 12h16a3 3 0 1 1-3 3M3 16h9';
const html = (c: unknown, props: Record<string, unknown>) => render(c as never, { props: props as never }).body;

describe('#4020 C1 AC-1: WIcon-Symbole heissen nach ihrer Gestalt', () => {
	test('bolt zeichnet den Blitz', () => {
		const h = html(WIcon, { kind: 'bolt' });
		assert.ok(h.includes(BLITZ), 'bolt zeigt den Blitz-Pfad nicht');
	});
	test('breeze zeichnet die Windlinien', () => {
		const h = html(WIcon, { kind: 'breeze' });
		assert.ok(h.includes(WINDLINIEN), 'breeze zeigt die Windlinien nicht');
	});
});

describe('#4020 C1 AC-2: AlertRow nimmt Symbol und Ton vom Aufrufer', () => {
	test('icon=bolt, tone=bad: Blitz in Gefahr-Farbe', () => {
		const h = html(AlertRow, { alert: { kind: 'egal', icon: 'bolt', tone: 'bad', when: 'x', msg: 'm' } });
		assert.ok(h.includes(BLITZ));
		assert.ok(h.includes('var(--g-danger)'));
	});
	test('icon=rain ohne tone: Regen in Warn-Farbe', () => {
		const h = html(AlertRow, { alert: { kind: 'egal', icon: 'rain', when: 'x', msg: 'm' } });
		assert.ok(h.includes('M9 17l-1 3'), 'Regen-Symbol fehlt');
		assert.ok(h.includes('var(--g-warning)'));
		assert.ok(!h.includes('var(--g-danger)'));
	});
	test('ohne icon: Rueckfall Windlinien in Warn-Farbe', () => {
		const h = html(AlertRow, { alert: { kind: 'egal', when: 'x', msg: 'm' } });
		assert.ok(h.includes(WINDLINIEN));
		assert.ok(h.includes('var(--g-warning)'));
	});
	test('der Metrik-Name in kind steuert nichts mehr', () => {
		const h = html(AlertRow, { alert: { kind: 'thunder_level', when: 'x', msg: 'm' } });
		assert.ok(!h.includes(BLITZ), 'kind=thunder_level darf kein Symbol mehr ableiten');
		assert.ok(!h.includes('var(--g-danger)'));
	});
});
