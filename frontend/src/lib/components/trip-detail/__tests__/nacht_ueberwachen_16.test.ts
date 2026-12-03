// TDD RED: Issue #16 (Workflow feat-16-nacht-ueberwachen) — Häkchen „Nacht nach dieser Etappe überwachen“.
// Spec: docs/specs/modules/feat_16_nacht_ueberwachen.md — AC-1, AC-2, AC-3, AC-12
//
// Gemessen am Wirkort, ECHTE Komponenten, kein Mock (Harness wie tempo_je_etappe_3197.test.ts):
//   - EditStagesPanelNew serverseitig gerendert: Hub-Liste und Handy-Karte (StageCardM) zeigen je
//     Etappe MIT Wegpunkten ein Häkchen [data-testid=etappen-nacht-wache] / [stage-cardm-nacht-wache],
//     Pausentag keines; gesetzt ist es nur bei der Etappe mit night_watch: true.
//   - Das ECHTE Instanz-Skript des Panels: `nachtWacheSetzen(id, an)` setzt night_watch nur bei der
//     einen Etappe, lässt alle anderen Felder stehen, entfernt das Feld beim Abwählen vollständig
//     (kein `false`, kein `undefined`-Schlüssel) und löst das Speichern aus.
//   - Katalogtext de/en.
//
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types \
//     --experimental-test-module-mocks --test src/lib/components/trip-detail/__tests__/nacht_ueberwachen_16.test.ts

import { test, describe, afterEach } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { readFileSync } from 'node:fs';
import { pathToFileURL } from 'node:url';

const T = await import('./f9Pruefstand.ts');
const { render } = await import('svelte/server');
const { createRawSnippet } = await import('svelte');
const P = await import('../../shared/__tests__/svelteInstanzPruefstand.ts');
const { baum, alle } = await import('../../shared/hub-kopf/__tests__/htmlBaum.ts');
type Knoten = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any

const PANEL = path.join(T.KOMP, 'edit', 'EditStagesPanelNew.svelte');
const { locale, trFor } = T;
afterEach(() => locale.set('de'));

const TABELLE = JSON.parse(readFileSync(path.resolve(T.FRONTEND, '..', 'tests', 'fixtures', 'naismith_dav_paritaet.json'), 'utf-8'));
const UE = TABELLE.etappen_ueberschreibung;
const TRIP_TEMPO = UE.tempo;
const PAUSE = { id: 'S3', name: 'Ruhetag', date: '2026-07-03', waypoints: [] };
const etappen = (wach: string[] = []) => [
	...structuredClone(UE.stages).map((s: Knoten) => (wach.includes(s.id) ? { ...s, night_watch: true } : s)),
	structuredClone(PAUSE)
];

const variante = async (ersetzungen: [string, string][]) =>
	(await import(`${pathToFileURL(PANEL).href}?f8variante=${Buffer.from(JSON.stringify(ersetzungen)).toString('base64url')}`)).default;
const kopf = () => createRawSnippet(() => ({ render: () => '<div data-testid="probe-kopf">Etappen</div>' }));
const mitTestid = (b: Knoten, id: string) => alle(b as never, (n: Knoten) => n.attrs['data-testid'] === id);

async function listeBaum(lang: 'de' | 'en', wach: string[]): Promise<Knoten> {
	const K = await variante([]);
	locale.set(lang);
	return baum(render(K, { props: { stages: etappen(wach), tripId: 't', showSave: false, tempo: TRIP_TEMPO, kopf: kopf(), listeZuerst: true } }).body);
}

describe('#16 Häkchen in der Hub-Liste', () => {
	for (const lang of ['de', 'en'] as const) {
		test(`${lang}: je Etappe mit Wegpunkten ein Häkchen, nur S2 gesetzt, Pausentag keines, Beschriftung aus dem Katalog`, async () => {
			const b = await listeBaum(lang, ['S2']);
			const zeilen = mitTestid(b, 'etappen-liste-zeile');
			assert.equal(zeilen.length, 3);
			const boxen = zeilen.map((z) => mitTestid(z, 'etappen-nacht-wache'));
			assert.equal(boxen[0].length, 1, 'S1: Häkchen fehlt');
			assert.equal(boxen[1].length, 1, 'S2: Häkchen fehlt');
			assert.equal(boxen[2].length, 0, 'Pausentag zeigt ein Häkchen');
			assert.equal(boxen[0][0].tag, 'input');
			assert.equal(boxen[0][0].attrs.type, 'checkbox');
			assert.ok('checked' in boxen[1][0].attrs, 'S2: Häkchen nicht gesetzt');
			assert.ok(!('checked' in boxen[0][0].attrs), 'S1: Häkchen fälschlich gesetzt');
			const label = trFor(lang, 'trip.etappe.nacht_ueberwachen');
			assert.ok(label && !label.startsWith('trip.'), `Katalog ${lang}: Schlüssel fehlt`);
			assert.notEqual(trFor('de', 'trip.etappe.nacht_ueberwachen'), trFor('en', 'trip.etappe.nacht_ueberwachen'));
		});
	}

	test('Mobil (StageCardM): Häkchen je Etappe mit Wegpunkten, nur S2 gesetzt', async () => {
		const K = await variante([['let isMobileViewport = $state(false);', 'let isMobileViewport = $state(true);']]);
		const b = baum(render(K, { props: { stages: etappen(['S2']), tripId: 't', showSave: false, tempo: TRIP_TEMPO } }).body);
		const boxen = mitTestid(b, 'stage-cardm-nacht-wache');
		assert.equal(boxen.length, 2, 'Pausentag oder Etappe ohne Häkchen');
		assert.deepEqual(boxen.map((x) => 'checked' in x.attrs), [false, true]);
	});
});

describe('#16 nachtWacheSetzen im echten Panel-Skript', () => {
	async function panel(stages: unknown[]) {
		const gespeichert: number[] = [];
		const { u } = await P.umgebungFuer(PANEL, {
			stages,
			tripId: 't',
			showSave: false,
			tempo: { ...TRIP_TEMPO },
			scheduleSave: () => gespeichert.push(1)
		});
		assert.equal(typeof u.nachtWacheSetzen, 'function', 'Messaufbau: nachtWacheSetzen nicht herleitbar');
		return { u, gespeichert };
	}

	test('Anwählen setzt night_watch nur bei S2, übrige Felder bleiben, Speichern wird ausgelöst', async () => {
		const p = await panel(etappen());
		const vorher = structuredClone(p.u.stages);
		p.u.nachtWacheSetzen('S2', true);
		assert.deepEqual(p.u.stages.map((s: Knoten) => s.night_watch), [undefined, true, undefined]);
		const ohne = p.u.stages.map(({ night_watch: _n, ...s }: Knoten) => s);
		assert.deepEqual(ohne, vorher, 'andere Felder verändert');
		assert.ok(p.gespeichert.length >= 1, 'kein Speichern ausgelöst');
	});

	test('Abwählen entfernt das Feld vollständig (kein false, kein leerer Schlüssel)', async () => {
		const p = await panel(etappen(['S2']));
		p.u.nachtWacheSetzen('S2', false);
		for (const s of p.u.stages) assert.ok(!('night_watch' in s), `${s.id}: night_watch bleibt stehen`);
		assert.ok(p.gespeichert.length >= 1);
	});

	test('Etappentempo-Änderung an derselben Etappe lässt night_watch stehen (AC-2)', async () => {
		const p = await panel(etappen(['S2']));
		p.u.etappenTempoSetzen('S2', { fortbewegung: 'fuss', grundtempo_kmh: 5 });
		const s2 = p.u.stages.find((s: Knoten) => s.id === 'S2');
		assert.equal(s2.night_watch, true);
		assert.equal(s2.grundtempo_kmh, 5);
	});
});
