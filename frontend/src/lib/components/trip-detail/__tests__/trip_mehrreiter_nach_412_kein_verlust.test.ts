// TDD RED — Issue #1433, Bug-Test W1 (AC-1, AC-2, AC-18):
// Nach einem Speicherkonflikt (412) in Reiter A darf ein Speichern aus Reiter B
// die FREMDE Aenderung auf dem Server nicht ueberschreiben, und die
// Konfliktanzeige „Nochmal speichern" muss stehen bleiben.
//
// Spec: docs/specs/bugfix/trip_mehrreiter_konfliktschutz.md — Test Plan W1,
//       AC-1, AC-2, AC-18.
//
// Heute rot, weil (a) `api.ts:136` den ETag nach 412 verwirft — Reiter B
// schreibt danach OHNE If-Match mit der veralteten Vollkopie von display_config
// (Fremdaenderung weg), und (b) `schedule()`/`doSave()` den Zustand `conflict`
// ueber `setSaving()` verlassen (Anzeige verschwindet).
//
// Wo die Zusicherung wirkt: gelesen wird der SERVER-STAND im Ersatz-Server
// (Go-Merge) NACH dem Zusammenspiel zweier echter Reiter (Zustellung, Wetter,
// Etappen; #3969: vorher der Alarme-Baustein) ueber EINEN gemeinsamen Controller — nicht die Form
// einer Nutzlast. Die Reiter laufen mit ihren echten Instanz-Skripten.
//
// Ausfuehren:
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types \
//     --experimental-test-module-mocks --test \
//     src/lib/components/trip-detail/__tests__/trip_mehrreiter_nach_412_kein_verlust.test.ts

import { test, describe, beforeEach, afterEach } from 'node:test';
import assert from 'node:assert/strict';

import { api } from '../../../api.ts';
import { clearEtagRegistry } from '../../../etagRegistry.ts';
import { createFakeTripServer, type FakeTripServer } from '../../../__tests__/fakeTripServer.ts';
import * as P from './tripMehrreiterPruefstand.ts';

let server: FakeTripServer;

/** Die Fremdaenderung: ein anderer Tab / der Python-Core setzt `metrics` neu. */
const FREMDE_METRIKEN = [{ metric_id: 'cape', enabled: true, aggregations: ['max'] }];
/** #3297: Aenderung des zweiten Reiters (Tempo, Etappen). */
const TEMPO_B = { fortbewegung: 'ski', grundtempo_kmh: 3 };

beforeEach(async () => {
	clearEtagRegistry();
	server = createFakeTripServer({ merge: true });
	server.install();
	server.seed(P.TRIP_ID, P.vollerTrip());
	// Reiter A und B haben die Seite mit diesem Stand geladen (ETag bekannt) ...
	await api.get(P.TRIP_PFAD);
	// ... danach aendert jemand anderes die Metriken.
	server.foreignWrite(P.TRIP_ID, { display_config: { metrics: FREMDE_METRIKEN } });
});
afterEach(() => server.restore());

const puts = () => server.calls.filter((c) => c.method === 'PUT');
const metrikenAufServer = () => (server.stand(P.TRIP_ID).display_config as Record<string, unknown>).metrics;

/** Reiter A speichert eine Alarm-Einstellung ⇒ 412 ⇒ Konflikt. A ist Zustellung (Dringlichkeit) oder, wo B selbst
 *  Zustellung ist oder `display_config` geprueft wird, Wetter („Alarm ab“): A und B bleiben zwei verschiedene Reiter. */
async function konfliktInReiterA(a: P.Aufbau, reiter: 'zustellung' | 'wetter' = 'zustellung'): Promise<void> {
	if (reiter === 'zustellung') (await P.zustellungReiter(a)).dringlichkeitAendern('sms', 'LOW');
	else (await P.wetterReiter(a)).alarmAb('wind', 'red');
	await P.fertig(a.ctl);
	assert.equal(puts().length, 1, 'Messaufbau: Reiter A hat genau einen PUT abgesetzt');
	assert.equal(puts()[0].status, 412, 'Vorbedingung: der Server lehnt den veralteten Stand ab');
	assert.equal(a.ctl.state, 'conflict', 'Vorbedingung: „Nochmal speichern" wird angeboten');
}

describe('W1 / AC-1: Fremdaenderung ueberlebt ein Speichern aus Reiter B nach dem Konflikt in Reiter A', () => {
	test('B = Tempo: Server-`metrics` bleibt die Fremdaenderung, B-PUT traegt If-Match und bekommt 412', async () => {
		const a = P.neuerAufbau();
		await konfliktInReiterA(a);
		const ifMatchA = puts()[0].ifMatch;
		assert.ok(ifMatchA, 'Vorbedingung: der PUT von A trug If-Match');

		// Reiterwechsel: A ist ausgehaengt, B speichert ueber denselben Controller.
		// #3297/#3020: B war der Alt-Reiter Wetter-Metriken (shared/WeatherMetricsTab, geloescht); jetzt
		// der live gemountete Tempo-Reiter (Etappen) — derselbe Mehrreiter-Mechanismus.
		const b = await P.tempoReiter(a);
		await b.aendern(TEMPO_B);

		assert.deepEqual(
			metrikenAufServer(),
			FREMDE_METRIKEN,
			'Reiter B hat die fremde Aenderung an display_config.metrics ueberschrieben (veralteter Spread ohne If-Match)'
		);
		const bPuts = puts().slice(1);
		assert.ok(bPuts.length >= 1, 'Messaufbau: Reiter B muss mindestens einen PUT abgesetzt haben');
		for (const p of bPuts) {
			assert.equal(p.ifMatch, ifMatchA, `B-PUT ${p.path} muss das ALTE If-Match tragen (kein unbedingtes Schreiben nach 412)`);
			assert.equal(p.status, 412, `B-PUT ${p.path} muss abgelehnt werden`);
		}
		assert.equal(a.ctl.state, 'conflict', 'AC-2: „Nochmal speichern" bleibt nach dem Speichern in Reiter B sichtbar');
	});

	// #3020 R1: B schreibt SELBST `metrics` — die Fremdaenderung ist am lebenden Reiter Wetter unmittelbar bedroht.
	for (const [weg, reiterA, schreiben] of [
		['Wetter', 'zustellung', async (a: P.Aufbau) => (await P.wetterReiter(a)).abwaehlen('wind')],
		['Zustellung', 'wetter', async (a: P.Aufbau) => (await P.zustellungReiter(a)).aendern({ morgenZeit: '08:00' })]
	] as const)
		test(`A = ${reiterA}, B = ${weg}: Server-metrics bleibt die Fremdaenderung, B-PUT traegt If-Match und bekommt 412`, async () => {
			const a = P.neuerAufbau();
			await konfliktInReiterA(a, reiterA);
			const ifMatchA = puts()[0].ifMatch;
			const vorher = server.stand(P.TRIP_ID);
			await schreiben(a);
			await P.fertig(a.ctl);

			assert.deepEqual(metrikenAufServer(), FREMDE_METRIKEN);
			assert.deepEqual(server.stand(P.TRIP_ID), vorher, 'B hat trotz Konflikt geschrieben');
			const bPuts = puts().slice(1);
			assert.ok(bPuts.length >= 1, 'Messaufbau: Reiter B muss mindestens einen PUT abgesetzt haben');
			for (const p of bPuts) assert.deepEqual([p.ifMatch, p.status], [ifMatchA, 412], p.path);
			assert.equal(a.ctl.state, 'conflict');
		});

	// #2794 S3a Teil-PR 4a (AC-31): „B = Wertebereiche" entfaellt — der CorridorEditor (Schreiber
	// von `corridors`) ist entfernt; die Grenzen schreibt der Reiter Wetter.

	test('B = Zustellung (derselbe Reiter noch einmal, Alarm-Kanal): auch das aendert nichts am Server', async () => {
		const a = P.neuerAufbau();
		await konfliktInReiterA(a);
		const zustellung = await P.zustellungReiter(a);
		zustellung.alarmKanalUmschalten('sms');
		await P.fertig(a.ctl);

		assert.deepEqual(metrikenAufServer(), FREMDE_METRIKEN);
		assert.equal(puts().at(-1)!.status, 412);
		assert.equal(a.ctl.state, 'conflict');
	});

	test('Server-Stand nach dem Konflikt: weder A noch B haben etwas geschrieben', async () => {
		const a = P.neuerAufbau();
		const vorher = server.stand(P.TRIP_ID);
		await konfliktInReiterA(a, 'wetter');
		const b = await P.tempoReiter(a);
		await b.aendern(TEMPO_B);
		assert.deepEqual(server.stand(P.TRIP_ID).tempo, P.vollerTrip().tempo, 'B hat trotz Konflikt geschrieben');

		const dc = server.stand(P.TRIP_ID).display_config as Record<string, unknown>;
		const seed = P.vollerTrip().display_config as Record<string, unknown>;
		assert.deepEqual(
			dc,
			{ ...seed, metrics: FREMDE_METRIKEN },
			'auf dem Server darf nur die Fremdaenderung stehen: weder die abgelehnte Alarm-Aenderung von A noch ein Rueckschreiben durch B'
		);
		assert.deepEqual(server.stand(P.TRIP_ID), vorher, 'auch ausserhalb von display_config wurde nichts geschrieben');
	});
});

describe('Gegenprobe: ohne Konflikt schreibt Reiter B normal (der Test ist nicht vakuum-gruen)', () => {
	test('frischer Stand: Reiter Wetter speichert, der Server-Stand aendert sich', async () => {
		await api.get(P.TRIP_PFAD);
		const a = P.neuerAufbau(P.vollerTrip());
		(await P.wetterReiter(a)).abwaehlen('wind');
		await P.fertig(a.ctl);
		assert.deepEqual(puts().map((p) => p.status), [200, 200]);
		const metriken = metrikenAufServer() as Array<{ metric_id: string; enabled: boolean }>;
		assert.equal(metriken.find((m) => m.metric_id === 'wind')?.enabled, false);
		assert.equal(a.ctl.state, 'idle');
	});

	test('frischer Stand: Tempo-Reiter speichert, der Server-Stand aendert sich', async () => {
		// frischen Stand holen: Registry kennt den aktuellen ETag
		await api.get(P.TRIP_PFAD);
		const a = P.neuerAufbau(P.vollerTrip());
		const b = await P.tempoReiter(a);
		await b.aendern(TEMPO_B);

		assert.equal(puts().at(-1)!.status, 200, 'ohne Konflikt muss der PUT durchgehen');
		assert.deepEqual(server.stand(P.TRIP_ID).tempo, TEMPO_B);
		assert.equal(a.ctl.state, 'idle');
	});
});
