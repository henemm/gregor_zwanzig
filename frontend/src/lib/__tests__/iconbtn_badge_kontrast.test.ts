// Issue #2904 (F006): Zähl-Badge des IconBtn (Drawer/Sheet) — Badge-Schrift auf Badge-Fläche
// muss in hell UND dunkel >= 4,5:1 haben (Leitprinzip „Hoher Kontrast = Lesbarkeit",
// design_system.md; Akzent als Fläche unter Text = --g-accent-deep, ADR-0110-Nachtrag #2879).
//
// Gerechnet wird mit den Werten, die das per SSR GERENDERTE Badge tatsächlich trägt
// (style-Attribut des <span>), aufgelöst gegen app.css: heller :root bzw. Dark-Block
// :root[data-theme="dark"], der fehlende Tokens aus hell erbt. Gegenprobe: mit
// `style:background="var(--g-accent)"` fällt hell auf ≈4,34:1 — dieser Test wird rot.
//
//   cd frontend && npm test -- src/lib/__tests__/iconbtn_badge_kontrast.test.ts
import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { register } from 'node:module';
import path from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const FRONTEND = path.resolve(HERE, '../../..');
register(pathToFileURL(path.join(FRONTEND, 'test-app-environment-stub-hooks.mjs')).href, pathToFileURL(FRONTEND + '/').href);
register(pathToFileURL(path.join(FRONTEND, 'test-svelte-ssr-hooks.mjs')).href, pathToFileURL(FRONTEND + '/').href);
const { render } = await import('svelte/server');
const IconBtn = (await import(pathToFileURL(path.join(FRONTEND, 'src/lib/components/mobile/IconBtn.svelte')).href)).default;

const ohneKommentare = (s: string) => s.replace(/\/\*[\s\S]*?\*\//g, '');
const CSS = ohneKommentare(readFileSync(path.join(FRONTEND, 'src/app.css'), 'utf-8'));
const MIN = 4.5;

type Modus = 'hell' | 'dunkel';
type Rgba = [number, number, number, number];

function blockAb(quelle: string, kopf: RegExp): string {
	const m = kopf.exec(quelle);
	assert.ok(m, `Block ${kopf} fehlt`);
	const auf = quelle.indexOf('{', m!.index);
	let tiefe = 0;
	for (let i = auf; i < quelle.length; i++) {
		if (quelle[i] === '{') tiefe++;
		else if (quelle[i] === '}' && --tiefe === 0) return quelle.slice(auf + 1, i);
	}
	throw new Error('Block ohne Ende');
}
const HELL = blockAb(CSS, /:root\s*\{/);
const DUNKEL = blockAb(CSS, /:root\[data-theme=(["'])dark\1\]\s*\{/);
const decl = (block: string, name: string) =>
	block.match(new RegExp(`(?:^|[;{\\s])${name}\\s*:\\s*([^;]+);`))?.[1].trim() ?? null;

function farbe(wert: string, modus: Modus, tiefe = 0): Rgba {
	assert.ok(tiefe < 8, `var()-Kette zu tief: ${wert}`);
	const w = wert.trim().toLowerCase();
	const v = w.match(/^var\((--[a-z0-9-]+)\)$/);
	if (v) {
		const roh = (modus === 'dunkel' ? decl(DUNKEL, v[1]) : null) ?? decl(HELL, v[1]);
		assert.ok(roh, `Token ${v[1]} nicht definiert`);
		return farbe(roh!, modus, tiefe + 1);
	}
	const hex = w.match(/^#([0-9a-f]{3}|[0-9a-f]{6})$/);
	if (hex) {
		const h = hex[1].length === 3 ? hex[1].replace(/./g, (c) => c + c) : hex[1];
		return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16)).concat(1) as Rgba;
	}
	const r = w.match(/^rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+)\s*)?\)$/);
	assert.ok(r, `Farbe nicht auswertbar: ${wert}`);
	return [+r![1], +r![2], +r![3], r![4] === undefined ? 1 : +r![4]];
}
function kontrast(a: Rgba, b: Rgba): number {
	const lum = (c: Rgba) => {
		const k = c.slice(0, 3).map((x) => {
			const s = x / 255;
			return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
		});
		return 0.2126 * k[0] + 0.7152 * k[1] + 0.0722 * k[2];
	};
	const [h, d] = [lum(a), lum(b)].sort((x, y) => y - x);
	return (h + 0.05) / (d + 0.05);
}

/** style-Attribut des gerenderten Badge-<span> (erkannt am Inhalt „3“). */
function badgeStil(): Record<string, string> {
	const html: string = render(IconBtn, { props: { kind: 'menu', label: 'Menü', badge: 3 } }).body;
	const span = html.match(/<span\b[^>]*\bstyle="([^"]*)"[^>]*>\s*3\s*<\/span>/);
	assert.ok(span, `Badge-<span> mit Inhalt 3 nicht gerendert:\n${html}`);
	const stil: Record<string, string> = {};
	for (const teil of span![1].split(';')) {
		const i = teil.indexOf(':');
		if (i > 0) stil[teil.slice(0, i).trim()] = teil.slice(i + 1).trim();
	}
	return stil;
}

describe('#2904 F006: IconBtn-Badge — Schrift auf Fläche >= 4,5:1 (gerendert, hell und dunkel)', () => {
	// Adversary F001: badgeStil() laeuft IN jedem test() — fehlt der Badge, ist das ein echter
	// Testfehler (im describe-Koerper meldete Node nur einen Ladefehler bei Exit 0).
	test('Badge setzt eigene Fläche und eigene Schriftfarbe', () => {
		const stil = badgeStil();
		assert.ok(stil.background, `kein background am Badge: ${JSON.stringify(stil)}`);
		assert.ok(stil.color, `keine color am Badge: ${JSON.stringify(stil)}`);
	});
	// Adversary F002: eine eigene Deckkraft liesse den unbekannten Grund durchscheinen —
	// das Badge bleibt voll deckend.
	test('Badge ist nicht abgeblendet (opacity 1)', () => {
		const stil = badgeStil();
		assert.equal(+(stil.opacity ?? 1), 1, `Badge-opacity ${stil.opacity}`);
	});
	for (const modus of ['hell', 'dunkel'] as Modus[]) {
		test(`Badge-Kontrast — ${modus}`, () => {
			const stil = badgeStil();
			const flaeche = farbe(stil.background, modus);
			const schrift = farbe(stil.color, modus);
			assert.equal(flaeche[3], 1, `${modus}: Badge-Fläche nicht deckend`);
			assert.equal(schrift[3], 1, `${modus}: Badge-Schrift nicht deckend`);
			const k = kontrast(schrift, flaeche);
			assert.ok(k >= MIN, `${modus}: ${stil.color} auf ${stil.background} = ${k.toFixed(2)}:1 < ${MIN}:1`);
		});
	}
});
