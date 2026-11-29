// TDD RED — Issue #3560 („Was steht wo“: Hinweise ohne Silbentrennung), Abnahme #3009 Runde 2.
// Spec: docs/specs/modules/fix_3560_3561_wetter_feinschliff.md — Test 1, 2, 3, 8 (AC-1, AC-2, AC-3).
// Soll: docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html — nur `.kx .kn` (Name) und `.kex`
// (Beispielwert) trennen; Marken `.cutn` und Kopf `.kxh` ohne `hyphens`, am Handy 9,5 px.
//
// Layout ist im Server-Render nicht messbar; geprüft werden die echten CSS-Regeln der Komponente,
// die Messung im Browser (getComputedStyle, Zeilenaufteilung) folgt in /e2e-verify:
// doc-compliance-test
//
//   cd frontend && npm test -- src/lib/components/molecules/__tests__/fix3560_hinweise_ohne_silbentrennung.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { stilVon, regel, alleRegeln, atRegeln } from './cssRegeln.ts';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const CSS = stilVon(path.resolve(HERE, '..', 'EinstellTabelle.svelte'));
const HANDY_ENG = atRegeln(CSS, /^@media\s*\(max-width:\s*1199px\)/);
const HANDY = atRegeln(CSS, /^@media\s*\(max-width:\s*899px\)/);
const HINWEIS_SELEKTOREN = ['.et-kopfzelle', '.et-marke', '.et-raster em[data-slot="haken-grund"]', 'em[data-slot="haken-grund"]'];

/** Alle Regeln (oberste Ebene und Media-Blöcke), die eine der Hinweis-Zellen treffen. */
function hinweisRegeln() {
	const ebenen = [{ wo: 'Basis', css: CSS }, ...[...HANDY_ENG, ...HANDY].map((b) => ({ wo: b.kopf, css: b.inhalt }))];
	const aus: { wo: string; sel: string; decl: Record<string, string> }[] = [];
	for (const e of ebenen)
		for (const r of alleRegeln(e.css)) {
			for (const sel of r.sel.filter((s) => HINWEIS_SELEKTOREN.includes(s))) aus.push({ wo: e.wo, sel, decl: r.decl });
		}
	return aus;
}

describe('#3560 Hinweise in „Was steht wo“ ohne Silbentrennung', () => {
	test('Test 1 (AC-1): Kopfzellen, Marken und Haken-Gründe setzen weder hyphens:auto noch overflow-wrap:break-word', () => {
		const regeln = hinweisRegeln();
		assert.ok(regeln.some((r) => r.sel === '.et-kopfzelle'), 'Regel .et-kopfzelle fehlt');
		assert.ok(regeln.some((r) => r.sel === '.et-marke'), 'Regel .et-marke fehlt');
		assert.ok(regeln.some((r) => r.sel.includes('haken-grund')), 'Regel für den Haken-Grund fehlt');
		const verstoesse = regeln
			.filter((r) => r.decl['hyphens'] === 'auto' || r.decl['overflow-wrap'] === 'break-word' || r.decl['overflow-wrap'] === 'anywhere')
			.map((r) => `${r.wo}: ${r.sel} {hyphens:${r.decl['hyphens'] ?? '-'}; overflow-wrap:${r.decl['overflow-wrap'] ?? '-'}}`);
		assert.deepEqual(verstoesse, [], `Hinweiszellen trennen noch mitten im Wort:\n${verstoesse.join('\n')}`);
	});

	test('Test 2 (AC-2): Metrikname und Beispielwert trennen weiterhin automatisch', () => {
		assert.equal(regel(CSS, '.et-name')['hyphens'], 'auto', '.et-name verliert die Silbentrennung');
		assert.equal(regel(CSS, '.et-beispiel')['hyphens'], 'auto', '.et-beispiel verliert die Silbentrennung (#3510)');
	});

	test('Test 3 (AC-3): am Handy haben Marke und Haken-Grund die Schrift --g-size-9-5px, der Kopf bleibt 9,5 px', () => {
		const groessen = (sel: string) => [...HANDY_ENG, ...HANDY].map((b) => regel(b.inhalt, sel)['font-size']).filter(Boolean);
		const marke = groessen('.et-marke');
		const grund = groessen('.et-raster em[data-slot="haken-grund"]');
		assert.ok(marke.length > 0 && grund.length > 0, 'Handy-Regeln für Marke/Haken-Grund fehlen');
		assert.equal(marke.at(-1), 'var(--g-size-9-5px)', `Marke am Handy: ${marke.join(' → ')}`);
		assert.equal(grund.at(-1), 'var(--g-size-9-5px)', `Haken-Grund am Handy: ${grund.join(' → ')}`);
		assert.equal(HANDY.map((b) => regel(b.inhalt, '.et-kopf')['font-size']).filter(Boolean).at(-1), 'var(--g-size-9-5px)');
	});

	test('Test 9 (AC-1): WIRKSAME Umbruchregel des Haken-Grunds (Haken.svelte + EinstellTabelle) bricht nie mitten im Wort', () => {
		// Staging 390 px: „kein Stundenwert“ brach als „Stundenw|ert“, weil `.hk-grund` in Haken.svelte
		// `overflow-wrap: anywhere` setzt. Geprüft wird das Ergebnis der Kaskade je Bildschirmbereich,
		// egal ob die Korrektur in Haken.svelte oder als Überschreibung in EinstellTabelle landet.
		const HAKEN_CSS = stilVon(path.resolve(HERE, '..', '..', 'atoms', 'Haken.svelte'));
		// Spezifität (Klassen/Attribute, Elemente); Svelte hängt an `.hk-grund` die Scope-Klasse (+1 Klasse).
		const spez = (sel: string, scoped: boolean): number => {
			const klassen = (sel.match(/\.[\w-]+|\[[^\]]+\]|:(?!global)[\w-]+/g) ?? []).length + (scoped ? 1 : 0);
			const elemente = (sel.replace(/\[[^\]]+\]|\.[\w-]+|:[\w-]+/g, ' ').match(/(^|[\s>+~])[a-z][\w-]*/g) ?? []).length;
			return klassen * 100 + elemente;
		};
		type Dekl = { spez: number; reihe: number; decl: Record<string, string> };
		const treffer = (css: string, scoped: boolean, reihe0: number): Dekl[] =>
			alleRegeln(css).flatMap((r, i) =>
				r.sel.filter((s) => /haken-grund|\.hk-grund/.test(s)).map((s) => ({ spez: spez(s, scoped), reihe: reihe0 + i, decl: r.decl }))
			);
		const haken = treffer(HAKEN_CSS, true, 0);
		assert.ok(haken.length > 0, 'Regel .hk-grund in Haken.svelte fehlt');
		const bereiche: { wo: string; css: string[] }[] = [
			{ wo: 'Desktop (>1199 px)', css: [CSS] },
			{ wo: 'enges Raster (≤1199 px)', css: [CSS, ...HANDY_ENG.map((b) => b.inhalt)] },
			{ wo: 'Handy (≤899 px)', css: [CSS, ...HANDY_ENG.map((b) => b.inhalt), ...HANDY.map((b) => b.inhalt)] }
		];
		const verstoesse: string[] = [];
		for (const b of bereiche) {
			const alle: Dekl[] = [...haken, ...b.css.flatMap((c, i) => treffer(c, false, 1000 * (i + 1)))];
			const wirksam = (prop: string): string | undefined =>
				alle
					.filter((d) => d.decl[prop] !== undefined)
					.sort((a, c) => a.spez - c.spez || a.reihe - c.reihe)
					.at(-1)?.decl[prop];
			const ow = wirksam('overflow-wrap');
			const wb = wirksam('word-break');
			const hy = wirksam('hyphens');
			if (ow === 'anywhere' || ow === 'break-word') verstoesse.push(`${b.wo}: overflow-wrap wirksam ${ow}`);
			if (wb === 'break-all' || wb === 'break-word') verstoesse.push(`${b.wo}: word-break wirksam ${wb}`);
			if (hy === 'auto') verstoesse.push(`${b.wo}: hyphens wirksam auto`);
		}
		assert.deepEqual(verstoesse, [], `Haken-Grund bricht mitten im Wort:\n${verstoesse.join('\n')}`);
	});

	test('Test 8: Hinweis-Regeln verwenden nur Tokens (keine px-Rohwerte für Schrift)', () => {
		for (const r of hinweisRegeln()) {
			const fs = r.decl['font-size'];
			if (fs) assert.match(fs, /^var\(--g-[a-z0-9-]+\)$/, `${r.wo}: ${r.sel} font-size ${fs} ist kein Token`);
		}
	});
});
