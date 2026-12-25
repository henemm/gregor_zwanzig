// Issue #2521 S1, AC-14 (Spec begriff_erklaerung_infobox.md): Lesbarkeit der Infobox
// (Design-Leitprinzip „hoher Kontrast = Lesbarkeit“). Die Faelle zu Sprechblase und
// ⓘ-Tippflaeche sind mit den Bausteinen entfallen (#3969).
//
// Gemessen wird fuer das PAAR aus Textfarbe und Hintergrund, das die Datei WIRKLICH
// deklariert (Inline-Stil im Markup und uebersetztes Komponenten-CSS), der WCAG-Kontrast
// mit den Werten aus app.css. Kein `--g-ink-4` (2.85:1, nur Placeholder/Disabled).
//
// Pfadregel #1409: alles relativ zu DIESER Datei.
//
//   cd frontend && npm test -- src/lib/components/molecules/begriff_erklaerung_kontrast_und_tippflaeche.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { existsSync, readFileSync } from 'node:fs';
import { join } from 'node:path';
import { compile } from 'svelte/compiler';
import { COMPONENTS, FRONTEND } from '../shared/__tests__/infoboxSsr.ts';

const APP_CSS = readFileSync(join(FRONTEND, 'src/app.css'), 'utf-8');

function token(name: string): string {
	const m = APP_CSS.match(new RegExp(`--${name}:\\s*(#[0-9a-fA-F]{6})\\b`));
	assert.ok(m, `Token --${name} ist in app.css nicht als #rrggbb definiert (Bausteine duerfen nur solche Tokens als Text-/Hintergrundfarbe nutzen)`);
	return m![1];
}

function luminanz(hex: string): number {
	const kanal = (i: number) => {
		const c = parseInt(hex.slice(1 + i * 2, 3 + i * 2), 16) / 255;
		return c <= 0.03928 ? c / 12.92 : Math.pow((c + 0.055) / 1.055, 2.4);
	};
	return 0.2126 * kanal(0) + 0.7152 * kanal(1) + 0.0722 * kanal(2);
}

function kontrast(a: string, b: string): number {
	const [hell, dunkel] = [luminanz(a), luminanz(b)].sort((x, y) => y - x);
	return (hell + 0.05) / (dunkel + 0.05);
}

const DATEIEN = {
	infobox: join(COMPONENTS, 'molecules/Infobox.svelte')
};

/** Quelltext ohne Kommentare + uebersetztes CSS: alle Stilquellen einer Datei. */
function stilquellen(datei: string): { quelle: string; stil: string } {
	assert.ok(existsSync(datei), `${datei} existiert nicht`);
	const quelle = readFileSync(datei, 'utf-8');
	const css = compile(quelle, { generate: 'server', filename: datei }).css?.code ?? '';
	const inline = [...quelle.matchAll(/style="([^"]*)"/g)].map((m) => m[1]).join(' ');
	const klassen = [...quelle.matchAll(/class="([^"]*)"/g)].map((m) => m[1]).join(' ');
	return { quelle: quelle.replace(/<!--[\s\S]*?-->/g, '').replace(/\/\*[\s\S]*?\*\//g, ''), stil: `${inline}\n${css}\n${klassen}` };
}

function tokensFuer(stil: string, eigenschaft: RegExp): string[] {
	const treffer: string[] = [];
	const re = new RegExp(`(?:^|[;{\\s])${eigenschaft.source}\\s*:\\s*var\\(--(g-[a-z0-9-]+)\\)`, 'g');
	let m: RegExpExecArray | null;
	while ((m = re.exec(stil))) treffer.push(m[1]);
	return treffer;
}

describe('AC-14: Kontrast (WCAG-AA, mindestens 4.5:1) — nie --g-ink-4', () => {
	for (const [name, datei] of [
		['Infobox', DATEIEN.infobox]
	] as const) {
		test(`${name}: deklarierte Textfarbe auf deklariertem Hintergrund hat mindestens 4.5:1`, () => {
			const { stil } = stilquellen(datei);
			const farben = tokensFuer(stil, /color/);
			const gründe = tokensFuer(stil, /background(?:-color)?/);
			assert.ok(farben.length > 0, `${name}: keine Textfarbe als var(--g-…) deklariert`);
			assert.ok(gründe.length > 0, `${name}: kein Hintergrund als var(--g-…) deklariert`);
			for (const f of farben) {
				for (const b of gründe) {
					const k = kontrast(token(f), token(b));
					assert.ok(k >= 4.5, `${name}: --${f} auf --${b} hat nur ${k.toFixed(2)}:1`);
				}
			}
		});
	}

	test('die Infobox verwendet kein --g-ink-4', () => {
		for (const [name, datei] of Object.entries(DATEIEN)) {
			const { quelle, stil } = stilquellen(datei);
			assert.ok(!quelle.includes('--g-ink-4') && !stil.includes('--g-ink-4'), `${name}: --g-ink-4 (2.85:1) verwendet`);
		}
	});
});
