// #3378 AC-2: gab es vor dem gescheiterten GET keinen Stempel, gilt der Platzhalter (nie ohne If-Match senden).
import { test, beforeEach } from 'node:test';
import assert from 'node:assert/strict';

import { clearEtagRegistry, getKnownEtag, setKnownEtag, legeStempelZurueck, KEIN_STEMPEL_PLATZHALTER } from '../etagRegistry.ts';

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
