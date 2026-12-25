// Orte-Anlegen (`/compare/new`): der Schritt Zustellung endet nach dem Reiter Zustellung, ohne den alten
// Alarme-Block (AlarmeTab) — auch bei fertig geladenem Groessen-Katalog.
//
// Spec: docs/specs/fast/feat-3962-anlegen-ohne-alarme-baustein.md (AC-2). Loest
// vergleich_anlegen_alarme_createmode_3333 ab (AC-10: keine zweite Bedienstelle neben dem Reiter Zustellung);
// ohne Block gilt das ohne Einschraenkung.
//
// Der Block erschien erst, NACHDEM onMount den Katalog geladen hatte — im Server-Render nie. Daher:
//   1. ECHTES Instanz-Skript des Editors, onMount ECHT ausgefuehrt, Katalog geladen (belegt).
//   2. Der Markup-Baum mit den ECHTEN {#if}-Bedingungen in diesem Zustand ausgewertet: welche Bausteine
//      stehen im Schritt Zustellung wirklich auf der Seite?
//
//   cd frontend && npm test -- src/lib/components/compare-new/__tests__/vergleich_anlegen_ohne_alarme_block_3962.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { findeKomponenten, werte, ohneTypen, type Knoten } from '../../shared/__tests__/svelteInstanzPruefstand.ts';
import { COMPARE_EDITOR, editorUmgebung, mountenUndWarten, derivedNeu, importQuelle } from '../../shared/__tests__/standardwerteEditorPruefstand.ts';
import { MATCH_MEDIA } from '../../shared/__tests__/compareNeuEditorPruefstand.ts';

const HIER = dirname(fileURLToPath(import.meta.url));
const KATALOG = readFileSync(join(HIER, '..', '..', 'shared', 'weather-metrics-tab', '__tests__', 'fixtures', 'f5_compare_metrics.json'), 'utf-8');

/** Bausteine, die bei diesem Zustand sichtbar gemountet sind (Quelltext-Reihenfolge; {#if} echt ausgewertet). */
function gemountet(ast: Knoten, quelle: string, u: Knoten): string[] {
	const namen: string[] = [];
	(function lauf(n: unknown): void {
		if (n === null || typeof n !== 'object') return;
		if (Array.isArray(n)) return n.forEach(lauf);
		const k = n as Knoten;
		// {#snippet}/{#each}-Ruempfe haben eigene Bindungen (hier nicht auswertbar); der dritte Test zaehlt sie mit.
		if (k.type === 'SnippetBlock' || k.type === 'EachBlock') return;
		if (k.type === 'IfBlock') return lauf(werte(ohneTypen(quelle, k.test), u) ? k.consequent : k.alternate);
		if (k.type === 'Component') namen.push(k.name);
		for (const f of Object.keys(k)) if (f !== 'parent' && f !== 'loc') lauf(k[f]);
	})(ast.fragment);
	return namen;
}

async function editorMitKatalog(isMobileViewport: boolean) {
	const original = globalThis.fetch;
	globalThis.fetch = (async (input: unknown) => {
		const pfad = new URL(String(input), 'http://gz.invalid').pathname;
		return new Response(pfad === '/api/compare/metrics' ? KATALOG : '[]', { status: 200, headers: { 'content-type': 'application/json' } });
	}) as typeof fetch;
	try {
		const e = await editorUmgebung(COMPARE_EDITOR, {
			stateOverride: { name: 'Neu-3962', pickedIds: ['loc-a', 'loc-b'], activeTab: 'zustellung', zustellungVisited: true, metrikenVisited: true, isMobileViewport },
			vorlage: null,
			locations: [],
			window: { matchMedia: () => ({ ...MATCH_MEDIA.matchMedia(), matches: isMobileViewport }) }
		});
		await mountenUndWarten(e);
		assert.ok(e.u.metrikKatalog.length > 0, 'Messaufbau: Groessen-Katalog nicht geladen — der Test waere wertlos');
		derivedNeu(e);
		return e;
	} finally {
		globalThis.fetch = original;
	}
}

describe('#3962 AC-2: Orte-Anlegen, Schritt Zustellung mit geladenem Katalog', () => {
	for (const mobil of [false, true]) {
		test(`${mobil ? 'Handy' : 'Computer'}: Reiter Zustellung genau einmal, kein alter Alarme-Block`, async () => {
			const e = await editorMitKatalog(mobil);
			assert.equal(e.u.isMobileViewport, mobil, 'Messaufbau: Ansicht');
			const namen = gemountet(e.ast, e.quelle, e.u);
			assert.equal(namen.filter((n) => n === 'ZustellungTab').length, 1, `Reiter Zustellung nicht genau einmal: ${namen.join(', ')}`);
			assert.equal(namen.includes('AlarmeTab'), false, `alter Alarme-Block im Schritt Zustellung: ${namen.join(', ')}`);
		});
	}

	test('kein Schritt und keine Bedingung bettet den Block ein; er ist nicht mehr importiert', async () => {
		const e = await editorMitKatalog(false);
		assert.equal(findeKomponenten(e.ast, 'ZustellungTab').length, 2, 'Messaufbau: Desktop + Mobil');
		assert.equal(findeKomponenten(e.ast, 'AlarmeTab').length, 0, 'AlarmeTab noch eingebettet');
		assert.equal(importQuelle(e.ast, 'AlarmeTab'), null, 'AlarmeTab noch importiert');
	});
});
