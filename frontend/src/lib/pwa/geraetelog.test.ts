// Issue #4135 (PWA-25) — Spec docs/specs/fast/geraete-fehlermeldung.md, AC-6/AC-7.
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types --test src/lib/pwa/geraetelog.test.ts
import { test, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import {
	logPfad,
	trimmed,
	unsent,
	notiere,
	rekorderZuruecksetzen,
	senden,
	offeneAnfragenWachhund,
	zeilen,
	PAKET
} from './geraetelog.ts';

beforeEach(() => rekorderZuruecksetzen());

const antwort = (status: number) => new Response('{}', { status });

test('AC-6/7: logPfad kürzt auf zwei Segmente, ohne Abfrage und Fragment', () => {
	assert.equal(logPfad('/api/trips/abc-geheimer-name/stages?q=Hotel#x'), '/api/trips');
	assert.equal(logPfad('/api/me'), '/api/me');
	assert.equal(logPfad('https://x.de/api/locations/xyz?name=Anna'), '/api/locations');
});

test('AC-6: trimmed entfernt Zeilen über 7 Tage und kappt auf das Maximum', () => {
	const jetzt = 10_000_000_000;
	const l = [
		{ s: 1, t: jetzt - 8 * 86_400_000, k: 'a' },
		{ s: 2, t: jetzt - 1000, k: 'b' },
		{ s: 3, t: jetzt - 500, k: 'c' }
	];
	assert.deepEqual(trimmed(l, jetzt).map((x) => x.s), [2, 3]);
	assert.deepEqual(trimmed(l, jetzt, { max: 1 }).map((x) => x.s), [3]);
});

test('AC-6: unsent liefert nur Ungesendetes, höchstens ein Paket', () => {
	const l = [1, 2, 3, 4].map((s) => ({ s, t: 1, k: 'x' }));
	assert.deepEqual(unsent(l, 2, 1).map((x) => x.s), [3]);
});

test('AC-6: Fehler und hängender Abruf erscheinen als Zeilen und gehen an /api/device-log', async () => {
	notiere('error', { m: 'kaputt' });
	const ende = offeneAnfragenWachhund.beginn('/api/trips/x?q=Geheim');
	offeneAnfragenWachhund.pruefe(Date.now() + 6000);
	ende('200');
	const gesendet: { device: string; lines: { k: string }[] }[] = [];
	const holen = (async (url: string, init: RequestInit) => {
		assert.equal(url, '/api/device-log');
		gesendet.push(JSON.parse(String(init.body)));
		return antwort(200);
	}) as unknown as typeof fetch;
	await senden(holen);
	const arten = zeilen().map((z) => z.k);
	assert.ok(arten.includes('error') && arten.includes('stuck'));
	assert.ok(gesendet[0].device.length >= 8);
	assert.ok(gesendet[0].lines.map((z) => z.k).includes('stuck'));
});

test('AC-7: Abfrage und Namen tauchen in keiner Zeile auf', () => {
	const ende = offeneAnfragenWachhund.beginn('/api/trips/Mein-Urlaub-Anna?q=Hotel');
	offeneAnfragenWachhund.pruefe(Date.now() + 6000);
	ende('200');
	const alles = JSON.stringify(zeilen());
	assert.ok(!alles.includes('Hotel') && !alles.includes('Anna'));
});

test('abgelehntes Paket (400) wird verworfen, Netzfehler bleibt zum Wiederholen', async () => {
	notiere('error', { m: 'a' });
	await senden((async () => antwort(400)) as unknown as typeof fetch);
	let aufrufe = 0;
	await senden((async () => (aufrufe++, antwort(200))) as unknown as typeof fetch);
	assert.equal(aufrufe, 0);
	notiere('error', { m: 'b' });
	await senden((async () => {
		throw new TypeError('offline');
	}) as unknown as typeof fetch);
	await senden((async () => (aufrufe++, antwort(200))) as unknown as typeof fetch);
	assert.equal(aufrufe, 1);
});

// Issue #4183 — ein Sendelauf schickt nur, was bei seinem Beginn ungesendet war.
// Vorher jagte er neuen Zeilen nach: jede waehrend des Sendens beendete Anfrage
// schrieb eine 'req'-Zeile und loeste die naechste Runde aus — POSTs bis in den
// Netzausfall hinein (E2E AC-11 rot, AC-10/11 verlangen: kein Schreibversuch).
test('#4183: Zeilen, die waehrend des Sendens entstehen, loesen keine weitere Runde aus', async () => {
	notiere('start');
	let aufrufe = 0;
	await senden((async () => {
		aufrufe++;
		notiere('req', { p: '/api/trips', ms: 5, r: '200' });
		return antwort(200);
	}) as unknown as typeof fetch);
	assert.equal(aufrufe, 1, 'der Sendelauf jagt nachgeschriebenen Zeilen hinterher');
	// Die nachgeschriebene Zeile bleibt fuers naechste Mal liegen, geht nicht verloren.
	const naechstes: { lines: { k: string }[] }[] = [];
	await senden((async (_u: string, init: RequestInit) => {
		naechstes.push(JSON.parse(String(init.body)));
		return antwort(200);
	}) as unknown as typeof fetch);
	assert.deepEqual(naechstes.flatMap((b) => b.lines.map((z) => z.k)), ['req']);
});

test('#4183: ein Rueckstand ueber ein Paket geht weiter in mehreren Paketen', async () => {
	for (let i = 0; i < PAKET + 10; i++) notiere('x');
	let aufrufe = 0;
	await senden((async () => (aufrufe++, antwort(200))) as unknown as typeof fetch);
	assert.equal(aufrufe, 2);
});

test('#4183: ohne Netz wird gar nicht erst gesendet', async () => {
	notiere('error', { m: 'a' });
	const vorher = Object.getOwnPropertyDescriptor(globalThis, 'navigator');
	Object.defineProperty(globalThis, 'navigator', { value: { onLine: false }, configurable: true });
	let aufrufe = 0;
	try {
		await senden((async () => (aufrufe++, antwort(200))) as unknown as typeof fetch);
	} finally {
		if (vorher) Object.defineProperty(globalThis, 'navigator', vorher);
		else delete (globalThis as { navigator?: unknown }).navigator;
	}
	assert.equal(aufrufe, 0, 'ohne Netz ging trotzdem ein POST hinaus');
	await senden((async () => (aufrufe++, antwort(200))) as unknown as typeof fetch);
	assert.equal(aufrufe, 1, 'die Zeile muss beim naechsten Netz noch gesendet werden');
});
