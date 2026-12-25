// Issue #3969 — die verbliebenen Texte aus alarme.json sind in beiden Sprachen als feste
// Literale verankert (umgezogen aus dem Sprachtest des geloeschten Alarme-Bausteins, #2656).
//
//   cd frontend && npm test -- src/lib/i18n/__tests__/alarme_katalog_anker.test.ts

import { describe, test } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import { trFor, type MessageKey } from '../index.ts';
import { F7_ANKER } from './alarmeKatalogAnker.ts';

const MSG = join(dirname(fileURLToPath(import.meta.url)), '..', 'messages');

describe('Anker: jeder Katalogwert aus alarme.json ist als festes de/en-Literal verankert', () => {
	for (const [k, de, en] of F7_ANKER) {
		test(k, () => {
			assert.equal(trFor('de', k as MessageKey), de, `de ${k}`);
			assert.equal(trFor('en', k as MessageKey), en, `en ${k}`);
		});
	}

	test('statischer Gegencheck: Anker-Tabelle == Schluessel von alarme.json (de und en)', () => {
		for (const lang of ['de', 'en']) {
			const schluessel = Object.keys(JSON.parse(readFileSync(join(MSG, lang, 'alarme.json'), 'utf-8')));
			assert.deepEqual(schluessel.sort(), F7_ANKER.map(([k]) => k).sort(), `${lang}: Schluessel ohne Anker oder Anker ohne Schluessel`);
		}
		assert.equal(new Set(F7_ANKER.map(([k]) => k)).size, F7_ANKER.length, 'doppelte Anker');
	});
});
