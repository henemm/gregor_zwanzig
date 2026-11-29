// Gemeinsames Test-Werkzeug (#3560/#3561): Regeln aus dem <style>-Block einer Svelte-Komponente lesen.
// Muster wie in fix2913_metrikliste_mockup.test.ts; Layout ist im Server-Render nicht messbar, die
// Messung im Browser folgt in /e2e-verify.
import { readFileSync } from 'node:fs';

export const stilVon = (datei: string): string => readFileSync(datei, 'utf8').match(/<style[^>]*>([\s\S]*?)<\/style>/)?.[1] ?? '';
const ohneKommentare = (css: string) => css.replace(/\/\*[\s\S]*?\*\//g, '');

export type Block = { kopf: string; inhalt: string };

/** Alle Blöcke (Regeln und At-Regeln) einer Ebene. */
export function bloecke(css: string): Block[] {
	css = ohneKommentare(css);
	const aus: Block[] = [];
	let i = 0;
	let kopfStart = 0;
	while (i < css.length) {
		if (css[i] === '{') {
			let tiefe = 1;
			let j = i + 1;
			for (; j < css.length && tiefe > 0; j++) tiefe += css[j] === '{' ? 1 : css[j] === '}' ? -1 : 0;
			aus.push({ kopf: css.slice(kopfStart, i).replace(/[\s\S]*[;}]/, '').trim(), inhalt: css.slice(i + 1, j - 1) });
			i = j;
			kopfStart = j;
		} else if (css[i] === ';' || css[i] === '}') {
			i++;
			kopfStart = i;
		} else i++;
	}
	return aus;
}

export const normSel = (s: string): string => s.replace(/\s+/g, ' ').replace(/'/g, '"').trim();

/** Selektoren eines Regelkopfs, :global(...) aufgelöst. */
export const selektoren = (kopf: string): string[] => kopf.split(',').map((s) => normSel(s.replace(/:global\(([^()]*(?:\([^()]*\))?[^()]*)\)/g, '$1')));

/** Deklarationen aller Regeln (oberste Ebene von `css`), deren Selektorliste `selektor` enthält. */
export function regel(css: string, selektor: string): Record<string, string> {
	const aus: Record<string, string> = {};
	for (const b of bloecke(css)) {
		if (b.kopf.startsWith('@')) continue;
		if (!selektoren(b.kopf).includes(normSel(selektor))) continue;
		for (const d of b.inhalt.split(';')) {
			const k = d.indexOf(':');
			if (k > 0) aus[d.slice(0, k).trim()] = d.slice(k + 1).trim();
		}
	}
	return aus;
}

/** Alle Regeln einer Ebene (ohne At-Regeln) mit Kopf und Deklarationen. */
export function alleRegeln(css: string): { sel: string[]; decl: Record<string, string> }[] {
	return bloecke(css)
		.filter((b) => !b.kopf.startsWith('@'))
		.map((b) => {
			const decl: Record<string, string> = {};
			for (const d of b.inhalt.split(';')) {
				const k = d.indexOf(':');
				if (k > 0) decl[d.slice(0, k).trim()] = d.slice(k + 1).trim();
			}
			return { sel: selektoren(b.kopf), decl };
		});
}

export const atRegeln = (css: string, re: RegExp): Block[] => bloecke(css).filter((b) => re.test(b.kopf));
