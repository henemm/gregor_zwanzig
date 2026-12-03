// Issue #3342 (nachgeholt im regulaeren Workflow): Orte-Vortag-Schalter in der Karte "Was steht wo".
// Spec docs/specs/modules/feat_3342_orte_vortag_vergleich.md, AC-12 (bei Kompakt gesperrt, Wert bleibt stehen, Gegenprobe Ausfuehrlich)
// und AC-13 (Zeile nur im Kontext Orte, nicht beim Trip).
//
//   cd frontend && npm test -- src/lib/components/organisms/__tests__/was_steht_wo_karte_orte_vortag_3342.test.ts

import { test, describe, after } from 'node:test';
import assert from 'node:assert/strict';
import { register } from 'node:module';
import { existsSync } from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import path from 'node:path';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const FRONTEND = path.resolve(HERE, '../../../../..');
const DATEI = path.resolve(HERE, '..', 'wetter-tab', 'WasStehtWoKarte.svelte');

register(pathToFileURL(path.join(FRONTEND, 'test-svelte-ssr-hooks.mjs')).href, pathToFileURL(FRONTEND + '/').href);
register(pathToFileURL(path.join(HERE, 'startzustandHook.mjs')).href, pathToFileURL(FRONTEND + '/').href);
const { render } = await import('svelte/server');
const { locale } = await import(pathToFileURL(path.join(FRONTEND, 'src/lib/i18n/index.ts')).href);
after(() => locale.set('de'));

type J = any; // eslint-disable-line @typescript-eslint/no-explicit-any
const g = globalThis as J;

const START: [string, string][] = [
	['let antwort = $state<PlacementsAntwort | null>(null);', 'let antwort = $state<PlacementsAntwort | null>(globalThis.__wswAntwort);'],
	["let phase = $state<'laedt' | 'fehler' | 'bereit'>('laedt');", "let phase = $state<'laedt' | 'fehler' | 'bereit'>(globalThis.__wswPhase ?? 'bereit');"]
];
async function karte(a: J, props: Record<string, unknown>): Promise<string> {
	assert.ok(existsSync(DATEI), 'organisms/wetter-tab/WasStehtWoKarte.svelte fehlt');
	g.__wswAntwort = a;
	g.__wswPhase = undefined;
	const url = pathToFileURL(DATEI).href + `?start=${encodeURIComponent(JSON.stringify(START))}`;
	const K = (await import(url)).default;
	return render(K, { props: { id: 'abo-1', ...props } }).body.replace(/<!--[\s\S]*?-->/g, '');
}
const text = (h: string) =>
	h
		.replace(/<[^>]*>/g, ' ')
		.replace(/&amp;/g, '&')
		.replace(/&nbsp;/g, ' ')
		.replace(/\s+/g, ' ')
		.trim();
const oeffner = (h: string, merkmal: string): string[] => (h.match(/<[a-z][a-z0-9]*\b[^>]*>/g) ?? []).filter((t) => t.includes(merkmal));
const einOeffner = (h: string, merkmal: string): string => {
	const e = oeffner(h, merkmal);
	assert.equal(e.length, 1, `erwartet genau ein Element mit ${merkmal}, gefunden ${e.length}`);
	return e[0];
};
const attr = (auf: string, name: string) => auf.match(new RegExp(`\\s${name}="([^"]*)"`))?.[1] ?? null;

// ── Antworten des Endpoints (Form wie in was_steht_wo_karte.test.ts) ─────────────────────────
const z = (state: string, extra: J = {}) => ({ state, format: null, reason: null, example: null, ampel: null, mark: null, ...extra });
function orte(anzahl: number, blocks: J = {}): J {
	return {
		kind: 'vergleich', lang: 'de', stored: false, placements: { version: 1, rows: [] }, location_count: anzahl,
		columns: [
			{ stelle: 'email', subtitle: 'uebersicht', block_off: false, rests: null },
			{ stelle: 'telegram', subtitle: 'nachricht', block_off: false, rests: null },
			{ stelle: 'sms', subtitle: 'und_premium_sms', block_off: false, rests: null },
			{ stelle: 'hourly', subtitle: 'nur_email', block_off: false, rests: null },
			{ stelle: 'outlook', subtitle: 'email_und_telegram', block_off: false, rests: null }
		],
		fixed_rows: [],
		rows: [
			{ metric_id: 'wind', name: 'Wind-O', position: 0, parent: null, cells: {
				email: z('on', { format: 'raw', example: '43 km/h' }), telegram: z('on', { format: 'raw' }), sms: z('on', { example: 'W43@16' }),
				hourly: z('on', { format: 'raw' }), outlook: z('on', { format: 'raw' }) } }
		],
		sms_example: { text: 'O1 W43@16', length: 9, max_length: 160 },
		outlook_reports: ['evening'],
		blocks: { hourly: true, telegram_style: 'rich', outlook: { morning: false, evening: true }, ...blocks },
		legend: { metrics: [{ metric_id: 'wind', kuerzel: 'W', meaning: 'Wind km/h' }], fixed: [] },
		example_version: 1
	};
}

const SW = 'data-testid="was-steht-wo-show_yesterday_comparison"';

describe('#3342 Orte: Schalter "Vergleich mit gestern" in der Karte', () => {
	test('Orte + compact: Schalter gesperrt (aria-disabled), gespeicherter Wert bleibt stehen, Grund im Hinweis', async () => {
		const h = await karte(orte(3, { email_format: 'compact', show_yesterday_comparison: true }), { context: 'vergleich' });
		const sw = einOeffner(h, SW);
		assert.equal(attr(sw, 'aria-disabled'), 'true', 'bei Kompakt gesperrt');
		assert.equal(attr(sw, 'aria-checked'), 'true', 'gespeicherter Wert bleibt stehen');
		assert.ok(text(h).includes('Wirkt nur in der ausführlichen E-Mail'), 'Grund fehlt');
	});
	test('Orte + full: Schalter bedienbar, Wert wie gespeichert (Gegenprobe)', async () => {
		const h = await karte(orte(3, { email_format: 'full', show_yesterday_comparison: false }), { context: 'vergleich' });
		const sw = einOeffner(h, SW);
		assert.equal(attr(sw, 'aria-disabled'), null);
		assert.equal(attr(sw, 'aria-checked'), 'false');
	});
});
