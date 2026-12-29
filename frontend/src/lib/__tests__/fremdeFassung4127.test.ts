// Issue #4127: fremde Fassung nur zusammen mit ihrem Speicherstempel uebernehmen.
import { test, beforeEach, afterEach } from 'node:test';
import assert from 'node:assert/strict';

import { clearEtagRegistry, getKnownEtag, setKnownEtag } from '../etagRegistry.ts';
import { uebernehmeSobaldFrei } from '../stores/fremdeFassung.ts';

const original = globalThis.fetch;
beforeEach(() => {
	clearEtagRegistry();
	globalThis.fetch = (async () =>
		new Response(JSON.stringify({ name: 'fremd' }), {
			status: 200,
			headers: { 'Content-Type': 'application/json', ETag: '"neu"' }
		})) as typeof fetch;
});
afterEach(() => {
	globalThis.fetch = original;
});

const warte = () => new Promise((r) => setTimeout(r, 30));

function starte(belegt: () => boolean) {
	const uebernommen: unknown[] = [];
	const stopp = uebernehmeSobaldFrei({
		id: 't1',
		path: '/api/trips/t1',
		belegt,
		uebernehmen: (daten, neuAufbauen) => uebernommen.push([daten, neuAufbauen]),
		takt: 5
	});
	return { uebernommen, stopp };
}

test('beginnt die Eingabe waehrend des Holens, bleibt der alte Stempel (Konfliktschutz)', async () => {
	setKnownEtag('t1', '"alt"');
	let anfrage = 0;
	const lauf = starte(() => anfrage++ > 0); // vor dem GET frei, danach wird getippt
	await warte();
	lauf.stopp();
	assert.equal(getKnownEtag('t1'), '"alt"');
	assert.equal(lauf.uebernommen.length, 0);
});

test('nach Ende der Eingabe wird die uebersprungene Aenderung nachgeholt', async () => {
	setKnownEtag('t1', '"alt"');
	let tippt = true;
	const lauf = starte(() => tippt);
	await warte();
	assert.equal(lauf.uebernommen.length, 0);
	tippt = false;
	await warte();
	assert.deepEqual(lauf.uebernommen, [[{ name: 'fremd' }, true]]);
	assert.equal(getKnownEtag('t1'), '"neu"');
});

test('liefert der Server den bekannten Stand, wird nichts neu aufgebaut', async () => {
	setKnownEtag('t1', '"neu"');
	const lauf = starte(() => false);
	await warte();
	assert.deepEqual(lauf.uebernommen, [[{ name: 'fremd' }, false]]);
});
