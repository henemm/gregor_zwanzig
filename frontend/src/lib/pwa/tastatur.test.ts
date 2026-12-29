// #4129 (PWA-09): reine Messregel der Bildschirmtastatur.
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types --test src/lib/pwa/tastatur.test.ts
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { tastaturAbstand } from './tastatur.ts';

const HANDY = { innerHeight: 664, height: 664, offsetTop: 0, scale: 1 };

test('ohne Tastatur: kein Abstand', () => {
	assert.equal(tastaturAbstand(HANDY, true), 0);
});

test('Tastatur offen (336 px) bei fokussiertem Feld: Abstand = verdeckter Streifen', () => {
	assert.equal(tastaturAbstand({ ...HANDY, height: 300 }, true), 0, 'Resthoehe <= 300 bleibt unveraendert');
	assert.equal(tastaturAbstand({ innerHeight: 800, height: 480, offsetTop: 0, scale: 1 }, true), 320);
});

test('Seite ist unter dem Ausschnitt verschoben (offsetTop): Streifen wird abgezogen', () => {
	assert.equal(tastaturAbstand({ innerHeight: 800, height: 480, offsetTop: 100, scale: 1 }, true), 220);
});

test('kein Feld im Fokus: keine Anpassung', () => {
	assert.equal(tastaturAbstand({ innerHeight: 800, height: 480, offsetTop: 0, scale: 1 }, false), 0);
});

test('Pinch-Zoom: keine Anpassung', () => {
	assert.equal(tastaturAbstand({ innerHeight: 800, height: 480, offsetTop: 0, scale: 1.5 }, true), 0);
});

test('kleine Abweichung (Adressleiste, < 120 px): keine Anpassung', () => {
	assert.equal(tastaturAbstand({ innerHeight: 800, height: 720, offsetTop: 0, scale: 1 }, true), 0);
});

test('Handy quer, kaum Resthoehe (<= 300): keine Anpassung', () => {
	assert.equal(tastaturAbstand({ innerHeight: 390, height: 150, offsetTop: 0, scale: 1 }, true), 0);
});
