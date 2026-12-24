// Fix-Loop 3 Issue #2794 S3a Teil-PR 3, Befund C3: Trip anlegen — „Amtliche Warnungen" hatte
// zwei Eigentuemer. Jeder Stand-Bericht des Reiters Wetter ueberschrieb den Schalter im Schritt
// Zustellung (AlarmeTab); die Geste dort floss nicht in den Wetter-Zustand zurueck. Folge: der
// Schalter sprang nach einem Schrittwechsel zurueck, und der Startwert war „an" statt der
// Neuanlage-Vorgabe „aus" (#1258, api_contract `official_warnings`).
//
// Tech-Lead-Entscheid (fix-loop-3.md): die Neuanlage-Vorgabe `official_warnings.enabled=false`
// bleibt; die ODER-Lese-Regel (AC-20) betrifft bestehende Abos, nicht die Vorbelegung. EIN
// Eigentuemer je Wert (AC-38-Geist): der Alarm-Zustand des Editors. Der Reiter Wetter liest ihn und
// schreibt ihn nur per Geste; der POST traegt beide Warn-Felder mit demselben Wert (AC-20).
//
// Umgestellt mit #3962: der zweite Schalter im Schritt Zustellung (alter Alarme-Block) ist entfallen,
// die einzige Bedienstelle ist der Schritt Wetter. Die Faelle „Geste in der Zustellung" (samt Neuaufbau
// des Reiters Wetter per {#key}) haben damit keinen Ausloeser mehr.
//
// Gemessen dort, wo es WIRKT: die ECHTEN Instanz-Skripte von TripNewEditor.svelte und
// WetterTab.svelte, verbunden wie im Markup (Muster f002_trip_anlegen_ampel_im_post.test.ts).
// Referenz-Repro im Browser: frontend/e2e/gewitter-absolutregel-gesperrt.spec.ts:162,175.
//
//   cd frontend && npm test -- src/lib/components/trip-new/__tests__/fixloop3_c3_amtliche_warnungen_ein_eigentuemer.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { umgebungFuer, findeKomponenten, ohneTypen, werte, type Knoten } from '../../shared/__tests__/svelteInstanzPruefstand.ts';
import { aufloesungPost, live } from '../../shared/wetter-tab/__tests__/wetterTabDaten.ts';
import * as Z from '../../shared/wetter-tab/wetterZustand.ts';
import * as L from '../tripNewLogic.ts';

const HIER = dirname(fileURLToPath(import.meta.url));
const EDITOR = join(HIER, '..', 'TripNewEditor.svelte');
const WETTER_TAB = join(HIER, '..', '..', 'organisms', 'wetter-tab', 'WetterTabInhalt.svelte');

const LIVE_API = {
	get: async (pfad: string) => {
		const d = live();
		if (pfad === '/api/metrics') return d.metrics;
		if (pfad === '/api/templates') return d.templates;
		if (pfad === '/api/metric-presets') return [];
		throw new Error(`unerwartet: ${pfad}`);
	},
	post: aufloesungPost()
};

const deklaration = (ast: Knoten, name: string): Knoten | undefined =>
	(ast.instance.content.body as Knoten[])
		.filter((s) => s.type === 'VariableDeclaration')
		.flatMap((s) => s.declarations as Knoten[])
		.find((d) => d.id?.name === name);

async function editor() {
	const gesendet: Array<{ url: string; payload: Knoten }> = [];
	const { ast, quelle, u } = await umgebungFuer(EDITOR, {
		stateOverride: undefined,
		untrack: (fn: () => unknown) => fn(),
		api: {
			post: async (url: string, payload: Knoten) => {
				gesendet.push({ url, payload });
				return { id: 'neu-1' };
			}
		}
	});
	const decl = deklaration(ast, 'wetterAnlegeTrip');
	const stub = deklaration(ast, 'stubTrip');
	assert.ok(decl && stub, 'Messaufbau: wetterAnlegeTrip/stubTrip fehlen im Editor');
	const neuAbleiten = () => {
		u.stubTrip = werte(ohneTypen(quelle, stub.init), u);
		return werte(ohneTypen(quelle, decl.init), u) as Z.AboSicht;
	};
	return { ast, quelle, u, gesendet, neuAbleiten };
}
type Ed = Awaited<ReturnType<typeof editor>>;

async function wetterTabMontieren(ed: Ed): Promise<Knoten> {
	const { u } = await umgebungFuer(WETTER_TAB, {
		context: 'route',
		trip: ed.neuAbleiten(),
		preset: undefined,
		createMode: true,
		saveController: undefined,
		enqueueHubWrite: undefined,
		onTripUpdate: undefined,
		onCompareUpdate: undefined,
		onAnlegeStand: (n: unknown) => ed.u.handleWetterAnlegeStand(n),
		api: LIVE_API
	});
	await u.laden();
	assert.equal(u.phase, 'bereit', 'Messaufbau: WetterTab hat nicht geladen');
	return u;
}

async function warnFelderImPost(ed: Ed): Promise<{ alerts: unknown; ow: unknown }> {
	ed.u.ready = true;
	const id = await ed.u.buildAndSave();
	assert.equal(id, 'neu-1', `buildAndSave scheiterte: ${ed.u.saveError}`);
	const p = ed.gesendet.at(-1)!.payload;
	return { alerts: p.official_alerts_enabled, ow: (p.official_warnings as Knoten | undefined)?.enabled };
}

/** Der eine Eigentuemer des Werts im Editor. */
const warnungenImEditor = (ed: Ed): boolean => ed.u.alarm.officialWarningsEnabled;

describe('C3 Kern: ein Bericht des Reiters Wetter uebernimmt den Warn-Schalter nur bei einer Geste dort', () => {
	test('warnungenNachWetterBericht: erster Bericht, Echo und Geste', () => {
		assert.equal(typeof L.warnungenNachWetterBericht, 'function', 'tripNewLogic.warnungenNachWetterBericht fehlt');
		// erster Bericht eines Reiters: Lesart, keine Geste — der Editor-Wert bleibt
		assert.equal(L.warnungenNachWetterBericht(false, undefined, true), false);
		// Echo eines veralteten Werts nach einer Geste im Schritt Zustellung — bleibt
		assert.equal(L.warnungenNachWetterBericht(true, false, false), true);
		// Geste im Reiter Wetter (Wert aendert sich gegenueber seinem letzten Bericht)
		assert.equal(L.warnungenNachWetterBericht(false, false, true), true);
		assert.equal(L.warnungenNachWetterBericht(true, true, false), false);
	});
});

describe('C3: Trip anlegen — „Amtliche Warnungen" mit einem Eigentuemer', () => {
	// Umgestellt (#3047 Runde 7, Paket p11): Spec feat_3047 „Nachtrag Runde 7", PO 2026-11-16
	// „Amtliche Warnungen Neuanlage" loest #1258 AC-4 (Vorgabe „aus") ab — neue Trips bekommen
	// Warnungen im Briefing UND als Alarm; der POST traegt beide Felder ausdruecklich `true`.
	test('ohne Geste: Neuanlage-Vorgabe „an" im Reiter Wetter, im Editor und im POST (beide Felder true)', async () => {
		const ed = await editor();
		const wt = await wetterTabMontieren(ed);
		assert.equal(wt.stand.warnungenAn, true, 'Reiter Wetter startet nicht mit der Neuanlage-Vorgabe „an"');
		assert.equal(warnungenImEditor(ed), true, 'Editor startet bei Neuanlage nicht mit „an"');
		assert.deepEqual(await warnFelderImPost(ed), { alerts: true, ow: true });
	});

	test('Geste im Reiter Wetter erreicht den Editor und den POST; ein Neuaufbau (Desktop ↔ Mobil) behaelt sie', async () => {
		const ed = await editor();
		const wt = await wetterTabMontieren(ed);
		const ziel = !wt.stand.warnungenAn;
		wt.aendern({ ...wt.stand, warnungenAn: ziel });
		assert.equal(warnungenImEditor(ed), ziel, 'Geste im Reiter Wetter kommt im Editor nicht an');
		wt.aendern(Z.mitAlarmAb(wt.stand, 'gust', 'red')); // spaetere andere Aenderung im Reiter Wetter
		assert.equal(warnungenImEditor(ed), ziel, 'ein spaeterer Bericht hat die Geste ueberschrieben');
		const wt2 = await wetterTabMontieren(ed);
		assert.equal(wt2.stand.warnungenAn, ziel, 'neu aufgebauter Reiter Wetter zeigt die Geste nicht');
		assert.deepEqual(await warnFelderImPost(ed), { alerts: ziel, ow: ziel });
	});

	test('#3962: der Reiter Wetter ist die einzige Bedienstelle — je Ansicht ein WetterTab, kein alter Alarme-Block', async () => {
		const ed = await editor();
		assert.equal(findeKomponenten(ed.ast, 'WetterTab').length, 2, 'Messaufbau: Desktop + Mobil');
		assert.equal(findeKomponenten(ed.ast, 'AlarmeTab').length, 0, 'zweiter Warn-Schalter (alter Alarme-Block) noch eingebaut');
	});
});
