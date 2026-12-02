// Issue #3381: Direkttest der Barriere auf Registry-Ebene (gesteuerte Promises, ohne Server).
// Pfadregel #1409: relativ zu DIESER Datei.
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { clearEtagRegistry, enqueueTripWrite, haengeBarriereAn, hatOffeneSchreibvorgaenge } from '../etagRegistry.ts';
test('Barriere haelt Folgevorgang auch dann hinter langsamem Vorgaenger, wenn der Flush vorher endet', async () => {
	clearEtagRegistry();
	const log: string[] = [];
	let endeEins!: () => void;
	const eins = enqueueTripWrite('t', () => new Promise<void>((r) => { endeEins = () => { log.push('eins-ende'); r(); }; }));
	const flush = Promise.resolve().then(() => log.push('flush-ende'));
	haengeBarriereAn('t', flush);
	const zwei = enqueueTripWrite('t', async () => { log.push('zwei-start'); });
	await new Promise((r) => setTimeout(r, 20));
	assert.ok(!log.includes('zwei-start'), 'zwei startete vor Ende von eins: ' + log.join(','));
	endeEins(); await Promise.all([eins, zwei]);
	assert.deepEqual(log, ['flush-ende', 'eins-ende', 'zwei-start']);
});

test('Aufraeumen der Barriere loescht keine neuere Schlange (Identitaetspruefung)', async () => {
	clearEtagRegistry();
	const log: string[] = [];
	let endeZwei!: () => void;
	haengeBarriereAn('t', Promise.resolve());
	const zwei = enqueueTripWrite('t', () => new Promise<void>((r) => { endeZwei = () => { log.push('zwei-ende'); r(); }; }));
	await new Promise((r) => setTimeout(r, 20));
	const drei = enqueueTripWrite('t', async () => { log.push('drei-start'); });
	await new Promise((r) => setTimeout(r, 20));
	assert.ok(!log.includes('drei-start'), 'drei startete vor Ende von zwei');
	endeZwei(); await Promise.all([zwei, drei]);
	assert.deepEqual(log, ['zwei-ende', 'drei-start']);
});

test('zwei Flushes hintereinander plus Folgevorgang: Reihenfolge und Aufraeumen', async () => {
	clearEtagRegistry();
	const log: string[] = [];
	let endeEins!: () => void;
	const eins = enqueueTripWrite('t', () => new Promise<void>((r) => { endeEins = () => { log.push('eins'); r(); }; }));
	haengeBarriereAn('t', Promise.reject(new Error('netz')));
	haengeBarriereAn('t', Promise.resolve());
	const zwei = enqueueTripWrite('t', async () => { log.push('zwei'); });
	await new Promise((r) => setTimeout(r, 20));
	assert.ok(!log.includes('zwei'));
	endeEins(); await Promise.all([eins, zwei]);
	await new Promise((r) => setTimeout(r, 20));
	assert.deepEqual(log, ['eins', 'zwei']);
	assert.equal(hatOffeneSchreibvorgaenge('t'), false);
});
