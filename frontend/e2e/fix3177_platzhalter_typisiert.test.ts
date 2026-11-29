// Issue #3177: typisierte Platzhalter in Ausnahme-/Besitzer-Mustern des Elementlisten-Abgleichs.
// Spec: docs/specs/modules/fix_3177_3178_elementliste_platzhalter_generator.md (AC-1 bis AC-5).
//
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types --experimental-test-module-mocks --test e2e/fix3177_platzhalter_typisiert.test.ts
//
// Kern-Schicht, ohne Netz, gegen die exportierten Funktionen und die versionierten Dateien. Kein Mock.

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import * as L from './elementliste_abgleich_logik.ts';
import type { ListenElement } from './elementliste_abgleich_logik.ts';

const HERE = dirname(fileURLToPath(import.meta.url));
const ORDNER = join(HERE, '..', '..', 'docs', 'context', 'einstellungen_neu');

const ausnahme = (muster: string): L.Ausnahme => ({ ctx: 'trip', reiter: 'uebersicht', muster, grund: 'Test', spec: 'Test' });
/** Texte, die trotz Ausnahme als `zusaetzlich` gemeldet werden (leere Elementliste, DE). */
const zusaetzlich = (muster: string, texte: string[]) =>
	L.findeZusaetzliche({ ctx: 'trip', reiter: 'uebersicht', texte }, [], [ausnahme(muster)], [], 'de').map((z) => z.text);

describe('#3177 AC-1: {zeit} passt nur auf eine Uhrzeit', () => {
	test('„Morgen 07:00“ erklärt, „Morgen irgendwann“ zusätzlich', () => {
		assert.deepEqual(zusaetzlich('Morgen {zeit}', ['Morgen 07:00', 'Morgen 7:30', 'Morgen irgendwann']), ['Morgen irgendwann']);
	});
	test('zwei Uhrzeiten: „Morgen 07:00 · Abend 18:00“ erklärt, Freitext im zweiten Platz zusätzlich', () => {
		assert.deepEqual(
			zusaetzlich('Morgen {zeit} · Abend {zeit}', ['Morgen 07:00 · Abend 18:00', 'Morgen 07:00 · Abend neu und anders']),
			['Morgen 07:00 · Abend neu und anders']
		);
	});
});

describe('#3177 AC-2: {wochentag} {tag}.{monat}. {stunde}:{minute} ({zone})', () => {
	const M = '{wochentag} {tag}.{monat}. {stunde}:{minute} ({zone})';
	test('Datums-Zeitstempel erklärt (DE kurz, DE mit Punkt, EN)', () => {
		assert.deepEqual(zusaetzlich(M, ['Mo 30.11. 07:00 (MEZ)', 'Di. 1.12. 18:00 (CET)', 'Mon 30.11. 07:00 (GMT+1)']), []);
	});
	test('Freitext an Stelle des Wochentags bzw. der Zone ist zusätzlich', () => {
		const falsch = ['Neuer Hinweis 30.11. 07:00 (MEZ)', 'Mo 30.11. 07:00 (bitte prüfen)', 'Mo 30.11. 7 Uhr:00 (MEZ)'];
		assert.deepEqual(zusaetzlich(M, falsch), falsch);
	});
	test('EN-Form mit Monatsnamen: „Mon 30 Nov 07:00 (CET)“ erklärt, „Mon 30 Neuheit 07:00 (CET)“ zusätzlich', () => {
		assert.deepEqual(
			zusaetzlich('{wochentag} {tag} {monat} {stunde}:{minute} ({zone})', ['Mon 30 Nov 07:00 (CET)', 'Mon 30 Neuheit 07:00 (CET)']),
			['Mon 30 Neuheit 07:00 (CET)']
		);
	});
});

describe('#3177 AC-3: 20{jahr}-{monat}-{tag} und Zahl-Platzhalter', () => {
	test('„2026-11-30“ erklärt, „20xx-neu-Text“ zusätzlich', () => {
		assert.deepEqual(zusaetzlich('20{jahr}-{monat}-{tag}', ['2026-11-30', '20xx-neu-Text']), ['20xx-neu-Text']);
	});
	test('{anzahl}/{count}/{ausloesend}: nur Zahlen', () => {
		assert.deepEqual(zusaetzlich('· {anzahl} WP', ['· 12 WP', '· viele WP']), ['· viele WP']);
		assert.deepEqual(zusaetzlich('{count} Kandidaten', ['3 Kandidaten', 'Neue Kandidaten']), ['Neue Kandidaten']);
		assert.deepEqual(
			zusaetzlich('{ausloesend} von {ausgewaehlt} Metriken', ['4 von 9 Metriken', 'Einige von allen Metriken']),
			['Einige von allen Metriken']
		);
	});
});

describe('#3177 AC-4: unbekannter Platzhalter bricht das Einlesen ab', () => {
	test('Ausnahme mit {irgendwas}', () => {
		const text = JSON.stringify({ ausnahmen: [{ muster: 'Neu {irgendwas}', grund: 'g', spec: 's' }] });
		assert.throws(() => L.leseAusnahmen(text), /\{irgendwas\}/);
	});
	test('Besitzer (art zusaetzlich) mit {irgendwas}', () => {
		const text = JSON.stringify({ besitzer: [{ art: 'zusaetzlich', muster: 'Neu {irgendwas}', grund: 'g', verweis: '#3177' }] });
		assert.throws(() => L.leseBesitzer(text), /\{irgendwas\}/);
	});
	test('bekannte Platzhalter werden angenommen', () => {
		const text = JSON.stringify({ ausnahmen: [{ muster: 'Briefings {zeiten} · nächster Versand {naechster}.', grund: 'g', spec: 's' }] });
		assert.equal(L.leseAusnahmen(text).length, 1);
	});
});

describe('#3177 AC-5: eingecheckte elementliste_besitzer.json ist gültig', () => {
	test('Ausnahmen und Besitzer lassen sich mit der Elementliste einlesen', () => {
		const text = readFileSync(join(ORDNER, 'elementliste_besitzer.json'), 'utf8');
		const liste = (JSON.parse(readFileSync(join(ORDNER, 'elementliste.json'), 'utf8')) as { elemente: ListenElement[] }).elemente;
		const ausnahmen = L.leseAusnahmen(text);
		assert.ok(ausnahmen.length > 10);
		assert.ok(Array.isArray(L.leseBesitzer(text, liste)));
		// Jedes Muster muss sich bilden lassen (wirft bei unbekanntem Platzhalter).
		for (const a of ausnahmen) L.findeZusaetzliche({ ctx: a.ctx ?? 'trip', reiter: a.reiter ?? 'uebersicht', texte: ['x'] }, [], [a], [], 'de');
	});
});

// Adversary-Runde 1 (F001–F005): jeder Platzhalter einzeln mit Gegenbeispiel, Anker, Freitext-Wirkung, Prototyp-Namen.
describe('#3177 Adversary: jeder typisierte Platzhalter einzeln', () => {
	const einzeln: Array<[string, string, string]> = [
		['{jahr}', '26', 'ab'],
		['{tag}', '30', 'xy'],
		['{monat}', 'Nov', 'Neu'],
		['{stunde}', '7', 'sieben'],
		['{minute}', '05', 'ab'],
		['{zeit}', '07:00', 'früh'],
		['{wochentag}', 'Mo.', 'Neu'],
		['{zone}', 'MESZ', 'bitte'],
		['{zahl}', '12', 'zwölf'],
		['{anzahl}', '12', 'viele'],
		['{count}', '12', 'viele'],
		['{ausloesend}', '4', 'einige'],
		['{ausgewaehlt}', '9', 'alle'],
		['{ohne}', '5', 'manche']
	];
	for (const [p, gut, schlecht] of einzeln) {
		test(`${p}: „X ${gut}“ erklärt, „X ${schlecht}“ zusätzlich`, () => {
			assert.deepEqual(zusaetzlich(`X ${p}`, [`X ${gut}`, `X ${schlecht}`]), [`X ${schlecht}`]);
		});
	}
	test('{zone}: Kürzel mit Kleinbuchstaben und reiner Versatz (Python %Z) sind erklärt', () => {
		assert.deepEqual(zusaetzlich('({zone})', ['(ChST)', '(+03)', '(GMT+5:30)', '(UTC)']), []);
	});
	test('Freitext-Platzhalter wirken: {zeiten}/{naechster} erklären beliebige Versandtexte', () => {
		assert.deepEqual(zusaetzlich('Briefings {zeiten} · nächster Versand {naechster}.', ['Briefings Morgen 07:00 · Abend 18:00 · nächster Versand morgen um 07:00 MEZ.']), []);
	});
	test('Anker: Text vor bzw. nach dem Muster wird nicht erklärt', () => {
		const falsch = ['Neuer Hinweis Morgen 07:00', 'Morgen 07:00 und mehr'];
		assert.deepEqual(zusaetzlich('Morgen {zeit}', falsch), falsch);
	});
	test('unbekannter Platzhalter direkt über findeZusaetzliche wirft (ohne leseAusnahmen)', () => {
		assert.throws(() => zusaetzlich('Neu {irgendwas}', ['Neu x']), /\{irgendwas\}/);
	});
	test('Prototyp-Namen ({constructor}, {toString}) gelten nicht als bekannt', () => {
		for (const name of ['constructor', 'toString', '__proto__']) {
			const text = JSON.stringify({ ausnahmen: [{ muster: `Neu {${name}}`, grund: 'g', spec: 's' }] });
			assert.throws(() => L.leseAusnahmen(text), new RegExp(`\\{${name}\\}`));
		}
	});
});
