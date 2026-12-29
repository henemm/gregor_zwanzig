// Issue #4127 (PWA-05): Ein bei Rueckkehr neu geladener Seitenstand wird nur dann
// uebernommen, wenn er von woanders stammt — nie nach der eigenen Speicherung.
import { test, beforeEach } from 'node:test';
import assert from 'node:assert/strict';

import { clearEtagRegistry, istFremderStand, setKnownEtag } from '../etagRegistry.ts';

beforeEach(() => clearEtagRegistry());

test('anderer Stempel als der bekannte: fremde Aenderung', () => {
	setKnownEtag('t1', '"a"');
	assert.equal(istFremderStand('t1', '"b"'), true);
});

test('eigener Stand (auch als schwacher Stempel) zaehlt nicht', () => {
	setKnownEtag('t1', '"a"');
	assert.equal(istFremderStand('t1', '"a"'), false);
	assert.equal(istFremderStand('t1', 'W/"a"'), false);
});

test('ohne Stempel im Seitenstand: nichts zu uebernehmen', () => {
	assert.equal(istFremderStand('t1', undefined), false);
});
