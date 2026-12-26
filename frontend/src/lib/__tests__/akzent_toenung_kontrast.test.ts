// Issue #2909 (Nebenbefund #2400): restliche Hell-Akzent-rgba-Literale auf Tokens.
// Spec: docs/specs/fast/dark-mode-akzent-tokens-2909.md — AC-2, AC-3, AC-5.
//
// Gerechnet wird mit den Ausdruecken, die die sechs Komponenten TATSAECHLICH setzen,
// aufgeloest gegen app.css (heller :root bzw. Dark-Block; fehlt ein Token im Dark-Block,
// gilt der helle Wert — dann folgt die Stelle dem Dunkelmodus nicht).
//
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types \
//     --experimental-test-module-mocks --test src/lib/__tests__/akzent_toenung_kontrast.test.ts
import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { join } from 'node:path';
import { fileURLToPath } from 'node:url';

const FRONTEND_SRC = join(fileURLToPath(new URL('.', import.meta.url)), '..', '..');
const lies = (rel: string) => readFileSync(join(FRONTEND_SRC, rel), 'utf-8');
const CSS = lies('app.css').replace(/\/\*[\s\S]*?\*\//g, '');
const MIN = 4.5;

type Modus = 'hell' | 'dunkel';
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

function farbe(wert: string, modus: Modus, tiefe = 0): Rgba {
	assert.ok(tiefe < 8, `var()-Kette zu tief: ${wert}`);
	const w = wert.trim().toLowerCase();
	const v = w.match(/^var\(--([a-z0-9-]+)\)$/);
	if (v) {
		const roh = (modus === 'dunkel' ? decl(DUNKEL, v[1]) : null) ?? decl(HELL, v[1]);
		assert.ok(roh, `Token --${v[1]} nicht definiert`);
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
const ueber = (f: Rgba, g: Rgba): Rgba => [0, 1, 2].map((i) => f[i] * f[3] + g[i] * (1 - f[3])).concat(1) as Rgba;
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

function treffer(rel: string, muster: RegExp, nr = 0): string {
	const alle = [...lies(rel).matchAll(new RegExp(muster.source, muster.flags.includes('g') ? muster.flags : muster.flags + 'g'))];
	assert.ok(alle[nr], `${rel}: Ausdruck ${muster} (Treffer ${nr + 1}) nicht gefunden`);
	return alle[nr][1].trim();
}

/** Die sechs Stellen: tatsaechlicher Ausdruck, bisherige Hell-Festfarbe, ob Akzentschrift darauf steht. */
const STELLEN: { name: string; wert: () => string; hellAlt: Rgba; schrift: boolean }[] = [
	{
		name: 'BrandSidebar: aktiver Link',
		wert: () => treffer('lib/brand/BrandSidebar.svelte', /background:\{isActive\s*\?\s*'([^']+)'/, 0),
		hellAlt: [196, 90, 42, 0.1],
		schrift: true
	},
	{
		name: 'BrandSidebar: aktiver Zaehler-Chip',
		wert: () => treffer('lib/brand/BrandSidebar.svelte', /background:\{isActive\s*\?\s*'([^']+)'/, 1),
		hellAlt: [196, 90, 42, 0.12],
		schrift: true
	},
	{
		name: 'ElevSparkline: Standard-Fuellung',
		wert: () => treffer('lib/components/ui/elev-sparkline/ElevSparkline.svelte', /fill\s*=\s*'([^']+)'/),
		hellAlt: [196, 90, 42, 0.1],
		schrift: false
	},
	{
		name: 'TripStageRow: aktive Etappe',
		wert: () => treffer('lib/components/trip-detail/TripStageRow.svelte', /background:\s*\{active\s*\?\s*'([^']+)'/),
		hellAlt: [196, 90, 42, 0.05],
		schrift: false
	},
	{
		name: 'WaypointCard: Hover',
		wert: () => treffer('lib/components/trip-detail/waypoints/WaypointCard.svelte', /\.waypoint-card:hover\s*\{\s*background:\s*([^;]+);/),
		hellAlt: [196, 90, 42, 0.03],
		schrift: false
	},
	{
		name: 'WaypointCard: Auswahl',
		wert: () => treffer('lib/components/trip-detail/waypoints/WaypointCard.svelte', /\.waypoint-card--active\s*\{\s*background:\s*([^;]+);/),
		hellAlt: [196, 90, 42, 0.05],
		schrift: false
	},
	{
		name: 'AnlegeReiter: Pille',
		wert: () => treffer('lib/components/shared/anlege-rahmen/AnlegeReiter.svelte', /\.pille\s*\{[^}]*?background:\s*([^;]+);/),
		hellAlt: [196, 90, 42, 0.1],
		schrift: true
	},
	{
		name: 'Admin: offener Antrag',
		wert: () => treffer('routes/admin/+page.svelte', /data-testid="admin-open-request"[\s\S]*?style="background:\s*([^;]+);/),
		hellAlt: [196, 90, 42, 0.12],
		schrift: true
	}
];

describe('#2909 AC-5: Hellmodus pixelgleich zu den bisherigen Festfarben', () => {
	for (const s of STELLEN) {
		test(s.name, () => {
			assert.deepEqual(farbe(s.wert(), 'hell'), s.hellAlt);
		});
	}
	test('Tokens: Hellwerte 0,03 / 0,05 / 0,10 / 0,12', () => {
		assert.deepEqual(farbe('var(--g-accent-tint-faint)', 'hell'), [196, 90, 42, 0.03]);
		assert.deepEqual(farbe('var(--g-accent-tint-soft)', 'hell'), [196, 90, 42, 0.05]);
		assert.deepEqual(farbe('var(--g-sidebar-active-bg)', 'hell'), [196, 90, 42, 0.1]);
		assert.deepEqual(farbe('var(--g-accent-tint-strong)', 'hell'), [196, 90, 42, 0.12]);
	});
});

describe('#2909 AC-3: im Dunkelmodus folgt jede Stelle dem Dark-Block', () => {
	for (const s of STELLEN) {
		test(s.name, () => {
			assert.notDeepEqual(farbe(s.wert(), 'dunkel'), farbe(s.wert(), 'hell'), `${s.name}: dunkel = hell (${s.wert()})`);
		});
	}
	test('Tönungs-Tokens im Dunkelblock eigens definiert und verschieden vom Hellblock', () => {
		for (const t of ['g-accent-tint-faint', 'g-accent-tint-soft', 'g-accent-tint-strong', 'g-sidebar-active-bg']) {
			const d = decl(DUNKEL, t);
			assert.ok(d, `--${t} fehlt im Dunkelblock`);
			assert.notEqual(d, decl(HELL, t), `--${t}: dunkel = hell`);
		}
	});
	test('neue Tokens dunkel: Basis 224,122,74 mit 0,07 / 0,10 / 0,12', () => {
		assert.deepEqual(farbe('var(--g-accent-tint-faint)', 'dunkel'), [224, 122, 74, 0.07]);
		assert.deepEqual(farbe('var(--g-accent-tint-soft)', 'dunkel'), [224, 122, 74, 0.1]);
		assert.deepEqual(farbe('var(--g-accent-tint-strong)', 'dunkel'), [224, 122, 74, 0.12]);
	});
});

describe('#2909 AC-2: Akzentschrift auf den Tönungen >= 4,5:1 über Karte und Papier', () => {
	for (const modus of ['hell', 'dunkel'] as Modus[]) {
		for (const grundToken of ['g-card', 'g-paper']) {
			for (const s of STELLEN.filter((x) => x.schrift)) {
				test(`${modus} / --${grundToken} / ${s.name}`, () => {
					const flaeche = ueber(farbe(s.wert(), modus), farbe(`var(--${grundToken})`, modus));
					const k = kontrast(farbe('var(--g-accent-deep)', modus), flaeche);
					assert.ok(k >= MIN, `${modus} --${grundToken} ${s.name}: ${k.toFixed(2)}:1 < ${MIN}:1`);
				});
			}
		}
	}
});
