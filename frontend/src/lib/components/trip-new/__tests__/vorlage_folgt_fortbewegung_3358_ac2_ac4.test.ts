// #3358 AC-2 und AC-4 (eigene Datei, gleiche Messweise wie vorlage_folgt_fortbewegung_3358.test.ts).
// Issue #3020 R1 (E101 bis E105; Spec docs/specs/modules/rework_3020_altbausteine_entfernen.md, AC-6) — Vorlage im
// Reiter Wetter und Fortbewegung des Trips (#3196 AC-7).
//   E102 (gilt heute, muss halten): Bearbeiten eines Trips mit Fortbewegung Rad lässt Vorlage und Metrikwahl stehen,
//        das Öffnen schreibt nichts.
//   E101, E103 bis E105 (#3358, behoben, vorher `todo`): beim Anlegen folgt die Vorlage der Fortbewegung.
//
// Messweise: das ECHTE Instanz-Skript von WetterTabInhalt.svelte (tripMehrreiterPruefstand) mit den echten Antworten
// von /api/metrics und /api/templates; im Bearbeiten samt echter Karte, echtem Speicherer und Ersatz-Server.
// Den Trip mit `tempo` reicht der Anlege-Editor dem Reiter als `trip` (`wetterAnlegeTrip`).
//
//   cd frontend && npm test -- src/lib/components/trip-new/__tests__/vorlage_folgt_fortbewegung_3358.test.ts

import { test, describe, beforeEach, afterEach } from 'node:test';
import assert from 'node:assert/strict';

import { createFakeTripServer, type FakeTripServer } from '../../../__tests__/fakeTripServer.ts';
import { api } from '../../../api.ts';
import { clearEtagRegistry } from '../../../etagRegistry.ts';
import { effekteVon } from '../../shared/__tests__/svelteInstanzPruefstand.ts';
import { live } from '../../shared/wetter-tab/__tests__/wetterTabDaten.ts';
import * as P from '../../trip-detail/__tests__/tripMehrreiterPruefstand.ts';

type J = any; // eslint-disable-line @typescript-eslint/no-explicit-any

const daten = (): Record<string, unknown> => ({ '/api/metrics': live().metrics, '/api/templates': live().templates, '/api/metric-presets': [] });
/** Ohne abgeleitete Kinder (Temperatur), damit genau die gespeicherte Wahl in der Auswahl steht. */
const WAHL = ['gust', 'visibility', 'uv_index'];

let server: FakeTripServer;
beforeEach(() => {
	clearEtagRegistry();
	server = createFakeTripServer({ merge: true });
	server.install();
});
afterEach(() => server.restore());
const schreibend = () => server.calls.filter((c) => c.method !== 'GET');

function tripMitRad(): J {
	const doc: J = P.vollerTrip();
	doc.tempo = { fortbewegung: 'rad', grundtempo_kmh: 15 };
	doc.display_config = {
		...doc.display_config,
		ampel: { template: 'alpen-trekking' },
		metrics: [
			...WAHL.map((metric_id) => ({ metric_id, enabled: true, aggregations: ['max'] })),
			{ metric_id: 'wind', enabled: false, aggregations: ['max'] }
		]
	};
	return doc;
}
const gewaehlt = (metrics: J[]): string[] => metrics.filter((m) => m.enabled).map((m) => m.metric_id);


async function anlegen(trip: J, staende: J[]) {
	const inst = await P.bauen(P.DATEI.wetter, { ...P.LAUFZEIT, context: 'route', trip, createMode: true, onAnlegeStand: (s: J) => staende.push(s) });
	const effekte = () => {
		for (const e of effekteVon(inst.ast, inst.quelle, inst.u)) e();
	};
	await P.mitAntworten(daten(), () => inst.u.laden());
	assert.equal(inst.u.phase, 'bereit', 'Messaufbau: Reiter Wetter nicht geladen');
	effekte();
	return { inst, effekte };
}
const neuerTrip = (f: string, kmh: number): J => ({ id: '__new__', name: 'Neu', stages: [], tempo: { fortbewegung: f, grundtempo_kmh: kmh }, display_config: { channels: { email: true } } });

describe('AC-2: eigene Wahl bleibt beim Wechsel der Fortbewegung', () => {
	test('selbst gewählte Vorlage bleibt, auch wenn danach MTB gewählt wird', async () => {
		const { inst, effekte } = await anlegen(neuerTrip('fuss', 4), []);
		assert.equal(inst.u.stand.vorlageId, 'alpen-trekking');
		inst.u.vorlageSetzen(inst.u.stand && (await import('../../shared/wetter-tab/wetterZustand.ts')).mitVorlage(inst.u.stand, 'skitouren', inst.u.daten.vorlagen, 'route', {}));
		assert.equal(inst.u.stand.vorlageId, 'skitouren');
		inst.u.trip = { ...neuerTrip('mtb', 10) };
		effekte();
		assert.equal(inst.u.stand.vorlageId, 'skitouren');
	});
	test('entfernte Metrik bleibt entfernt, Wechsel auf Ski ändert nichts', async () => {
		const { inst, effekte } = await anlegen(neuerTrip('fuss', 4), []);
		inst.u.entfernen('wind');
		const wahl = [...inst.u.stand.auswahl];
		inst.u.trip = neuerTrip('ski', 3);
		effekte();
		assert.deepEqual([...inst.u.stand.auswahl], wahl);
		assert.ok(!inst.u.stand.auswahl.includes('wind'));
		assert.equal(inst.u.stand.vorlageId, 'alpen-trekking');
	});
});

describe('AC-4: Neuaufbau mit gemeldeter Ampel überschreibt die Vorlage nicht', () => {
	test('Trip trägt schon eine Ampel (Vorlage skitouren), Fortbewegung Rad ändert sie nicht', async () => {
		const trip = neuerTrip('rad', 15);
		trip.display_config.ampel = { template: 'skitouren' };
		const staende: J[] = [];
		const { inst } = await anlegen(trip, staende);
		assert.equal(inst.u.stand.vorlageId, 'skitouren');
		assert.ok(staende.every((s) => s.weatherConfig.ampel.template === 'skitouren'), 'der Anlege-POST trägt die gemeldete Vorlage');
	});
});

// Adversary #3358: Lücken der Mutations-Gegenprobe.
describe('AC-1 (Adversary): ohne eigene Handlung folgt die Vorlage auch einem zweiten Wechsel', () => {
	test('zu Fuß -> Rad -> Ski: jede Wahl setzt die Vorlage, der Anlege-POST trägt die letzte', async () => {
		const staende: J[] = [];
		const { inst, effekte } = await anlegen(neuerTrip('fuss', 4), staende);
		assert.equal(inst.u.stand.vorlageId, 'alpen-trekking');
		inst.u.trip = neuerTrip('rad', 15);
		effekte();
		assert.equal(inst.u.stand.vorlageId, 'radtour');
		inst.u.trip = neuerTrip('ski', 3);
		effekte();
		assert.equal(inst.u.stand.vorlageId, 'skitouren');
		assert.equal(staende.at(-1)?.weatherConfig.ampel.template, 'skitouren', 'der Anlege-POST trägt die letzte Vorlage');
	});
});

describe('Zuordnung (Adversary): Vorlage fehlt im Katalog', () => {
	test('vorlageFuerFortbewegung liefert null statt einer unbekannten ID; ohne Tempo ebenfalls null', async () => {
		const { vorlageFuerFortbewegung } = await import('../../shared/wetter-tab/vorlageFortbewegung.ts');
		assert.equal(vorlageFuerFortbewegung({ fortbewegung: 'rad', grundtempo_kmh: 15 }, { 'alpen-trekking': {} }), null);
		assert.equal(vorlageFuerFortbewegung({ fortbewegung: 'rad', grundtempo_kmh: 15 }, { radtour: {} }), 'radtour');
		assert.equal(vorlageFuerFortbewegung(undefined, { radtour: {} }), null);
	});
});

describe('AC-3 (Adversary): Bearbeiten eines Trips mit Rad ohne gespeicherte Ampel', () => {
	test('Vorlage wird nicht auf Radtour umgestellt, Öffnen schreibt nichts', async () => {
		const doc = tripMitRad();
		delete doc.display_config.ampel;
		server.seed(P.TRIP_ID, doc);
		await api.get(P.TRIP_PFAD);
		const ctl = P.erstelleController();
		const inst = await P.bauen(P.DATEI.wetter, { ...P.LAUFZEIT, context: 'route', trip: doc, createMode: false, saveController: ctl });
		await P.mitAntworten(daten(), () => inst.u.laden());
		const vorher = inst.u.stand.vorlageId;
		for (const e of effekteVon(inst.ast, inst.quelle, inst.u)) e();
		assert.notEqual(inst.u.stand.vorlageId, 'radtour');
		assert.equal(inst.u.stand.vorlageId, vorher);
		assert.deepEqual(schreibend().map((c) => [c.method, c.path]), []);
	});
});
