// Issue #3381: der Verlassen-Flush startet sofort, spaetere Schreibvorgaenge DERSELBEN Trip warten auf ihn
// und uebernehmen seinen Stempel (kein 412). Ein fremder Trip (zweiter Nutzer) wird nicht aufgehalten.
// Pfadregel #1409: relativ zu DIESER Datei.
import { test, beforeEach, afterEach } from 'node:test';
import assert from 'node:assert/strict';

import { api } from '../api.ts';
import { clearEtagRegistry } from '../etagRegistry.ts';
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
