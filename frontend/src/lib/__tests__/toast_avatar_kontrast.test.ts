// Issue #2901: Schrift auf Toast-Flaechen (alle kinds) und AvatarStack-Initialen auf den
// Standard-Pastellen >= 4,5:1, hell UND dunkel (AC-2, AC-3, AC-4).
// Gemessen wird der echte Code: Farbzuordnung aus Toast.svelte (`const map`) bzw. Schrift und
// Pastell-Formel aus AvatarStack.svelte; Token-Werte aus app.css (:root hell,
// :root[data-theme="dark"]; fehlt ein Token im Dark-Block, gilt der helle Wert — CSS-Kaskade).
//
//   cd frontend && npm test -- src/lib/__tests__/toast_avatar_kontrast.test.ts
import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const FRONTEND_SRC = join(fileURLToPath(new URL('.', import.meta.url)), '..', '..');
const CSS = readFileSync(join(FRONTEND_SRC, 'app.css'), 'utf-8').replace(/\/\*[\s\S]*?\*\//g, '');
const TOAST = readFileSync(join(FRONTEND_SRC, 'lib', 'components', 'mobile', 'Toast.svelte'), 'utf-8');
const AVATAR = readFileSync(join(FRONTEND_SRC, 'lib', 'components', 'atoms', 'AvatarStack.svelte'), 'utf-8');
const MIN = 4.5;
const MODI = ['hell', 'dunkel'] as const;

type Modus = (typeof MODI)[number];
type Rgba = [number, number, number, number];

function blockAb(kopf: RegExp): string {
	const m = kopf.exec(CSS);
	assert.ok(m, `Block ${kopf} fehlt in app.css`);
	const auf = CSS.indexOf('{', m!.index);
	let tiefe = 0;
	for (let i = auf; i < CSS.length; i++) {
		if (CSS[i] === '{') tiefe++;
		else if (CSS[i] === '}' && --tiefe === 0) return CSS.slice(auf + 1, i);
	}
	throw new Error('Block ohne Ende');
}
const HELL = blockAb(/:root\s*\{/);
const DUNKEL = blockAb(/:root\[data-theme=(["'])dark\1\]\s*\{/);
const decl = (block: string, name: string) =>
	block.match(new RegExp(`(?:^|[;{\\s])--${name}\\s*:\\s*([^;]+);`))?.[1].trim() ?? null;

/** HSL (Grad, %, %) → sRGB 0..255 (CSS Color 4). */
function hslZuRgb(h: number, s: number, l: number): Rgba {
	const S = s / 100;
	const L = l / 100;
	const f = (n: number) => {
		const k = (n + h / 30) % 12;
		const a = S * Math.min(L, 1 - L);
		return 255 * (L - a * Math.max(-1, Math.min(k - 3, 9 - k, 1)));
	};
	return [f(0), f(8), f(4), 1];
}

/** Wert eines Ausdrucks im Modus, var() aufgeloest, als RGBA. */
function farbe(wert: string, modus: Modus, tiefe = 0): Rgba {
	assert.ok(tiefe < 8, `var()-Kette zu tief: ${wert}`);
	const w = wert.trim().toLowerCase();
	const v = w.match(/^var\(--([a-z0-9-]+)\)$/);
	if (v) {
		const roh = (modus === 'dunkel' ? decl(DUNKEL, v[1]) : null) ?? decl(HELL, v[1]);
		assert.ok(roh, `Token --${v[1]} nicht definiert`);
		return farbe(roh!, modus, tiefe + 1);
	}
	if (w === 'transparent') return [0, 0, 0, 0];
	if (w === 'white') return [255, 255, 255, 1];
	const hex = w.match(/^#([0-9a-f]{3}|[0-9a-f]{6})$/);
	if (hex) {
		const h = hex[1].length === 3 ? hex[1].replace(/./g, (c) => c + c) : hex[1];
		return [0, 2, 4].map((i) => parseInt(h.slice(i, i + 2), 16)).concat(1) as Rgba;
	}
	const hsl = w.match(/^hsl\(\s*([\d.]+)\s+([\d.]+)%\s+([\d.]+)%\s*\)$/);
	if (hsl) return hslZuRgb(+hsl[1], +hsl[2], +hsl[3]);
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

// ─── Toast: Farbzuordnung aus Toast.svelte ────────────────────────────────────

const mapBlock = TOAST.match(/const\s+map\s*=\s*\{([\s\S]*?)\}\s*as\s+const/)?.[1] ?? '';
const TOAST_MAP = new Map<string, { bg: string; fg: string }>();
for (const m of mapBlock.matchAll(/([a-z]+)\s*:\s*\{\s*bg\s*:\s*'([^']+)'\s*,\s*fg\s*:\s*'([^']+)'\s*\}/g)) {
	TOAST_MAP.set(m[1], { bg: m[2], fg: m[3] });
}
const KINDS = ['info', 'success', 'warn', 'error'];

// Hinweiszeile (`hint`, 10px): erbt die Toast-Schrift, traegt aber eine eigene Deckkraft. Gemessen
// wird die ueber die Flaeche gemischte Farbe. Ohne opacity am Hinweis-div gilt 1.
const HINWEIS_TAG = TOAST.match(/\{#if hint\}\s*(<div\b[^>]*>)\s*\{hint\}\s*<\/div>/)?.[1] ?? null;
const HINWEIS_OPACITY = HINWEIS_TAG?.match(/opacity\s*[=:]\s*["{]?\s*([^"};\s]+)/)?.[1] ?? '1';
const HINWEIS_DECKKRAFT = HINWEIS_TAG && /^(\d+(\.\d+)?|\.\d+)$/.test(HINWEIS_OPACITY) ? +HINWEIS_OPACITY : NaN;

/** Deckende Schrift mit Deckkraft `a` ueber deckender Flaeche (sRGB-Mischung wie im Browser). */
const gemischt = (vorne: Rgba, hinten: Rgba, a: number): Rgba =>
	[0, 1, 2].map((i) => vorne[i] * a + hinten[i] * (1 - a)).concat(1) as Rgba;

describe('#2901 AC-2/AC-4: Toast-Schrift auf jeder Toast-Flaeche >= 4,5:1 (hell und dunkel)', () => {
	test('Messaufbau: alle vier kinds in der Toast-Map gefunden', () => {
		for (const k of KINDS) {
			assert.ok(TOAST_MAP.has(k), `kind ${k} nicht in Toast.svelte-map gefunden: ${[...TOAST_MAP.keys()].join(', ')}`);
		}
	});
	test('Messaufbau: Hinweiszeile und ihre Deckkraft in Toast.svelte gefunden', () => {
		assert.ok(HINWEIS_TAG, 'Hinweis-div ({#if hint}) in Toast.svelte nicht gefunden');
		assert.ok(
			HINWEIS_DECKKRAFT >= 0 && HINWEIS_DECKKRAFT <= 1,
			`Deckkraft der Hinweiszeile nicht auswertbar: ${HINWEIS_OPACITY}`
		);
	});
	for (const kind of KINDS) {
		for (const modus of MODI) {
			test(`Toast ${kind} (${modus})`, () => {
				const t = TOAST_MAP.get(kind);
				assert.ok(t, `kind ${kind} fehlt`);
				const schrift = farbe(t!.fg, modus);
				const flaeche = farbe(t!.bg, modus);
				assert.equal(schrift[3], 1, `Toast ${kind}: Schrift nicht deckend (${t!.fg})`);
				assert.equal(flaeche[3], 1, `Toast ${kind}: Flaeche nicht deckend (${t!.bg})`);
				const k = kontrast(schrift, flaeche);
				assert.ok(k >= MIN, `Toast ${kind} (${modus}): ${t!.fg} auf ${t!.bg} = ${k.toFixed(2)}:1 < ${MIN}`);
			});
			test(`Toast ${kind} (${modus}): Hinweiszeile mit ihrer Deckkraft`, () => {
				const t = TOAST_MAP.get(kind);
				assert.ok(t, `kind ${kind} fehlt`);
				assert.ok(HINWEIS_DECKKRAFT >= 0 && HINWEIS_DECKKRAFT <= 1, 'Messaufbau: Deckkraft der Hinweiszeile fehlt');
				const flaeche = farbe(t!.bg, modus);
				const k = kontrast(gemischt(farbe(t!.fg, modus), flaeche, HINWEIS_DECKKRAFT), flaeche);
				assert.ok(
					k >= MIN,
					`Toast ${kind} (${modus}) Hinweis: ${t!.fg} mit Deckkraft ${HINWEIS_DECKKRAFT} auf ${t!.bg} = ${k.toFixed(2)}:1 < ${MIN}`
				);
			});
		}
	}
});

// ─── AvatarStack: Initialen-Schrift und Standard-Pastell aus AvatarStack.svelte ─

const AV_FG = AVATAR.match(/style:color="([^"]+)"/)?.[1] ?? null;
const FORMEL = AVATAR.match(/hsl\(\$\{\(i\s*\*\s*(\d+)\)\s*%\s*360\}\s+([\d.]+)%\s+([\d.]+)%\)/);
const PASTELLE: string[] = [];
if (FORMEL) {
	const schritt = +FORMEL[1];
	const toene = new Set<number>();
	for (let i = 0; i < 360; i++) toene.add((i * schritt) % 360);
	for (const h of [...toene].sort((a, b) => a - b)) PASTELLE.push(`hsl(${h} ${FORMEL[2]}% ${FORMEL[3]}%)`);
}

describe('#2901 AC-3/AC-4: AvatarStack-Initialen auf jedem Standard-Pastell >= 4,5:1 (hell und dunkel)', () => {
	test('Messaufbau: Schriftfarbe und Pastell-Formel in AvatarStack.svelte gefunden', () => {
		assert.ok(AV_FG, 'style:color in AvatarStack.svelte nicht gefunden');
		assert.ok(FORMEL, 'Pastell-Formel hsl(${(i * N) % 360} S% L%) in AvatarStack.svelte nicht gefunden');
		assert.ok(PASTELLE.length >= 6, `zu wenige Pastell-Toene: ${PASTELLE.length}`);
	});
	for (const modus of MODI) {
		test(`AvatarStack (${modus}): Initialen auf allen Standard-Pastellen`, () => {
			assert.ok(AV_FG && PASTELLE.length > 0, 'Messaufbau fehlt');
			const schrift = farbe(AV_FG!, modus);
			assert.equal(schrift[3], 1, `AvatarStack: Schrift nicht deckend (${AV_FG})`);
			const zuSchwach = PASTELLE.map((p) => ({ p, k: kontrast(schrift, farbe(p, modus)) })).filter((x) => x.k < MIN);
			assert.deepEqual(
				zuSchwach.map((x) => `${x.p} = ${x.k.toFixed(2)}:1`),
				[],
				`AvatarStack (${modus}): ${AV_FG} unter ${MIN}:1 auf ${zuSchwach.length}/${PASTELLE.length} Pastellen`
			);
		});
	}
});
