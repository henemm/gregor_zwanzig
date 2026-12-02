// #3378 AC-2: gab es vor dem gescheiterten GET keinen Stempel, gilt der Platzhalter (nie ohne If-Match senden).
import { test, beforeEach } from 'node:test';
import assert from 'node:assert/strict';

import {
	clearEtagRegistry,
	etagVersion,
	getKnownEtag,
	setKnownEtag,
	setKnownEtagIfUnchanged,
	legeStempelZurueck,
	KEIN_STEMPEL_PLATZHALTER
} from '../etagRegistry.ts';

beforeEach(() => clearEtagRegistry());

test('ohne Stempel vor dem GET gilt der Platzhalter, ein halb gelesener GET hinterlaesst nichts', () => {
	setKnownEtag('t1', '"frisch-aus-abgebrochenem-get"');
	legeStempelZurueck('t1', undefined);
	assert.equal(getKnownEtag('t1'), KEIN_STEMPEL_PLATZHALTER);
});

test('mit Stempel vor dem GET gilt genau dieser wieder', () => {
	setKnownEtag('t1', '"frisch"');
	legeStempelZurueck('t1', '"alt"');
	assert.equal(getKnownEtag('t1'), '"alt"');
});

// #3378 F001: die Ruecklage zaehlt als Aenderung. Ein spaeter, nicht serialisierter Lesevorgang,
// der die Version VOR der Ruecklage gesehen hat, darf den zurueckgelegten Stempel nicht ueberschreiben.
for (const [fall, stempelVorGet, erwartet] of [
	['mit Stempel vor dem GET', '"alt"', '"alt"'],
	['ohne Stempel vor dem GET (Platzhalter)', undefined, KEIN_STEMPEL_PLATZHALTER]
] as const) {
	test(`Ruecklage erhoeht den Versionszaehler, spaeter Leser kann nicht ueberschreiben: ${fall}`, () => {
		setKnownEtag('t1', '"frisch"');
		const vorher = etagVersion('t1');
		legeStempelZurueck('t1', stempelVorGet);
		assert.ok(etagVersion('t1') > vorher, 'Versionszaehler muss nach der Ruecklage gestiegen sein');
		assert.equal(setKnownEtagIfUnchanged('t1', '"spaet"', vorher), false);
		assert.equal(getKnownEtag('t1'), erwartet);
	});
}
