// TDD RED -- Issue #3671: Das geteilte Staging-Konto bleibt nach einem abgebrochenen Lauf
// auf Englisch stehen; deutsche Staging-Specs werden dann rot. Der gemeinsame Setup-Schritt
// (fix-1895-modus-rueckbau.staging.setup.ts) setzt deshalb die Kontosprache auf die
// Laufsprache und prüft sie. Der Helfer e2e/kontosprache.ts bestimmt die Laufsprache
// und setzt/prüft die Kontosprache.
//
// Spec: docs/specs/modules/fix_3671_kontosprache.md, AC-1 und AC-2.
//
// Getestet wird das Verhalten mit Klartext-Umgebungen und einer aufzeichnenden
// API-Attrappe, die ein Konto mit gespeicherter Sprache nachbildet (reines Test-Double,
// keine Annahme über den Prüfling) -- kein Dateiinhalt-Check.
//
// Ausführung:
//   cd frontend && node --import ./test-lib-loader.mjs \
//     --experimental-strip-types --experimental-test-module-mocks --test \
//     e2e/kontosprache.test.ts

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { laufSprache, setzeKontosprache } from './kontosprache.ts';

interface Kontoverhalten {
	/** Sprache, die das Konto vor dem Aufruf gespeichert hat. */
	gespeichert: string;
	/** HTTP-Status der PUT-Antwort (Standard 200). */
	putStatus?: number;
	/** HTTP-Status der GET-Antwort (Standard 200). */
	getStatus?: number;
	/** true: der Server nimmt den PUT an, speichert die Sprache aber nicht. */
	putOhneWirkung?: boolean;
}

/** Aufzeichnende Konto-Attrappe: speichert die Sprache wie /api/auth/profile, merkt sich die Aufrufe. */
function kontoAttrappe(verhalten: Kontoverhalten) {
	const aufrufe: string[] = [];
	let sprache = verhalten.gespeichert;
	const antwort = (status: number, body: unknown) => ({
		status: () => status,
		ok: () => status >= 200 && status < 300,
		json: async () => body
	});
	const api = {
		async put(pfad: string, optionen: { data: { language: string } }) {
			aufrufe.push(`PUT ${pfad} ${optionen.data.language}`);
			const status = verhalten.putStatus ?? 200;
			if (status === 200 && !verhalten.putOhneWirkung) sprache = optionen.data.language;
			return antwort(status, { language: sprache });
		},
		async get(pfad: string) {
			aufrufe.push(`GET ${pfad}`);
			return antwort(verhalten.getStatus ?? 200, { username: 'pruef', language: sprache });
		}
	};
	return { api, aufrufe, sprache: () => sprache };
}

// --- AC-1: Laufsprache ----------------------------------------------------

test('AC-1: RUNLANG=en ergibt Laufsprache en', () => {
	assert.equal(laufSprache({ RUNLANG: 'en' }), 'en');
});

test('AC-1: ohne RUNLANG ist die Laufsprache de', () => {
	assert.equal(laufSprache({}), 'de');
});

test('AC-1: leeres RUNLANG ergibt de', () => {
	assert.equal(laufSprache({ RUNLANG: '' }), 'de');
});

test('AC-1: unbekannter RUNLANG-Wert ergibt de', () => {
	assert.equal(laufSprache({ RUNLANG: 'fr' }), 'de');
});

test('AC-1: RUNLANG=de ergibt de', () => {
	assert.equal(laufSprache({ RUNLANG: 'de' }), 'de');
});

// --- AC-2: Kontosprache setzen und prüfen ---------------------------------

test('AC-2: Konto auf en wird für einen DE-Lauf auf de gestellt (PUT, danach GET-Kontrolle)', async () => {
	const k = kontoAttrappe({ gespeichert: 'en' });
	await setzeKontosprache(k.api, 'de');
	assert.equal(k.sprache(), 'de');
	assert.deepEqual(k.aufrufe, ['PUT /api/auth/profile de', 'GET /api/auth/profile']);
});

test('AC-2: Konto auf de wird für einen EN-Lauf auf en gestellt', async () => {
	const k = kontoAttrappe({ gespeichert: 'de' });
	await setzeKontosprache(k.api, 'en');
	assert.equal(k.sprache(), 'en');
});

test('AC-2: PUT-Fehler bricht mit verständlicher Meldung ab', async () => {
	const k = kontoAttrappe({ gespeichert: 'en', putStatus: 500 });
	await assert.rejects(setzeKontosprache(k.api, 'de'), /Kontosprache[\s\S]*500/);
});

test('AC-2: GET-Fehler bei der Kontrolle bricht mit verständlicher Meldung ab', async () => {
	const k = kontoAttrappe({ gespeichert: 'en', getStatus: 401 });
	await assert.rejects(setzeKontosprache(k.api, 'de'), /Kontosprache[\s\S]*401/);
});

test('AC-2: bleibt die Sprache trotz PUT abweichend, bricht der Setup ab und nennt Soll und Ist', async () => {
	const k = kontoAttrappe({ gespeichert: 'en', putOhneWirkung: true });
	await assert.rejects(setzeKontosprache(k.api, 'de'), (fehler: Error) => {
		assert.match(fehler.message, /Kontosprache/);
		assert.match(fehler.message, /\bde\b/);
		assert.match(fehler.message, /\ben\b/);
		return true;
	});
});
