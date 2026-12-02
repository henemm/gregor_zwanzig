// TDD RED — Issue #3260, Schritt 3, Scheibe B1: Etappen-Pille kennt vier Stufen.
// Spec: docs/specs/modules/feat_3260_s3b1_etappen_pille_vier_stufen.md (AC-3, AC-4, AC-5, AC-6, AC-7)
//
// Echter SSR-Render (svelte/server, kein Mock) von TripStageRow (Zeile der Trip-Übersicht,
// HubOverview) und StageCardM (mobile Karte, auch im Etappen-Panel EditStagesPanelNew):
//   - risk="orange" → Pille mit data-tone="orange" und Wort „Kritisch“ (en „Critical“), nicht neutral.
//   - grün/gelb/rot/ohne bleiben unverändert (Ton + Wort).
// Kontrast (AC-7): Schrift --g-ampel-orange-text gegen die tatsächliche Pillen-Fläche
// (Hintergrund der Pill-Regel, über --g-card gemischt) >= 4,5:1 in Hell und Dunkel.
// doc-compliance-test (nur der Kontrast-Teil liest app.css, Muster ampel_tokens_kontrast.test.ts)
//
// RED heute: riskToPill kennt 'orange' nicht (→ neutral „—“), keine Pill-Regel für data-tone="orange",
// kein Token --g-ampel-orange-text.
//
//   cd frontend && npm test -- src/lib/components/trip-detail/__tests__/etappen_pille_vier_stufen_3260.test.ts

import { test, describe, afterEach } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import path from 'node:path';
import * as P from './f9Pruefstand.ts';

const { locale, komp, html, td, ETAPPEN } = P;
afterEach(() => locale.set('de'));

const TripStageRow = await komp(td('TripStageRow.svelte'));
const StageCardM = await komp(path.join(P.KOMP, 'mobile', 'StageCardM.svelte'));

const STAGE = ETAPPEN[0];

/** Die eine Pille des Renders: data-tone und sichtbarer Text. */
function pille(markup: string): { tone: string; text: string } {
	const m = markup.match(/<span[^>]*data-slot="pill"[^>]*>([\s\S]*?)<\/span>/);
	assert.ok(m, `keine Pille im Render:\n${markup.slice(0, 1500)}`);
	const tone = m![0].match(/data-tone="([^"]*)"/)?.[1] ?? '';
	const text = m![1].replace(/<[^>]*>/g, '').replace(/\s+/g, ' ').trim();
	return { tone, text };
}

const zeile = (risk: unknown) => pille(html(TripStageRow, { stage: STAGE, index: 0, risk }));
const karte = (risk: unknown) => pille(html(StageCardM, { stage: STAGE, index: 0, risk }));

const ANSICHTEN: [string, (r: unknown) => { tone: string; text: string }][] = [
	['TripStageRow (Trip-Übersicht, AC-3/AC-4)', zeile],
	['StageCardM (mobile Karte und Etappen-Panel, AC-5/AC-6)', karte]
];

for (const [name, bau] of ANSICHTEN) {
	describe(`#3260 B1: ${name}`, () => {
		test('orange, Deutsch → Orange-Ton und „Kritisch“, nicht neutral', () => {
			locale.set('de');
			const p = bau('orange');
			assert.equal(p.tone, 'orange', `Pille trägt Ton „${p.tone}“ statt „orange“`);
			assert.equal(p.text, 'Kritisch');
		});

		test('orange, Englisch → Orange-Ton und „Critical“', () => {
			locale.set('en');
			const p = bau('orange');
			assert.equal(p.tone, 'orange');
			assert.equal(p.text, 'Critical');
		});

		test('grün/gelb/rot/ohne unverändert (Ton + Wort)', () => {
			locale.set('de');
			// Pill.svelte bildet good/warn/bad/neutral auf success/warning/danger/default ab (#371).
			assert.deepEqual(bau('green'), { tone: 'success', text: 'OK' });
			assert.deepEqual(bau('yellow'), { tone: 'warning', text: 'Achten' });
			assert.deepEqual(bau('red'), { tone: 'danger', text: 'Risiko' });
			assert.deepEqual(bau(null), { tone: 'default', text: '—' });
			assert.deepEqual(bau(undefined), { tone: 'default', text: '—' });
		});
	});
}

// ─── AC-1: Katalog und Abbildung in beiden Sprachen (ohne Neuladen) ──────────
// Hinweis für GREEN: die Bestandstests hilfstexte_sprache.test.ts (drei Wörter) und
// deutsch_unveraendert.test.ts (Schlüsselliste NEU_IN_F3 um 'bausteine.risiko.orange') werden
// laut Spec mit der Umsetzung umgeschrieben (PO-Mapping #1223 durch E5 abgelöst).

describe('#3260 B1 AC-1: Katalog bausteine.risiko.orange und riskToPill in DE/EN', () => {
	test('Katalog: de „Kritisch“, en „Critical“', () => {
		assert.equal(P.trFor('de', 'bausteine.risiko.orange'), 'Kritisch');
		assert.equal(P.trFor('en', 'bausteine.risiko.orange'), 'Critical');
	});
	test('riskToPill folgt der Sprache zum Aufrufzeitpunkt (vier Wörter)', async () => {
		const { riskToPill } = await import(path.join(P.FRONTEND, 'src/lib/utils/stageRisk.ts'));
		const vier = () => ['red', 'orange', 'yellow', 'green'].map((r) => riskToPill(r).label);
		locale.set('de');
		assert.deepEqual(vier(), ['Risiko', 'Kritisch', 'Achten', 'OK']);
		locale.set('en');
		assert.deepEqual(vier(), ['Risk', 'Critical', 'Caution', 'OK']);
	});
});

// ─── AC-7: Kontrast Schrift gegen Pillen-Fläche ───────────────────────────────

const APP_CSS = readFileSync(path.join(P.FRONTEND, 'src', 'app.css'), 'utf-8').replace(/\/\*[\s\S]*?\*\//g, '');
type Rgb = [number, number, number];
type Modus = 'hell' | 'dunkel';

function blockAb(css: string, kopfIndex: number): string {
	const auf = css.indexOf('{', kopfIndex);
	let tiefe = 0;
	for (let i = auf; i < css.length; i++) {
		if (css[i] === '{') tiefe++;
		else if (css[i] === '}' && --tiefe === 0) return css.slice(auf + 1, i);
	}
	throw new Error('Block ohne schließende Klammer');
}
const hellBlock = () => blockAb(APP_CSS, /:root\s*\{/.exec(APP_CSS)!.index);
const darkBlock = () => blockAb(APP_CSS, /:root\[data-theme=(["'])dark\1\]\s*\{/.exec(APP_CSS)!.index);
function deklaration(block: string, name: string): string | null {
	const m = block.match(new RegExp(`(?:^|[;{\\s])--${name}\\s*:\\s*([^;]+);`));
	return m ? m[1].trim() : null;
}
function roh(name: string, modus: Modus, streng = false): string {
	const dunkel = modus === 'dunkel' ? deklaration(darkBlock(), name) : null;
	if (modus === 'dunkel' && streng) {
		assert.ok(dunkel, `TDD RED: --${name} fehlt im Dark-Block (eigener Dark-Wert verlangt)`);
		return dunkel!;
	}
	const w = dunkel ?? deklaration(hellBlock(), name);
	assert.ok(w, `TDD RED: Token --${name} fehlt im ersten :root-Block von app.css`);
	return w!;
}
function hexRgb(w: string): Rgb {
	const hex = w.toLowerCase().match(/^#([0-9a-f]{3}|[0-9a-f]{6})$/);
	assert.ok(hex, `keine deckende Hex-Farbe: ${w}`);
	const h = hex![1].length === 3 ? hex![1].replace(/./g, (c) => c + c) : hex![1];
	return [0, 1, 2].map((i) => parseInt(h.slice(i * 2, i * 2 + 2), 16)) as Rgb;
}
function farbe(name: string, modus: Modus, streng = false, tiefe = 0): Rgb {
	assert.ok(tiefe < 8, `var()-Kette bei --${name} zu tief`);
	const w = roh(name, modus, streng && tiefe === 0).toLowerCase();
	const v = w.match(/^var\(--([a-z0-9-]+)(?:\s*,[^)]*)?\)$/);
	return v ? farbe(v[1], modus, false, tiefe + 1) : hexRgb(w);
}
function luminanz([r, g, b]: Rgb): number {
	const k = (c: number) => {
		const s = c / 255;
		return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
	};
	return 0.2126 * k(r) + 0.7152 * k(g) + 0.0722 * k(b);
}
function kontrast(a: Rgb, b: Rgb): number {
	const [h, d] = [luminanz(a), luminanz(b)].sort((x, y) => y - x);
	return (h + 0.05) / (d + 0.05);
}
const mische = (vorn: Rgb, a: number, hinten: Rgb): Rgb => vorn.map((c, i) => c * a + hinten[i] * (1 - a)) as Rgb;

/** Deklarationen der Pill-Regel für data-tone="orange" im Modus (Dark-Regel überschreibt, falls vorhanden). */
function orangeRegel(modus: Modus): Record<string, string> {
	const regeln: { sel: string; body: string }[] = [];
	const re = /([^{}]+)\{([^{}]*)\}/g;
	for (let m = re.exec(APP_CSS); m; m = re.exec(APP_CSS)) regeln.push({ sel: m[1].trim(), body: m[2] });
	const passt = (sel: string, dunkel: boolean) =>
		sel.split(',').map((s) => s.trim()).some((s) =>
			s.includes('[data-slot="pill"]') && s.includes('[data-tone="orange"]') && !s.includes('[data-outlined]') &&
			!s.includes('[data-schild') && s.includes(':root[data-theme="dark"]') === dunkel);
	const decl: Record<string, string> = {};
	const sammle = (body: string) => {
		for (const d of body.split(';')) {
			const i = d.indexOf(':');
			if (i > 0) decl[d.slice(0, i).trim()] = d.slice(i + 1).trim();
		}
	};
	for (const r of regeln) if (passt(r.sel, false)) sammle(r.body);
	assert.ok(decl.color, 'TDD RED: app.css hat keine Pill-Regel [data-slot="pill"][data-tone="orange"] mit Schriftfarbe');
	if (modus === 'dunkel') for (const r of regeln) if (passt(r.sel, true)) sammle(r.body);
	return decl;
}

/** Farbwert (var/hex/rgba/color-mix mit transparent) als Fläche über --g-card. */
function flaeche(wert: string, modus: Modus): Rgb {
	const karte = farbe('g-card', modus);
	const w = wert.toLowerCase().replace(/\s+/g, ' ').trim();
	const rgba = w.match(/^rgba?\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*(?:,\s*([\d.]+)\s*)?\)$/);
	if (rgba) return mische([+rgba[1], +rgba[2], +rgba[3]], rgba[4] === undefined ? 1 : +rgba[4], karte);
	const mix = w.match(/^color-mix\(in srgb, ?var\(--([a-z0-9-]+)\) ?([\d.]+)%, ?transparent\)$/);
	if (mix) return mische(farbe(mix[1], modus), +mix[2] / 100, karte);
	const v = w.match(/^var\(--([a-z0-9-]+)\)$/);
	if (v) return farbe(v[1], modus);
	return hexRgb(w);
}

describe('#3260 B1 AC-7: Orange-Pille Schrift gegen Fläche >= 4,5:1', () => {
	test('Pill-Regel nutzt Text-Token --g-ampel-orange-text als Schrift und --g-ampel-orange als Fläche', () => {
		const d = orangeRegel('hell');
		assert.match(d.color, /var\(--g-ampel-orange-text\)/, `Schriftfarbe ist ${d.color}`);
		assert.match(d.background ?? '', /--g-ampel-orange\b(?!-)/, `Fläche ist ${d.background} (Tönung aus --g-ampel-orange verlangt)`);
	});
	for (const modus of ['hell', 'dunkel'] as Modus[]) {
		test(`--g-ampel-orange-text (${modus}) hat eigenen Wert und >= 4,5:1 gegen die Pillen-Fläche`, () => {
			const d = orangeRegel(modus);
			const schrift = farbe('g-ampel-orange-text', modus, modus === 'dunkel');
			const k = kontrast(schrift, flaeche(d.background, modus));
			assert.ok(k >= 4.5, `Orange-Pille (${modus}): nur ${k.toFixed(2)}:1`);
		});
	}
});
