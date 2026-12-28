// TDD RED — Issue #4128 (PWA-07, Epic #4125), Spec docs/specs/modules/pwa_dienst_gestoert.md
// AC-5, AC-6: reine Weiche „Dienst gestört“ ohne Browser.
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types --test src/lib/pwa/stoerung.test.ts
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { istDienstStoerung, antwortWahl } from './stoerung.ts';

test('AC-1/AC-5: Status 500–599 ist Dienststörung', () => {
	for (const s of [500, 502, 503, 504, 599]) assert.equal(istDienstStoerung(s), true, String(s));
});

test('AC-5: alles andere ist keine Dienststörung (200, 204, 301, 404, 499, NaN, 0, undefined)', () => {
	for (const s of [200, 204, 301, 404, 499, 600, 0, NaN, undefined as unknown as number])
		assert.equal(istDienstStoerung(s), false, String(s));
});

test('AC-6: 5xx mit abgelegtem Stand → abgelegt, ohne Stand → stoerung', () => {
	assert.equal(antwortWahl({ status: 503, hatAbgelegt: true }), 'abgelegt');
	assert.equal(antwortWahl({ status: 502, hatAbgelegt: false }), 'stoerung');
});

test('AC-5: 200 und 404 werden durchgereicht, auch mit abgelegtem Stand', () => {
	for (const hatAbgelegt of [true, false]) {
		assert.equal(antwortWahl({ status: 200, hatAbgelegt }), 'durchreichen');
		assert.equal(antwortWahl({ status: 404, hatAbgelegt }), 'durchreichen');
	}
});
