// Issue #3381: der Verlassen-Flush startet sofort, spaetere Schreibvorgaenge DERSELBEN Trip warten auf ihn
// und uebernehmen seinen Stempel (kein 412). Ein fremder Trip (zweiter Nutzer) wird nicht aufgehalten.
// Pfadregel #1409: relativ zu DIESER Datei.
import { test, beforeEach, afterEach } from 'node:test';
import assert from 'node:assert/strict';

import { api } from '../api.ts';
import { clearEtagRegistry, hatOffeneSchreibvorgaenge } from '../etagRegistry.ts';
import { createFakeTripServer, type FakeTripServer } from './fakeTripServer.ts';
import * as P from '../components/trip-detail/__tests__/tripMehrreiterPruefstand.ts';

let server: FakeTripServer;
const TRIP_B = 'trip-nutzer-b-3381';
const PFAD_B = `/api/trips/${TRIP_B}`;
const warte = (ms: number) => new Promise((r) => setTimeout(r, ms));

beforeEach(async () => {
	clearEtagRegistry();
	server = createFakeTripServer({ merge: true, latencyMs: (m) => (m === 'PUT' ? 40 : 0) });
	server.install();
	server.seed(P.TRIP_ID, P.vollerTrip());
	server.seed(TRIP_B, { ...P.vollerTrip(), id: TRIP_B, name: 'Trip von B' });
	await api.get(P.TRIP_PFAD);
	await api.get(PFAD_B);
});
afterEach(() => server.restore());

test('erster Schreibvorgang laeuft, Flush ueberholt, zweiter Schreibvorgang folgt: alle drei stehen auf dem Server (kein 412)', async () => {
	const eins = api.put(P.TRIP_PFAD, { activity: 'mtb' });
	await warte(5);
	const flush = api.put(P.TRIP_PFAD, { name: 'beim Verlassen' }, { keepalive: true });
	// wie der Wetter-Reiter: der zweite PUT wird erst nach dem ersten eingereiht
	const zwei = eins.then(() => api.put(P.TRIP_PFAD, { avalanche_regions: ['X'] }));
	await Promise.all([eins, flush, zwei]);
	const stand = server.stand(P.TRIP_ID);
	assert.equal(stand.activity, 'mtb');
	assert.equal(stand.name, 'beim Verlassen');
	assert.deepEqual(stand.avalanche_regions, ['X']);
	assert.ok(server.calls.filter((c) => c.method === 'PUT').every((c) => c.status === 200));
});

test('Trip eines zweiten Nutzers wartet nicht auf den Flush und bleibt unberuehrt', async () => {
	const eins = api.put(P.TRIP_PFAD, { activity: 'mtb' });
	await warte(5);
	const flush = api.put(P.TRIP_PFAD, { name: 'beim Verlassen' }, { keepalive: true });
	const andere = api.put(PFAD_B, { activity: 'skitour' });
	await Promise.all([eins, flush, andere]);
	const a = server.calls.find((c) => c.method === 'PUT' && c.path.endsWith(P.TRIP_ID) && !c.keepalive)!;
	const b = server.calls.find((c) => c.method === 'PUT' && c.path.endsWith(TRIP_B))!;
	assert.ok(b.startedAt < a.finishedAt, 'fremder Trip wurde aufgehalten');
	assert.equal(server.stand(TRIP_B).name, 'Trip von B');
	assert.equal(server.stand(TRIP_B).activity, 'skitour');
});

test('AC-2: Flush ohne offene Schreibvorgaenge laeuft ungereiht, die Schlange ist danach leer', async () => {
	assert.equal(hatOffeneSchreibvorgaenge(P.TRIP_ID), false);
	await api.put(P.TRIP_PFAD, { name: 'nur Flush' }, { keepalive: true });
	assert.equal(hatOffeneSchreibvorgaenge(P.TRIP_ID), false, 'Barriere haengt ohne offenen Vorgang');
	await api.put(P.TRIP_PFAD, { activity: 'mtb' });
	await warte(0);
	assert.equal(hatOffeneSchreibvorgaenge(P.TRIP_ID), false, 'Schlange wird nach Ende nicht aufgeraeumt');
});

test('gescheiterter Flush (Netzfehler) blockiert die Kette nicht', async () => {
	const eins = api.put(P.TRIP_PFAD, { activity: 'mtb' });
	await warte(5);
	const echt = globalThis.fetch;
	(globalThis as { fetch: unknown }).fetch = async (input: unknown, init?: RequestInit) => {
		if (init?.keepalive) throw new TypeError('Failed to fetch');
		return echt(input as never, init);
	};
	const flush = api.put(P.TRIP_PFAD, { name: 'beim Verlassen' }, { keepalive: true }).catch(() => 'abgelehnt');
	await eins.catch(() => undefined);
	await flush;
	// die Kette ist frei: ein weiterer Vorgang kommt zu einer Antwort (200 oder 412), haengt nicht
	const antwort = await Promise.race([api.put(P.TRIP_PFAD, { activity: 'skitour' }).then(() => 'ok', () => 'ok'), warte(2000).then(() => 'haengt')]);
	assert.equal(antwort, 'ok');
});

test('F002: nach Schreibvorgang, Flush und Folgevorgang ist die Schlange aufgeraeumt; der Folgevorgang wartet auf Flush und Vorgaenger', async () => {
	const eins = api.put(P.TRIP_PFAD, { activity: 'mtb' }); // 40 ms
	await warte(5);
	const flush = api.put(P.TRIP_PFAD, { name: 'beim Verlassen' }, { keepalive: true });
	const zwei = api.put(P.TRIP_PFAD, { avalanche_regions: ['X'] }); // hinter eins und Flush
	await Promise.all([eins, flush, zwei]);
	const puts = server.calls.filter((c) => c.method === 'PUT');
	const e = puts.find((c) => (c.anfrage as { activity?: string }).activity === 'mtb')!;
	const z = puts.find((c) => (c.anfrage as { avalanche_regions?: string[] }).avalanche_regions)!;
	const f = puts.find((c) => c.keepalive)!;
	assert.ok(z.startedAt >= e.finishedAt && z.startedAt >= f.finishedAt, 'zweiter Vorgang muss auf den ersten UND den Flush warten');
	assert.ok(puts.every((c) => c.status === 200), JSON.stringify(puts.map((c) => c.status)));
	await warte(0);
	assert.equal(hatOffeneSchreibvorgaenge(P.TRIP_ID), false, 'Schlange nach Barriere nicht aufgeraeumt');
});

test('F002b: Flush ist der letzte Vorgang nach einem laufenden Schreibvorgang: die Schlange ist danach leer', async () => {
	const eins = api.put(P.TRIP_PFAD, { activity: 'mtb' });
	await warte(5);
	const flush = api.put(P.TRIP_PFAD, { name: 'beim Verlassen' }, { keepalive: true });
	await Promise.all([eins, flush]);
	await warte(10);
	assert.equal(hatOffeneSchreibvorgaenge(P.TRIP_ID), false, 'Barriere raeumt die Schlange nicht auf');
});

test('AC-1 (F-ADV1): Flush kommt beim Server an, solange der erste Schreibvorgang noch keine Antwort hat', async () => {
	// Der Fake-Server nimmt den ersten PUT an, haelt die Antwort aber zurueck, bis `freigeben()` laeuft.
	const echt = globalThis.fetch;
	let freigeben!: () => void;
	const antwortGesperrt = new Promise<void>((r) => { freigeben = r; });
	let ersterAntwortet = false;
	let flushAngekommenVorAntwort: boolean | null = null;
	(globalThis as { fetch: unknown }).fetch = async (input: unknown, init?: RequestInit) => {
		if (init?.method === 'PUT' && init.keepalive) flushAngekommenVorAntwort = !ersterAntwortet;
		const res = await echt(input as never, init);
		if (init?.method === 'PUT' && !init.keepalive) {
			await antwortGesperrt;
			ersterAntwortet = true;
		}
		return res;
	};
	try {
		const eins = api.put(P.TRIP_PFAD, { activity: 'mtb' });
		await warte(5);
		const flush = api.put(P.TRIP_PFAD, { name: 'beim Verlassen' }, { keepalive: true });
		await warte(100); // weit laenger als die Server-Latenz (40 ms): der Flush ist laengst durch, eins haengt
		assert.equal(flushAngekommenVorAntwort, true, 'Flush wartet hinter dem haengenden Vorgaenger (kam nicht beim Server an)');
		assert.equal(ersterAntwortet, false);
		freigeben();
		await Promise.all([eins, flush]);
		assert.equal(server.stand(P.TRIP_ID).name, 'beim Verlassen');
	} finally {
		freigeben();
		(globalThis as { fetch: unknown }).fetch = echt;
	}
});
