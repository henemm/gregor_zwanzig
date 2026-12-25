// Fix-Loop 3, Issue #1433 — F201: JEDER Trip-Schreiber meldet bei 412 seine gesendete
// Eigenfeld-Nutzlast an die Seite; die Seite schreibt `trip` lokal fort (Seitenstand =
// Server ⊕ ausstehende Nutzlasten). Kein Stempelwechsel, kein Neuaufbau offener Reiter.
//
// Gemessen ueber die ECHTE Trip-Seite und die ECHTEN Reiter-Skripte (alle sieben
// Schreibwege: Zustellung (Alarm-Teil, Briefing-Teil), Wetter (Grundauswahl + nur Tagesfenster),
// Kopf, Tempo, Etappen); Pruefling ist der abgelehnte PUT-Rumpf — der Seitenstand
// muss genau diese Felder tragen.
//
// Issue #2284 S2 (AC-9, AC-17): der Kopf laeuft ueber `TripHeader.onSaveField`
// (Pruefstand `kopfReiter`); Region kommt als Eigenfeld dazu; Tempo seit #3196 ueber `tempoReiter`.
//
// Ausfuehren:
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types \
//     --experimental-test-module-mocks --test \
//     src/lib/components/trip-detail/__tests__/trip_konflikt_schreibt_seitenstand_fort.test.ts

import { test, describe, beforeEach, afterEach } from 'node:test';
import assert from 'node:assert/strict';

import { api } from '../../../api.ts';
import { clearEtagRegistry, getKnownEtag } from '../../../etagRegistry.ts';
import { createFakeTripServer, type FakeTripServer } from '../../../__tests__/fakeTripServer.ts';
import * as P from './tripMehrreiterPruefstand.ts';

let server: FakeTripServer;

beforeEach(async () => {
	clearEtagRegistry();
	server = createFakeTripServer({ merge: true });
	server.install();
	server.seed(P.TRIP_ID, P.vollerTrip());
	await api.get(P.TRIP_PFAD);
	server.foreignWrite(P.TRIP_ID, { name: 'Fremder Name' }); // alle Schreiber laufen in 412
});
afterEach(() => server.restore());

const abgelehnt = () => server.calls.filter((c) => c.method === 'PUT' && c.status === 412);
type Rec = Record<string, unknown>;

/** Traegt `trip` jeden Schluessel des abgelehnten Rumpfes (einstufig wie der Server)? */
function traegt(trip: Rec, rumpf: Rec): void {
	const schluessel = Object.keys(rumpf);
	assert.ok(schluessel.length > 0, 'Messaufbau: der abgelehnte Rumpf ist nicht leer');
	for (const k of schluessel) {
		const w = rumpf[k];
		if (w !== null && typeof w === 'object' && !Array.isArray(w)) {
			for (const [u, v] of Object.entries(w as Rec)) assert.deepEqual((trip[k] as Rec)[u], v, `${k}.${u}`);
		} else {
			assert.deepEqual(trip[k], w, k);
		}
	}
}

async function seiteMit(): Promise<{ a: P.Aufbau; seite: Awaited<ReturnType<typeof P.tripSeite>>; neu: () => P.Aufbau }> {
	const a = P.neuerAufbau();
	const seite = await P.tripSeite(a, server);
	return { a, seite, neu: () => P.neuerAufbau(seite.trip(), a.ctl) };
}

describe('jeder Schreiber: 412 ⇒ `trip` der Seite traegt die abgelehnte Nutzlast', () => {
	// #2794 S3a Teil-PR 4a (AC-31): der Schreiber „Wertebereiche" (CorridorEditor) ist mit der
	// Oberflaeche entfernt; die Grenzen schreibt der Reiter Wetter (eigene Tests in wetter-tab/).

	// #3020 R1: lebende Reiter Wetter und Zustellung statt WeatherMetricsTab/BriefingScheduleTab. Die Schalter der
	// Karte „Was steht wo“ sind NICHT dabei: sie verwerfen die Eingabe bei 412 sichtbar (#3122 Fix-Loop F1,
	// was_steht_wo_speicherung.test.ts) und halten keine ausstehende Nutzlast, die fortzuschreiben waere.
	test('Wetter (Grundauswahl + Tagesfenster): display_config-Teil UND report_config-Teil', async () => {
		const { a, seite, neu } = await seiteMit();
		const w = await P.wetterReiter(neu());
		w.abwaehlen('wind');
		w.aendern({ tagesfenster: { start: 6, end: 18 } });
		await P.fertig(a.ctl);
		assert.equal(abgelehnt().length, 1, 'Vorbedingung: der erste PUT (/weather-config) wird abgelehnt');
		const t = seite.trip();
		const wind = ((t.display_config as Rec).metrics as Rec[]).find((m) => m.metric_id === 'wind');
		assert.equal(wind?.enabled, false, 'Wetter-Fragment (/weather-config) im Seitenstand');
		assert.equal((t.report_config as Rec).day_window_start_hour, 6, 'Trip-Rumpf (report_config) im Seitenstand');
		assert.equal((t.display_config as Rec).trip_id, P.TRIP_ID, 'uebrige display_config-Schluessel bleiben (einstufiger Merge)');
		traegt(t, { display_config: abgelehnt()[0].anfrage });
	});

	test('Wetter (nur Tagesfenster)', async () => {
		const { a, seite, neu } = await seiteMit();
		const w = await P.wetterReiter(neu());
		w.aendern({ tagesfenster: { start: 6, end: 18 } });
		await P.fertig(a.ctl);
		assert.equal(abgelehnt().length, 1);
		assert.equal((seite.trip().report_config as Rec).day_window_start_hour, 6);
		traegt(seite.trip(), { display_config: abgelehnt()[0].anfrage });
	});

	test('Zustellung (Briefing-Zeit und Kanal)', async () => {
		const { a, seite, neu } = await seiteMit();
		const z = await P.zustellungReiter(neu());
		z.aendern({ morgenZeit: '08:00', briefing: { email: true, telegram: true, sms: true, premium_sms: false } });
		await P.fertig(a.ctl);
		assert.equal(abgelehnt().length, 1);
		assert.equal((seite.trip().report_config as Rec).morning_time, '08:00:00');
		assert.equal((seite.trip().report_config as Rec).send_sms, true);
		traegt(seite.trip(), abgelehnt()[0].anfrage as Rec);
	});

	test('Kopf (Name)', async () => {
		const { seite, neu } = await seiteMit();
		const k = await P.kopfReiter(neu());
		await k.umbenennen('Neuer Name');
		assert.equal(abgelehnt().length, 1);
		assert.equal(seite.trip().name, 'Neuer Name');
	});

	// #3196: Tempo (Reiter Etappen) statt Aktivitaet (Kopf).
	test('Tempo (Reiter Etappen, #3196)', async () => {
		const { seite, neu } = await seiteMit();
		const t = await P.tempoReiter(neu());
		await t.aendern({ fortbewegung: 'ski', grundtempo_kmh: 3 });
		assert.equal(abgelehnt().length, 1);
		assert.deepEqual(seite.trip().tempo, { fortbewegung: 'ski', grundtempo_kmh: 3 });
	});

	// #2284 S2: Region ist neues Eigenfeld des Kopfs (TripHeader.onSaveField('region', …)).
	test('Region (Kopf, #2284 S2)', async () => {
		const { seite, neu } = await seiteMit();
		const k = await P.kopfReiter(neu());
		await k.regionAendern('Alpen Nord');
		assert.equal(abgelehnt().length, 1);
		assert.deepEqual(abgelehnt()[0].anfrage, { region: 'Alpen Nord' });
		assert.equal(seite.trip().region, 'Alpen Nord');
		traegt(seite.trip(), abgelehnt()[0].anfrage as Rec);
	});

	test('Etappen (Rumpf wird beim Ausloesen gelesen)', async () => {
		const { a, seite, neu } = await seiteMit();
		const e = await P.etappenReiter(neu());
		const stages = [{ id: 'T1', name: 'Umbenannt', date: '2026-10-10', waypoints: [] }];
		e.speichern(stages);
		await P.fertig(a.ctl);
		assert.equal(abgelehnt().length, 1);
		assert.deepEqual(seite.trip().stages, stages);
	});
});

describe('Fortschreiben ist lokal: kein Stempelwechsel, kein Neuaufbau, kein Fremdstand', () => {
	test('Zustellung (Dringlichkeit): Stempel bleibt, Reiter werden nicht neu aufgebaut, Fremdaenderung steht NICHT im Seitenstand', async () => {
		const { a, seite, neu } = await seiteMit();
		const stempel = getKnownEtag(P.TRIP_ID);
		const zustellung = await P.zustellungReiter(neu());
		zustellung.dringlichkeitAendern('sms', 'LOW');
		await P.fertig(a.ctl);
		assert.equal(a.ctl.state, 'conflict');
		assert.equal(getKnownEtag(P.TRIP_ID), stempel, 'der Stempel wird beim Fortschreiben NICHT gewechselt');
		assert.equal(seite.inst.u.uebernommeneFassung, 0, 'kein Neuaufbau');
		assert.notEqual(seite.trip().name, 'Fremder Name', 'kein stilles Ersetzen durch den Serverstand (AC-9)');
		assert.equal((seite.trip().alert_channel_thresholds as Rec).sms, 'LOW');
	});
});
