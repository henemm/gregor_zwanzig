// TDD RED — Issue #4151 (Epic #4120, S4), AC-23: Rangfolge Neue Version → „Aktualisiert“ → Installieren → übrige.
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types --test src/lib/pwa/systemhinweisRang.aktualisiert.test.ts
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { sichtbarerSystemhinweis } from './systemhinweisRang.ts';

const nichts = { updateBereit: false, aktualisiertFaellig: false, iosFaellig: false, passkeyFaellig: false, anlegeSeite: false };

test('AC-23: „Aktualisiert“ und Installationsangebot fällig → zuerst „Aktualisiert“, nach „OK“ Installieren', () => {
	const beide = { ...nichts, aktualisiertFaellig: true, iosFaellig: true };
	assert.equal(sichtbarerSystemhinweis(beide), 'aktualisiert');
	assert.equal(sichtbarerSystemhinweis({ ...beide, aktualisiertFaellig: false }), 'ios');
});

test('AC-23: neue Version geht vor „Aktualisiert“; „Aktualisiert“ geht vor Passkey', () => {
	assert.equal(sichtbarerSystemhinweis({ ...nichts, updateBereit: true, aktualisiertFaellig: true }), 'update');
	assert.equal(sichtbarerSystemhinweis({ ...nichts, aktualisiertFaellig: true, passkeyFaellig: true }), 'aktualisiert');
});

test('AC-22: „Aktualisiert“ allein erscheint; auf der Anlege-Seite verdrängt es den Rest nicht', () => {
	assert.equal(sichtbarerSystemhinweis({ ...nichts, aktualisiertFaellig: true }), 'aktualisiert');
	assert.equal(sichtbarerSystemhinweis({ ...nichts, updateBereit: true, aktualisiertFaellig: true, anlegeSeite: true }), 'aktualisiert');
});
