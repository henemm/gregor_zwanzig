// TDD RED — Issue #4147 (Epic #4120, Scheibe S0): Rangfolge der Systemhinweise
// nach BED-02. Spec: docs/specs/modules/was_ist_neu.md (AC-1, AC-2).
// Rangfolge: Neue Version → (S4: „Aktualisiert") → Installieren (iOS-Hinweis)
// → übrige Angebote (Passkey). Nie zwei Hinweise zugleich; auf den Anlege-Seiten
// bleibt der Update-Hinweis zurückgehalten (ungespeicherte Eingaben, #2316 AC-8).
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types --test src/lib/pwa/systemhinweisRang.test.ts
import { test } from 'node:test';
import assert from 'node:assert/strict';
import { sichtbarerSystemhinweis } from './systemhinweisRang.ts';

const nichts = { updateBereit: false, aktualisiertFaellig: false, iosFaellig: false, passkeyFaellig: false, anlegeSeite: false };

test('AC-1: Update bereit und iOS-Installationshinweis fällig → nur der Update-Hinweis', () => {
	assert.equal(sichtbarerSystemhinweis({ ...nichts, updateBereit: true, iosFaellig: true }), 'update');
});

test('AC-1: Update bereit und Passkey-Angebot fällig → nur der Update-Hinweis', () => {
	assert.equal(sichtbarerSystemhinweis({ ...nichts, updateBereit: true, passkeyFaellig: true }), 'update');
});

test('AC-1: alle drei fällig → Update; nach „Später" (Update weg) → Installieren vor Passkey', () => {
	const alle = { ...nichts, updateBereit: true, iosFaellig: true, passkeyFaellig: true };
	assert.equal(sichtbarerSystemhinweis(alle), 'update');
	assert.equal(sichtbarerSystemhinweis({ ...alle, updateBereit: false }), 'ios');
	assert.equal(sichtbarerSystemhinweis({ ...alle, updateBereit: false, iosFaellig: false }), 'passkey');
});

test('AC-1: nie zwei Hinweise zugleich — iOS und Passkey fällig → nur iOS', () => {
	assert.equal(sichtbarerSystemhinweis({ ...nichts, iosFaellig: true, passkeyFaellig: true }), 'ios');
});

test('AC-1: einzeln fällige Hinweise erscheinen; ohne Anlass keiner', () => {
	assert.equal(sichtbarerSystemhinweis({ ...nichts, updateBereit: true }), 'update');
	assert.equal(sichtbarerSystemhinweis({ ...nichts, iosFaellig: true }), 'ios');
	assert.equal(sichtbarerSystemhinweis({ ...nichts, passkeyFaellig: true }), 'passkey');
	assert.equal(sichtbarerSystemhinweis(nichts), null);
});

test('AC-2: auf der Anlege-Seite bleibt der Update-Hinweis zurückgehalten', () => {
	assert.equal(sichtbarerSystemhinweis({ ...nichts, updateBereit: true, anlegeSeite: true }), null);
});

test('AC-2: auf der Anlege-Seite folgt der nächste Rang wie heute (Update zurückgehalten)', () => {
	assert.equal(
		sichtbarerSystemhinweis({ ...nichts, updateBereit: true, iosFaellig: true, anlegeSeite: true }),
		'ios'
	);
});
