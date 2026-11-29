// TDD RED — Issue #3561 (Reiter Wetter am Handy: Abstände wie Mockup), Abnahme #3009 Runde 2.
// Spec: docs/specs/modules/fix_3560_3561_wetter_feinschliff.md — Test 4, 5, 6, 7, 8 (AC-4 bis AC-7).
// Soll: docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html — `.mr{padding:12px 20px}`,
// `.why{margin-top:4px}` mit Zeilenhöhe 1,5, `.lrow` Titel→Beschreibung 4 px, in „Was steht wo“ am Handy 12 px seitlich.
//
// Layout ist im Server-Render nicht messbar; geprüft werden die echten CSS-Regeln der Komponenten,
// die Messung im Browser (getComputedStyle, getBoundingClientRect) folgt in /e2e-verify:
// doc-compliance-test
//
//   cd frontend && npm test -- src/lib/components/organisms/wetter-tab/__tests__/fix3561_handy_abstaende.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { stilVon, regel, alleRegeln, atRegeln } from '../../../molecules/__tests__/cssRegeln.ts';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const WT = path.resolve(HERE, '..');
const MOL = path.resolve(HERE, '../../../molecules');
const METRIK = stilVon(path.join(WT, 'MetrikZeile.svelte'));
const ZEILE = stilVon(path.join(MOL, 'Einstellungszeile.svelte'));
const WSW = stilVon(path.join(WT, 'WasStehtWoKarte.svelte'));

const container700 = () => {
	const b = atRegeln(METRIK, /^@container\s*\(max-width:\s*700px\)/);
	assert.equal(b.length, 1, 'Container-Block bis 700 px fehlt in MetrikZeile');
	return b[0].inhalt;
};

/** Waagrechter Innenabstand (rechts/links) aus padding bzw. padding-inline. */
function waagrecht(decl: Record<string, string>): string | undefined {
	if (decl['padding-inline']) {
		const t = decl['padding-inline'].split(/\s+(?![^(]*\))/);
		return t[t.length === 1 ? 0 : 1] === t[0] ? t[0] : `${t[0]}|${t[1]}`;
	}
	if (!decl['padding']) return undefined;
	const t = decl['padding'].split(/\s+(?![^(]*\))/);
	const rechts = t[1] ?? t[0];
	const links = t[3] ?? rechts;
	return rechts === links ? rechts : `${rechts}|${links}`;
}

describe('#3561 Metrik-Karte am Handy (Container bis 700 px)', () => {
	test('Test 4 (AC-4): Innenabstand var(--g-s-3) var(--g-s-5), Erklärtext Zeilenhöhe 1,5 und 4 px nach oben', () => {
		const c = container700();
		assert.equal(regel(c, '.wt-zeile')['padding'], 'var(--g-s-3) var(--g-s-5)', 'Metrik-Karte am Handy seitlich nicht 20 px');
		const why = regel(c, '.wt-why');
		assert.equal(why['line-height'], '1.5', 'Erklärtext am Handy nicht Zeilenhöhe 1,5');
		assert.equal(why['margin-top'], 'var(--g-s-1)', 'Erklärtext am Handy ohne 4 px Abstand nach oben');
	});

	test('Test 5 (AC-5): Basisregel .wt-why bleibt bei Zeilenhöhe 1,4 (#2913 AC-4)', () => {
		assert.equal(regel(METRIK, '.wt-why')['line-height'], '1.4');
		const c960 = atRegeln(METRIK, /^@container\s*\(max-width:\s*960px\)/).map((b) => regel(b.inhalt, '.wt-why')['line-height']).filter(Boolean);
		assert.deepEqual(c960, [], 'Zeilenhöhe darf nur im 700-px-Container wechseln');
	});
});

describe('#3561 Einstellungszeile: Titel → Beschreibung 4 px', () => {
	test('Test 6 (AC-6): Abstand zwischen Titel und Beschreibung ist var(--g-s-1), auch am Handy', () => {
		const text = regel(ZEILE, '.ez-text');
		const small = regel(ZEILE, '.ez-text small');
		const ueberGap = text['gap'] === 'var(--g-s-1)' && !small['margin-top'];
		const ueberRand = (!text['gap'] || text['gap'] === '0') && small['margin-top'] === 'var(--g-s-1)';
		assert.ok(ueberGap || ueberRand, `Abstand Titel→Beschreibung: gap=${text['gap'] ?? '-'}, small margin-top=${small['margin-top'] ?? '-'} (Soll var(--g-s-1))`);
		for (const b of atRegeln(ZEILE, /^@media/)) {
			assert.equal(regel(b.inhalt, '.ez-text')['gap'], undefined, `${b.kopf} überschreibt den Abstand`);
			assert.equal(regel(b.inhalt, '.ez-text small')['margin-top'], undefined, `${b.kopf} überschreibt den Abstand`);
		}
	});
});

describe('#3561 „Was steht wo“ am Handy: Einstellungszeilen fluchten mit dem Zwischentitel', () => {
	test('Test 7 (AC-7): im Handy-Block (bis 899 px) sind die Einstellungszeilen seitlich var(--g-s-3) wie .wsw-sub', () => {
		const handy = atRegeln(WSW, /^@media\s*\(max-width:\s*899px\)/);
		assert.ok(handy.length > 0, 'Handy-Block fehlt in WasStehtWoKarte');
		const werte = handy.flatMap((b) =>
			alleRegeln(b.inhalt)
				.filter((r) => r.sel.some((s) => /\[data-slot="einstellungszeile"\]|\.ez\b/.test(s)))
				.map((r) => waagrecht(r.decl))
		);
		assert.ok(werte.length > 0, 'keine Handy-Regel für die Einstellungszeilen in „Was steht wo“');
		// Wirkung: Einstellungszeile.svelte hat eine eigene Handy-Regel `.ez` (gescoped `.ez.svelte-x`, Gewicht 0,2,0).
		// Die Regel der Karte muss über die Kartenklasse gehen (`.wsw.svelte-y [data-slot=…]`, 0,3,0), sonst gewinnt `.ez`.
		const kartenRegeln = handy.flatMap((b) =>
			alleRegeln(b.inhalt).flatMap((r) => r.sel.filter((s) => /\[data-slot="einstellungszeile"\]|\.ez\b/.test(s)))
		);
		for (const s of kartenRegeln) assert.match(s, /^\.wsw(\s|$|[.[])/, `Selektor „${s}“ hängt nicht an der Kartenklasse .wsw und verliert gegen die Handy-Regel .ez`);
		assert.equal(werte.at(-1), 'var(--g-s-3)', `Einstellungszeilen seitlich ${werte.join(' → ')} statt 12 px`);
		const sub = handy.map((b) => waagrecht(regel(b.inhalt, '.wsw-sub'))).filter(Boolean);
		assert.equal(sub.at(-1), 'var(--g-s-3)', 'Zwischentitel .wsw-sub muss am Handy 12 px bleiben');
	});

	test('AC-7: Beschreibungsfarbe bleibt die kontrastreiche ink-2', () => {
		assert.equal(regel(ZEILE, '.ez-text small')['color'], 'var(--g-ink-2)');
	});
});

describe('#3561 Nur Tokens', () => {
	test('Test 8: neue Abstands-Deklarationen verwenden Tokens, keine px-Rohwerte', () => {
		const pruefe = (wo: string, decl: Record<string, string>) => {
			for (const k of ['padding', 'padding-inline', 'margin-top', 'gap']) {
				const v = decl[k];
				if (v) assert.doesNotMatch(v, /(^|\s)\d+(\.\d+)?px/, `${wo} ${k}: ${v} enthält einen Rohwert`);
			}
		};
		const c = container700();
		pruefe('MetrikZeile ≤700 .wt-zeile', regel(c, '.wt-zeile'));
		pruefe('MetrikZeile ≤700 .wt-why', regel(c, '.wt-why'));
		pruefe('Einstellungszeile .ez-text', regel(ZEILE, '.ez-text'));
		pruefe('Einstellungszeile .ez-text small', regel(ZEILE, '.ez-text small'));
		for (const b of atRegeln(WSW, /^@media/))
			for (const r of alleRegeln(b.inhalt)) if (r.sel.some((s) => /einstellungszeile|\.ez\b/.test(s))) pruefe(`WasStehtWoKarte ${r.sel.join(',')}`, r.decl);
	});
});
