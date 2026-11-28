// TDD RED — Optik-Paket Abnahme #3009: #3527 Etappen, #3528 Wetter, #3529 Kopf/Übersicht/Zustellung, #3530 Orte.
// Spec: docs/specs/modules/feat_3527_optik_paket.md — AC-1 bis AC-19 (Kern-Anteil).
// Soll-Werte: docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html (Fassung 4).
//
// Geprüft wird dort, wo es WIRKT:
//   - Texte/Attribute: Server-Render (svelte/server) der ECHTEN Bausteine bzw. Seiten-Prüfstände (f9/f10), kein Mock.
//   - Optik: die ECHTE Compiler-Ausgabe (svelte/compiler, gescopte CSS) jedes Bausteins. Ausgewertet wird die
//     WIRKSAME Deklaration je Breite (Regeln ohne Bedingung + @media/@container-Zweige, die bei 390 px bzw.
//     1280 px gelten, in Quellreihenfolge), Design-Tokens aufgelöst aus app.css (:root, hell). So zählt kein
//     Kommentar und keine tote Regel; ob ein Wert über ein Token kommt, ist egal, solange er wirkt.
//
// Nicht als Kern-Test (Live-Nachweis nach Push, Staging):
//   - AC-12 Sonnenstunden-Farbe auf Staging (Datenprüfung); hier nur die Reihenfolge von leisteVon (orange vor gelb).
//   - AC-17 „eine Zeile bei 390 px“ (Playwright-Höhe); hier nur die Schriftregel.
//   - AC-20 Wächter bausteine_waechter* / keine_hartkodierten_nutzertexte / Katalog-Parität: bestehende Tests.
//   - AC-21 Trip/Orte/ein Ort/Anlegen ohne Regression: bestehende SSR-Tests beider Kontexte + Pendant-Wächter.
//   - AC-22 Abnahme-Lauf abnahme-3009-ganzseite.staging.spec.ts + Agent mockup-bildpruefer.
//
// ── VERTRAG für den Developer (von RED festgelegt) ─────────────────────────────────────────────
//   AC-2  TempoKarteInhalt: sichtbarer Feldwert = Wert des <input> (Attribut value) + Einheitstext im selben
//         <label>, zusammen „4,0 km/h“ (DE) / „4.0 km/h“ (EN); die Einheit ist auch am Desktop sichtbar.
//   AC-7  AlarmAbKopf: Segmented in derselben Variante wie das Einzelmetrik-Segment der MetrikZeile
//         (data-variant="kompakt", Mockup `.seg`) — die harten Trennlinien stammen aus der Standard-Variante.
//   AC-9  VorlageKarte: Zurücksetzen-Knopf Btn data-variant="quiet"; keine Regel der Karte gibt ihm Grund/Rahmen.
//   AC-10 EinstellTabelle Handy (≤899 px) mit 4 Stellen (`.et[data-stellen="4"]`):
//         grid-template-columns 14px minmax(0,1fr) 50px 50px 36px 50px.
//   AC-13 SubscriptionHeader h1 (ohne desktop:-Präfix bzw. gescopte Regel): clamp(28px,5vw,38px) über Token.
//   AC-17 KanalTabelle: Regel für `.zt-kopf b` (Überschrift, testid zustellung-kanaele-kopf) am Handy 14px/600.
//   AC-19 Freigabe-/Ausnahme-Einträge nennen im `grund` ihr Issue (#3527 … #3530) und in `spec` die Spec-Stelle.
// ────────────────────────────────────────────────────────────────────────────────────────────────
//
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types \
//     --experimental-test-module-mocks --test src/lib/__tests__/optik_paket_3527.test.ts

import { test, describe, afterEach } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync, existsSync } from 'node:fs';
import path from 'node:path';

// Prüfstände registrieren alle SSR-Hooks (inkl. F8-Startwert-Hook) und liefern echte Seiten/Bausteine.
const T = await import('../components/trip-detail/__tests__/f9Pruefstand.ts');
const C = await import('../components/compare/__tests__/f10Pruefstand.ts');
const { compile } = await import('svelte/compiler');
const { render } = await import('svelte/server');
const { baum, alle, vorfahren, text: baumText } = await import('../components/shared/hub-kopf/__tests__/htmlBaum.ts');
type Knoten = Record<string, any>; // eslint-disable-line @typescript-eslint/no-explicit-any
type J = any; // eslint-disable-line @typescript-eslint/no-explicit-any

const { locale, trFor, trnFor } = T;
afterEach(() => locale.set('de'));

const KOMP = T.KOMP;
const FRONTEND = T.FRONTEND;
const REPO = path.resolve(FRONTEND, '..');
const k = (rel: string) => path.join(KOMP, rel);

const HANDY = 390;
const DESKTOP = 1280;

// ── CSS-Auswertung (echte Compiler-Ausgabe) ─────────────────────────────────────────────────────
type Regel = { bed: string | null; sel: string; decl: Record<string, string> };

function decls(body: string): Record<string, string> {
	const d: Record<string, string> = {};
	for (const teil of body.split(';')) {
		const i = teil.indexOf(':');
		if (i < 0) continue;
		const key = teil.slice(0, i).trim().toLowerCase();
		if (!key) continue;
		d[key] = teil.slice(i + 1).replace(/!important/g, '').trim();
	}
	return d;
}
function parse(css: string, bed: string | null = null): Regel[] {
	const out: Regel[] = [];
	let i = 0;
	while (i < css.length) {
		const open = css.indexOf('{', i);
		if (open < 0) break;
		let prelude = css.slice(i, open);
		prelude = prelude.slice(prelude.lastIndexOf(';') + 1).trim();
		let d = 1;
		let j = open + 1;
		while (j < css.length && d > 0) {
			if (css[j] === '{') d++;
			else if (css[j] === '}') d--;
			j++;
		}
		const body = css.slice(open + 1, j - 1);
		if (prelude.startsWith('@media') || prelude.startsWith('@container')) out.push(...parse(body, prelude));
		else if (prelude.startsWith('@')) out.push(...parse(body, bed)); // @layer/@theme/@supports: transparent
		else out.push({ bed, sel: prelude, decl: decls(body) });
		i = j;
	}
	return out;
}
const cssCache = new Map<string, Regel[]>();
/** Gescopte CSS des Bausteins aus der echten Compiler-Ausgabe. */
function cssVon(datei: string): Regel[] {
	if (!cssCache.has(datei)) {
		const out = compile(readFileSync(datei, 'utf8'), { generate: 'server', filename: datei });
		cssCache.set(datei, parse((out.css?.code ?? '').replace(/\/\*[\s\S]*?\*\//g, '')));
	}
	return cssCache.get(datei)!;
}
/** Teilt an Kommas außerhalb von Klammern. */
function teile(s: string): string[] {
	const out: string[] = [];
	let d = 0;
	let akt = '';
	for (const ch of s) {
		if (ch === '(' || ch === '[') d++;
		if (ch === ')' || ch === ']') d--;
		if (ch === ',' && d === 0) {
			out.push(akt);
			akt = '';
		} else akt += ch;
	}
	out.push(akt);
	return out.map((x) => x.trim()).filter(Boolean);
}
const normSel = (s: string) => s.replace(/:where\(\.svelte-[a-z0-9]+\)/g, '').replace(/\.svelte-[a-z0-9]+/g, '').replace(/"/g, "'").replace(/\s+/g, ' ').trim();
/** Gilt die Bedingung bei dieser Breite? Nur Breitenbedingungen; pointer/Höhe u. ä. gelten nicht. */
function gilt(bed: string | null, breite: number): boolean {
	if (!bed) return true;
	const rumpf = bed.replace(/^@(media|container)\s*/, '');
	return teile(rumpf).some((teil) => {
		const conds = [...teil.matchAll(/\(([^()]*)\)/g)].map((m) => m[1].trim());
		if (conds.length === 0) return false;
		return conds.every((c) => {
			const m = c.match(/^(max|min)-width:\s*([\d.]+)px$/);
			if (!m) return false;
			return m[1] === 'max' ? breite <= Number(m[2]) : breite >= Number(m[2]);
		});
	});
}
/** Wirksame Deklarationen für Selektor-Teile, die `passt` erfüllen, bei `breite` (Quellreihenfolge). */
function wirksam(regeln: Regel[], passt: (teil: string) => boolean, breite: number): Record<string, string> {
	const d: Record<string, string> = {};
	for (const r of regeln) if (gilt(r.bed, breite) && teile(r.sel).map(normSel).some(passt)) Object.assign(d, r.decl);
	return d;
}
const endetMit = (klasse: string) => (teil: string) => new RegExp(`${klasse.replace(/[.[\]]/g, '\\$&')}$`).test(teil);

// ── Design-Tokens aus app.css (:root, hell) ─────────────────────────────────────────────────────
const TOKENS: Record<string, string> = (() => {
	const regeln = parse(readFileSync(path.join(FRONTEND, 'src', 'app.css'), 'utf8').replace(/\/\*[\s\S]*?\*\//g, ''));
	const t: Record<string, string> = {};
	for (const r of regeln) if (r.bed === null && r.sel.trim() === ':root') for (const [k2, v] of Object.entries(r.decl)) if (k2.startsWith('--')) t[k2] = v;
	return t;
})();
/** Wert mit aufgelösten var(--…), normalisiert (klein, ohne Leerzeichen nach Komma). */
function aufl(v: string | undefined): string {
	if (v === undefined) return '';
	let s = v;
	for (let n = 0; n < 12 && /var\(/.test(s); n++) {
		s = s.replace(/var\((--[\w-]+)(?:\s*,\s*([^()]*))?\)/g, (_m, name: string, fb?: string) => TOKENS[name] ?? fb ?? `UNBEKANNT(${name})`);
	}
	return s.toLowerCase().replace(/\s+/g, ' ').replace(/\s*,\s*/g, ',').replace(/\(\s+/g, '(').replace(/\s+\)/g, ')').trim();
}
/** px-Zahl eines aufgelösten Längenwerts (rem = 16 px); sonst NaN. */
function px(v: string | undefined): number {
	const s = aufl(v);
	const m = s.match(/^(-?[\d.]+)(px|rem)$/);
	if (!m) return Number.NaN;
	return m[2] === 'rem' ? Number(m[1]) * 16 : Number(m[1]);
}
const tok = (name: string) => aufl(`var(${name})`);
const MONO = /jetbrains mono|monospace/;

// ── Render-Helfer ───────────────────────────────────────────────────────────────────────────────
const ohneKommentare = (h: string) => h.replace(/<!--[\s\S]*?-->/g, '');
const mitTestid = (b: Knoten, id: string): Knoten[] => alle(b as never, (n: Knoten) => n.attrs?.['data-testid'] === id);
const textVon = (n: Knoten): string => baumText(n as never);
/** Wie der Browser: Tags weg, Leerraum-Folgen zu EINEM Leerzeichen. */
const sichtbar = (h: string) => h.replace(/<[^>]+>/g, '').replace(/\s+/g, ' ').trim();
const tagsMit = (h: string, merkmal: string) => [...h.matchAll(/<[a-z][a-z0-9]*\b[^>]*>/g)].map((m) => m[0]).filter((t) => t.includes(merkmal));
const attr = (tag: string, name: string) => tag.match(new RegExp(`\\s${name}="([^"]*)"`))?.[1] ?? null;

// ════════════════════════════════════════════════════════════════════════════════════════════════
// #3527 Etappen
// ════════════════════════════════════════════════════════════════════════════════════════════════
const TEMPO_KARTE = k('organisms/tempo-karte/TempoKarteInhalt.svelte');
const PANEL = k('edit/EditStagesPanelNew.svelte');
const STAGE_CARD_M = k('mobile/StageCardM.svelte');

describe('#3527 Tempo-Karte (TempoKarteInhalt)', () => {
	const css = () => cssVon(TEMPO_KARTE);
	for (const [name, breite] of [['Desktop', DESKTOP], ['Handy', HANDY]] as const) {
		test(`AC-1: Feld-Label .tempo-label (${name}) Mono 10px, Versal, .08em, ink-3`, () => {
			const d = wirksam(css(), endetMit('.tempo-label'), breite);
			assert.match(aufl(d['font-family']), MONO, `TDD RED: Label nicht Mono (${name}): ${d['font-family']}`);
			assert.equal(px(d['font-size']), 10, `TDD RED: Label-Größe (${name}) ${aufl(d['font-size'])} statt 10px`);
			assert.equal(aufl(d['text-transform']), 'uppercase', `TDD RED: Label nicht Versal (${name})`);
			assert.equal(aufl(d['letter-spacing']).replace(/^0\./, '.'), '.08em', `TDD RED: Buchstabenabstand (${name}) ${aufl(d['letter-spacing'])}`);
			assert.equal(aufl(d.color), tok('--g-ink-3'), `TDD RED: Label-Farbe (${name}) ${aufl(d.color)} statt ink-3`);
		});
	}
	test('AC-1: am Handy sind die Labels sichtbar (kein sr-only-Muster: 1×1 px, clip-path, absolute)', () => {
		const d = wirksam(css(), endetMit('.tempo-label'), HANDY);
		assert.notEqual(aufl(d.position), 'absolute', 'TDD RED: Label am Handy position:absolute (sr-only)');
		assert.ok(!/inset\(50%\)/.test(aufl(d['clip-path'])), 'TDD RED: Label am Handy weggeschnitten (clip-path inset(50%))');
		assert.notEqual(px(d.width), 1, 'TDD RED: Label am Handy 1 px breit (sr-only)');
		assert.notEqual(aufl(d.display), 'none');
	});
	test('AC-2: Eingabefeld .tempo-zahl 36px hoch, 96px breit, Mono 14px, Grund paper, Rahmen rule, Radius 4', () => {
		const d = wirksam(css(), endetMit('.tempo-zahl'), DESKTOP);
		assert.equal(px(d.height), 36, `TDD RED: Feldhöhe ${aufl(d.height)} statt 36px`);
		assert.equal(px(d.width), 96, `TDD RED: Feldbreite ${aufl(d.width)} statt 96px`);
		assert.equal(px(d['font-size']), 14, `TDD RED: Feldschrift ${aufl(d['font-size'])} statt 14px`);
		assert.match(aufl(d['font-family']), MONO, `TDD RED: Feld nicht Mono: ${d['font-family']} / font: ${d.font}`);
		assert.equal(aufl(d.background ?? d['background-color']), tok('--g-paper'), `TDD RED: Feldgrund ${aufl(d.background)} statt --g-paper`);
		assert.ok(aufl(d.border).includes(tok('--g-rule')), `Rahmen nicht rule: ${aufl(d.border)}`);
		assert.equal(px(d['border-radius']), 4, `Radius ${aufl(d['border-radius'])} statt 4px`);
	});
	for (const [lang, soll] of [['de', '4,0 km/h'], ['en', '4.0 km/h']] as const) {
		test(`AC-2: Grundtempo erscheint als „${soll}“ (${lang.toUpperCase()})`, async () => {
			locale.set(lang);
			const K = await T.komp(TEMPO_KARTE);
			const b = baum(ohneKommentare(render(K as never, { props: { tempo: { fortbewegung: 'fuss', grundtempo_kmh: 4 } } } as never).body));
			const feld = mitTestid(b, 'tempo-grundtempo');
			assert.equal(feld.length, 1, 'Messaufbau: genau ein Grundtempo-Feld');
			const wert = feld[0].attrs.value ?? '';
			const label = vorfahren(feld[0] as never).find((v: Knoten) => v.tag === 'label');
			assert.ok(label, 'Messaufbau: Feld liegt in einem <label>');
			const einheit = alle(label as never, (n: Knoten) => /\btempo-einheit\b/.test(n.attrs?.class ?? '')).map(textVon).join('').trim();
			assert.equal(`${wert} ${einheit}`.trim(), soll, `TDD RED: Feldwert „${wert}“ + Einheit „${einheit}“ statt „${soll}“`);
		});
	}
	test('AC-2: Einheit „km/h“ auch am Desktop sichtbar', () => {
		const d = wirksam(css(), endetMit('.tempo-einheit'), DESKTOP);
		assert.notEqual(aufl(d.display), 'none', 'TDD RED: Einheit am Desktop display:none (Mockup „4,0 km/h“ im Feld)');
	});
	test('AC-3: Hinweis am Handy sichtbar, 12,5px, Farbe muted (ink-3)', () => {
		const d = wirksam(css(), endetMit('.tempo-hinweis'), HANDY);
		assert.notEqual(aufl(d.display), 'none', 'TDD RED: Hinweis am Handy ausgeblendet');
		assert.equal(px(d['font-size']), 12.5, `Hinweis ${aufl(d['font-size'])} statt 12.5px`);
		assert.equal(aufl(d.color), tok('--g-ink-3'), `TDD RED: Hinweisfarbe ${aufl(d.color)} statt muted (ink-3)`);
	});
	test('AC-3: Hinweis wird gerendert (Karte ohne nurGrundtempo)', async () => {
		const K = await T.komp(TEMPO_KARTE);
		const h = ohneKommentare(render(K as never, { props: { tempo: { fortbewegung: 'fuss', grundtempo_kmh: 4 } } } as never).body);
		assert.ok(sichtbar(h).includes(trFor('de', 'trip.tempo.hinweis')), 'Hinweistext fehlt im Render');
	});
});

describe('#3527 Knopf „Tempo ändern“ (EditStagesPanelNew, Desktop-Liste)', () => {
	test('AC-4: .etappen-tempo-knopf ohne Rahmen, transparent, 12px, ink-2, Touch-Ziel ≥ 44px', () => {
		const d = wirksam(cssVon(PANEL), endetMit('.etappen-tempo-knopf'), DESKTOP);
		const rahmen = aufl(d.border ?? d['border-width'] ?? '');
		assert.ok(rahmen === '' || /^(none|0|0px)\b/.test(rahmen) || rahmen.includes('transparent'), `TDD RED: Knopf mit Rahmen: ${rahmen}`);
		const grund = aufl(d.background ?? d['background-color'] ?? 'transparent');
		assert.ok(/^(transparent|none)$/.test(grund), `TDD RED: Knopfgrund ${grund} statt transparent`);
		assert.equal(px(d['font-size']), 12, `TDD RED: Knopfschrift ${aufl(d['font-size'])} statt 12px`);
		assert.equal(aufl(d.color), tok('--g-ink-2'), `TDD RED: Knopffarbe ${aufl(d.color)} statt ink-2`);
		assert.ok(px(d['min-height']) >= 44, `Touch-Ziel ${aufl(d['min-height'])} < 44px`);
	});
});

// Stage 7,8 km (vermessen), Aufstieg 300 + 220 = 520 m, 3 Wegpunkte.
const STAGE_78 = {
	id: 's1', name: 'Tag 1', date: '2026-08-01',
	waypoints: [
		{ id: 'a', name: 'A', lat: 47.0, lon: 11.0, elevation_m: 100, distance_from_start_km: 0 },
		{ id: 'b', name: 'B', lat: 47.02, lon: 11.0, elevation_m: 400, distance_from_start_km: 3 },
		{ id: 'c', name: 'C', lat: 47.05, lon: 11.0, elevation_m: 620, distance_from_start_km: 7.8 }
	]
};
describe('#3527 Handy-Etappenkarte (StageCardM)', () => {
	for (const [lang, soll] of [['de', '7,8 km · ↑520 m'], ['en', '7.8 km · ↑520 m']] as const) {
		test(`AC-5: Kennzahlen „${soll}“ (${lang.toUpperCase()})`, async () => {
			locale.set(lang);
			const K = await T.komp(STAGE_CARD_M);
			const h = ohneKommentare(render(K as never, { props: { stage: structuredClone(STAGE_78), index: 0 } } as never).body);
			assert.ok(sichtbar(h).includes(soll), `TDD RED: Karte zeigt nicht „${soll}“: ${sichtbar(h).slice(0, 200)}`);
		});
	}
});

describe('#3527 Freigabe F5: Handy-Zweig und Anlegen-Editor bleiben', () => {
	test('AC-6: Handy-Etappen — Einzelkarten, Ziehgriff, „+ Etappe“, Desktop-Hinweis, Eyebrow vorhanden', () => {
		const b = baum(T.etappenEditorRendern('mobil'));
		assert.ok(mitTestid(b, 'stage-cardm-row').length >= 1, 'Einzelkarten fehlen');
		assert.ok(mitTestid(b, 'drag-handle').length >= 1, 'Ziehgriff fehlt');
		assert.equal(mitTestid(b, 'mobile-add-stage').length, 1, '„+ Etappe“ fehlt');
		assert.equal(mitTestid(b, 'desktop-hint').length, 1, 'Desktop-Hinweis fehlt');
		assert.ok(alle(b as never, (n: Knoten) => /\bmobile-list-eyebrow\b/.test(n.attrs?.class ?? '')).length === 1, 'Eyebrow fehlt');
	});
	test('AC-6: Anlegen-Editor bricht nicht — Tempo-Karte (Route, Desktop) und eingebetteter Etappen-Editor (Desktop und Handy)', () => {
		const route = T.anlegenRendern({ tab: 'route', mobil: false, name: 'GR20 Nord 2026', startDate: '2026-07-01' });
		assert.ok(route.includes('data-testid="tempo-karte"'), 'Anlegen (Route, Desktop) ohne Tempo-Karte');
		for (const mobil of [false, true]) {
			const h = T.anlegenRendern({ tab: 'etappen', mobil, name: 'GR20 Nord 2026', startDate: '2026-07-01', stageNames: ['Calenzana'] });
			assert.ok(sichtbar(h).includes('Calenzana') || h.includes('Calenzana'), `Anlegen Etappen (${mobil ? 'Handy' : 'Desktop'}) ohne Etappe`);
		}
	});
});

// ════════════════════════════════════════════════════════════════════════════════════════════════
// #3528 Wetter
// ════════════════════════════════════════════════════════════════════════════════════════════════
const WT = k('organisms/wetter-tab');
const noop = () => {};

describe('#3528 AlarmAbKopf als ruhige Box', () => {
	test('AC-7: „Alarm ab für alle“ nutzt dieselbe Segment-Variante wie das Einzelmetrik-Segment (kompakt)', async () => {
		const K = await T.komp(path.join(WT, 'AlarmAbKopf.svelte'));
		const h = ohneKommentare(render(K as never, { props: { zaehler: { art: 'zaehler', schluessel: 'wetter.alarm_ab.zaehler', werte: { n: 2, gesamt: 3, anzahl: 2 } }, onAlle: noop } } as never).body);
		const seg = tagsMit(h, 'data-slot="segmented"');
		assert.equal(seg.length, 1, `Messaufbau: genau ein Segmented, gefunden ${seg.length}`);
		const metrik = readFileSync(path.join(WT, 'MetrikZeile.svelte'), 'utf8'); // doc-compliance-test: Bezugswert der Einzelmetrik
		assert.match(metrik, /<Segmented variant="kompakt"/, 'Bezug: Einzelmetrik-Segment ist kompakt');
		assert.equal(attr(seg[0], 'data-variant'), 'kompakt', 'TDD RED: AlarmAbKopf-Segmented in Standard-Variante (harte Trennlinien border-right zwischen den Optionen)');
	});
	test('AC-7: AlarmAbKopf setzt keine eigenen Trennlinien zwischen den Segmenten', () => {
		for (const r of cssVon(path.join(WT, 'AlarmAbKopf.svelte'))) {
			if (!/segmented-item/.test(r.sel)) continue;
			for (const p of ['border-left', 'border-right', 'border']) {
				const v = aufl(r.decl[p]);
				assert.ok(!v || /^(none|0|0px)/.test(v), `Trennlinie ${p}: ${v} in ${r.sel}`);
			}
		}
	});
});

describe('#3528 „Nicht im Briefing“', () => {
	test('AC-8: .wt-mehr auf Kartenhintergrund (nicht getönt), Chip-Zeilenabstand enger als 18px', () => {
		const regeln = cssVon(path.join(WT, 'NichtImBriefing.svelte'));
		for (const breite of [DESKTOP, HANDY]) {
			const d = wirksam(regeln, endetMit('.wt-mehr'), breite);
			const grund = aufl(d.background ?? d['background-color'] ?? 'transparent');
			assert.ok(grund === 'transparent' || grund === tok('--g-card'), `TDD RED: Hintergrund ${grund} statt Karte (getönt card-alt = ${tok('--g-card-alt')})`);
			assert.ok(px(d['row-gap'] ?? d.gap?.split(' ')[0]) < 18, `TDD RED: Zeilenabstand ${aufl(d['row-gap'])} nicht enger als 18px`);
		}
	});
});

describe('#3528 Vorlagenkarte „Auf ‚…‘ zurücksetzen“', () => {
	async function karte(lang: 'de' | 'en'): Promise<string> {
		locale.set(lang);
		const K = await T.komp(path.join(WT, 'VorlageKarte.svelte'));
		return ohneKommentare(render(K as never, { props: {
			context: 'route', vorlageId: 'wandern', liste: [{ id: 'wandern', label: 'Wandern', anzahl: 1, stichworte: ['wind'] }], eigene: [], abweichungen: 2,
			metrikName: (id: string) => id, aboAmpel: {}, onUebernehmen: noop, onEigene: noop, onZuruecksetzen: noop, onGespeichert: noop
		} } as never).body);
	}
	test('AC-9: Zurücksetzen ist ein leiser Textknopf (Btn quiet), Text unverändert aus dem Katalog', async () => {
		const h = await karte('de');
		const knopf = tagsMit(h, 'data-testid="wetter-vorlage-zuruecksetzen"');
		assert.equal(knopf.length, 1, 'Messaufbau: Zurücksetzen-Knopf bei Abweichung');
		assert.equal(attr(knopf[0], 'data-variant'), 'quiet', `TDD RED: Zurücksetzen-Knopf Variante ${attr(knopf[0], 'data-variant')} statt quiet (gleichrangiger Rahmenknopf)`);
		assert.ok(sichtbar(h).includes(trFor('de', 'wetter.vorlage.zuruecksetzen', { vorlage: 'Wandern' })), 'Text nicht aus dem Katalog');
		const haupt = tagsMit(h, 'data-testid="wetter-vorlage-als-eigene"');
		assert.notEqual(attr(haupt[0], 'data-variant'), 'quiet', 'Hauptknopf darf nicht ebenfalls leise sein');
	});
	test('AC-9: keine Regel der Karte gibt dem leisen Knopf Grund oder Rahmen (Container-Regel nur für Nicht-quiet)', async () => {
		const b = baum(await karte('de'));
		const knopf = mitTestid(b, 'wetter-vorlage-zuruecksetzen')[0];
		const klassen = vorfahren(knopf as never).flatMap((v: Knoten) => (v.attrs?.class ?? '').split(/\s+/)).filter((c: string) => c && !c.startsWith('svelte-'));
		for (const r of cssVon(path.join(WT, 'VorlageKarte.svelte'))) {
			for (const teil of teile(r.sel).map(normSel)) {
				if (!/\[data-slot='btn'\]/.test(teil)) continue;
				if (!klassen.some((c: string) => teil.includes(`.${c} `) || teil.startsWith(`.${c}[`))) continue;
				if (/data-variant='(ghost|primary|accent|outline)'|:not\(\[data-variant='quiet'\]\)|:hover/.test(teil)) continue;
				const grund = aufl(r.decl.background ?? r.decl['background-color']);
				assert.ok(!grund || grund === 'transparent', `TDD RED: Regel „${teil}“ setzt Grund ${grund} auch für den leisen Knopf`);
				const rahmen = aufl(r.decl.border);
				assert.ok(!rahmen || /^(none|0)/.test(rahmen), `TDD RED: Regel „${teil}“ setzt Rahmen ${rahmen}`);
			}
		}
	});
});

const EINSTELL = k('molecules/EinstellTabelle.svelte');
describe('#3528 „Was steht wo“ (EinstellTabelle)', () => {
	const regeln = () => cssVon(EINSTELL);
	for (const [name, breite] of [['Desktop', DESKTOP], ['Handy', HANDY]] as const) {
		test(`AC-10: Metrikname .et-name wird nicht mitten im Wort getrennt (${name}: hyphens ≠ auto)`, () => {
			const d = wirksam(regeln(), endetMit('.et-name'), breite);
			assert.notEqual(aufl(d.hyphens), 'auto', `TDD RED: .et-name hyphens:auto (${name})`);
		});
	}
	test('AC-10: Handy (4 Stellen) Spalten 14px minmax(0,1fr) 50px 50px 36px 50px', () => {
		const passt = (teil: string) => /\.et-raster$/.test(teil) && (!/data-stellen/.test(teil) || /data-stellen='4'/.test(teil));
		const d = wirksam(regeln(), passt, HANDY);
		assert.equal(aufl(d['grid-template-columns']), '14px minmax(0,1fr) 50px 50px 36px 50px', `TDD RED: Handy-Raster ${aufl(d['grid-template-columns'])}`);
	});
	test('AC-10: Handy Kopf 9,5px, Kennzahl (Metrikname) 13,5px, Beispiel ausgeblendet', () => {
		assert.equal(px(wirksam(regeln(), endetMit('.et-kopf'), HANDY)['font-size']), 9.5, 'TDD RED: Kopf am Handy nicht 9.5px');
		assert.equal(px(wirksam(regeln(), endetMit('.et-name'), HANDY)['font-size']), 13.5, 'TDD RED: Metrikname am Handy nicht 13.5px');
		assert.equal(aufl(wirksam(regeln(), endetMit('.et-beispiel'), HANDY).display), 'none', 'Beispiel am Handy sichtbar');
	});
	test('AC-10: Desktop-Raster 22px | minmax(130px,.9fr) | 3×minmax(150px,1fr) | 118px', async () => {
		const K = await T.komp(EINSTELL);
		const stelle = (id: string, schmal = false) => ({ id, titel: id, schmal, zellenName: (m: string) => `${m} ${id}` });
		const h = ohneKommentare(render(K as never, { props: {
			metrikTitel: 'Metrik', stellen: [stelle('email'), stelle('telegram'), stelle('sms'), stelle('outlook', true)],
			metriken: [{ id: 'wind', name: 'Wind', zellen: { email: { zustand: 'on' }, telegram: { zustand: 'on' }, sms: { zustand: 'on' }, outlook: { zustand: 'off' } } }]
		} } as never).body);
		const kopf = tagsMit(h, 'data-slot="et-kopf"')[0];
		const stil = (attr(kopf, 'style') ?? '').match(/grid-template-columns:\s*([^;]+)/)?.[1];
		assert.equal(aufl(stil), '22px minmax(130px,0.9fr) minmax(150px,1fr) minmax(150px,1fr) minmax(150px,1fr) 118px');
	});
});

const METRIK_ZEILE = path.join(WT, 'MetrikZeile.svelte');
describe('#3528 Metrikzeilen am Handy', () => {
	test('AC-11: Zeile padding 12px oben/unten, Name 14,5px/600, Zweitzeile 12px', () => {
		const r = cssVon(METRIK_ZEILE);
		const zeile = wirksam(r, endetMit('.wt-zeile'), HANDY);
		assert.equal(px(aufl(zeile.padding).split(' ')[0]), 12, `Zeilen-Innenabstand oben ${aufl(zeile.padding)}`);
		const name = wirksam(r, (t) => /\.wt-name b$/.test(t), HANDY);
		assert.equal(px(name['font-size']), 14.5, `TDD RED: Metrikname am Handy ${aufl(name['font-size'])} statt 14.5px`);
		assert.equal(aufl(name['font-weight']), '600', `TDD RED: Metrikname Gewicht ${aufl(name['font-weight'])} statt 600`);
		assert.equal(px(wirksam(r, (t) => /\.wt-name small$/.test(t), HANDY)['font-size']), 12);
	});
});

describe('#3528 Sonnenstunden-Ampel (Datenprüfung)', () => {
	// AC-12 Kern: mit den Vorlagen-Grenzen (unten None, 1, 3) ist das linke Feld orange, nicht rot.
	// Live-Nachweis der gerenderten Farbe auf Staging: Abnahme-Lauf (AC-22).
	test('AC-12: leisteVon(unten red=None, orange=1, yellow=3) beginnt mit orange vor gelb', async () => {
		const { leisteVon } = await import('../components/shared/wetter-tab/ampelLeiste.ts');
		const l = leisteVon({ lower: { red: null, orange: 1, yellow: 3 }, upper: null } as J);
		assert.deepEqual(l.segmente.slice(0, 3).map((s: J) => s.farbe), ['orange', 'yellow', 'green']);
	});
});

// ════════════════════════════════════════════════════════════════════════════════════════════════
// #3529 Hub-Kopf, Übersicht, Zustellung
// ════════════════════════════════════════════════════════════════════════════════════════════════
const HEADER = k('shared/subscription-header/SubscriptionHeader.svelte');
describe('#3529 Titel am Handy (SubscriptionHeader)', () => {
	test('AC-13: h1 am Handy clamp(28px,5vw,38px) über Token (mindestens 28px)', async () => {
		const K = await T.komp(HEADER);
		const h = ohneKommentare(render(K as never, { props: { kind: 'trip', name: 'GR20 Nord', region: 'Korsika', testidPrefix: 'trip-hub', titleTestid: 'trip-detail-h1', onSaveField: async () => {} } } as never).body);
		const h1 = [...h.matchAll(/<h1\b[^>]*>/g)].map((m) => m[0]);
		assert.equal(h1.length, 1, 'Messaufbau: genau eine h1');
		const klassen = (attr(h1[0], 'class') ?? '').split(/\s+/);
		// Weg 1: Tailwind-Klasse ohne Breakpoint-Präfix; Weg 2: gescopte Regel für h1 im Baustein.
		const tw = klassen.filter((c) => /^text-\[/.test(c)).map((c) => c.replace(/^text-\[(length:)?/, '').replace(/\]$/, '').replace(/_/g, ' '));
		const scoped = wirksam(cssVon(HEADER), (t) => /(^|\s|>)h1$/.test(t), HANDY)['font-size'];
		const werte = [...tw.map(aufl), aufl(scoped)].filter(Boolean);
		assert.ok(werte.includes('clamp(28px,5vw,38px)'), `TDD RED: Handy-Titelgröße ${werte.join(' | ')} statt clamp(28px,5vw,38px)`);
		const mitToken = tw.some((c) => /var\(--/.test(c)) || /var\(--/.test(scoped ?? '');
		assert.ok(mitToken, 'Titelgröße nicht über ein Token');
	});
});

const HUB_KOPF = k('shared/hub-kopf/HubKopf.svelte');
describe('#3529 Brotkrume am Handy (HubKopf)', () => {
	test('AC-14: .breadcrumb-path einzeilig (nowrap, Ellipsis), Mono 11px, .06em', () => {
		const d = wirksam(cssVon(HUB_KOPF), endetMit('.breadcrumb-path'), HANDY);
		assert.equal(aufl(d['white-space']), 'nowrap', `TDD RED: Brotkrume bricht um (white-space ${aufl(d['white-space']) || '–'})`);
		assert.equal(aufl(d['text-overflow']), 'ellipsis', 'TDD RED: Brotkrume ohne Ellipsis');
		assert.ok(/^(hidden|clip)$/.test(aufl(d.overflow ?? d['overflow-x'])), 'TDD RED: Brotkrume ohne overflow:hidden (Ellipsis greift nicht)');
		assert.match(aufl(d['font-family']), MONO);
		assert.equal(px(d['font-size']), 11);
		assert.equal(aufl(d['letter-spacing']).replace(/^0\./, '.'), '.06em');
	});
});

describe('#3529 „Kandidat“ (Orte-Übersicht)', () => {
	test('AC-15: Katalog vergleich.hub.kandidaten — DE „1 Kandidat“/„3 Kandidaten“, EN „1 candidate“/„3 candidates“', () => {
		assert.equal(trnFor('de', 'vergleich.hub.kandidaten', 1), '1 Kandidat', 'TDD RED: DE Einzahl falsch');
		assert.equal(trnFor('de', 'vergleich.hub.kandidaten', 3), '3 Kandidaten');
		assert.equal(trnFor('en', 'vergleich.hub.kandidaten', 1), '1 candidate');
		assert.equal(trnFor('en', 'vergleich.hub.kandidaten', 3), '3 candidates');
		const de = JSON.parse(readFileSync(path.join(FRONTEND, 'src/lib/i18n/messages/de/vergleich.json'), 'utf8'));
		const en = JSON.parse(readFileSync(path.join(FRONTEND, 'src/lib/i18n/messages/en/vergleich.json'), 'utf8'));
		assert.deepEqual(Object.keys(de).sort(), Object.keys(en).sort(), 'Katalog vergleich DE/EN nicht schlüsselgleich');
	});
	test('AC-15: Übersicht eines Vergleichs mit genau einem Ort zeigt „1 Kandidat“', async () => {
		locale.set('de');
		const CT = await T.komp(k('compare/CompareTabs.svelte'));
		const h = T.html(CT, { preset: C.vergleichAktiv({ location_ids: [C.ORTE[0].id] }), locations: C.ORTE, initialTab: 'uebersicht' });
		const s = sichtbar(h);
		assert.ok(/\b1 Kandidat\b(?!en)/.test(s), `TDD RED: Übersicht zeigt nicht „1 Kandidat“ (${s.match(/1 Kandidat\w*/)?.[0] ?? 'nichts'})`);
	});
});

const HISTORIE = k('shared/BriefingHistory.svelte');
describe('#3529 Briefing-Verlauf „Morgen · von Hand“', () => {
	for (const [lang, soll] of [['de', 'Morgen · von Hand'], ['en', 'Morning · sent manually']] as const) {
		test(`AC-16: Zeile lautet „${soll}“ mit Leerzeichen vor und nach dem Mittelpunkt (${lang.toUpperCase()})`, async () => {
			locale.set(lang);
			const K = await T.komp(HISTORIE);
			const h = ohneKommentare(render(K as never, { props: { id: 'x', kind: 'route', entries: [{ kind: 'morning', sent_at: '2026-11-27T05:00:00Z', channels: ['email'], on_demand: true }] } } as never).body);
			const slot = h.match(/<span class="bh-slot[^"]*">([\s\S]*?)<\/span>\s*<time/)?.[1];
			assert.ok(slot !== undefined, 'Messaufbau: Zelle bh-slot nicht gefunden');
			assert.equal(sichtbar(slot), soll, `TDD RED: Verlauf zeigt „${sichtbar(slot)}“`);
		});
	}
});

const KANAL_TABELLE = k('organisms/zustellung-tab/KanalTabelle.svelte');
describe('#3529 Zustellung-Überschrift am Handy (KanalTabelle)', () => {
	// AC-17 „eine Zeile bei 390 px“ misst der Staging-Ganzseitenlauf (Playwright-Höhe); hier die Schriftregel.
	test('AC-17: Überschrift .zt-kopf b am Handy 14px, Gewicht 600', () => {
		const d = wirksam(cssVon(KANAL_TABELLE), (t) => /\.zt-kopf\s*>?\s*b$/.test(t) || /\[data-testid='zustellung-kanaele-kopf'\]$/.test(t), HANDY);
		assert.equal(px(d['font-size']), 14, `TDD RED: Überschrift am Handy ${aufl(d['font-size']) || 'geerbt (größer)'} statt 14px`);
		assert.equal(aufl(d['font-weight']), '600', `TDD RED: Überschrift Gewicht ${aufl(d['font-weight']) || 'geerbt'} statt 600`);
	});
});

// ════════════════════════════════════════════════════════════════════════════════════════════════
// #3530 Orte — Freigabe Ziehgriff
// ════════════════════════════════════════════════════════════════════════════════════════════════
describe('#3530 Ziehgriff der Orte-Liste (Freigabe feat_3007 AC-8)', () => {
	test('AC-18: Griff textlos, mit aria-label, fokussierbar (Tastatur-Sortieren)', () => {
		const b = baum(C.hubOrteRendern());
		const zeilen = mitTestid(b, 'hub-orte-row');
		assert.ok(zeilen.length >= 2, `Messaufbau: Orte-Zeilen ${zeilen.length}`);
		for (const z of zeilen) {
			const griff = alle(z as never, (n: Knoten) => n.attrs?.['data-testid'] === 'drag-handle');
			assert.equal(griff.length, 1, 'je Zeile genau ein Ziehgriff');
			assert.ok((griff[0].attrs['aria-label'] ?? '').trim().length > 0, 'Griff ohne aria-label');
			assert.equal(griff[0].attrs.tabindex, '0', 'Griff nicht fokussierbar');
			assert.equal(textVon(griff[0]).trim(), '', 'Griff mit sichtbarem Text');
		}
	});
});

// ════════════════════════════════════════════════════════════════════════════════════════════════
// AC-19 Freigaben mit Spec-Stelle (Datentest)
// ════════════════════════════════════════════════════════════════════════════════════════════════
describe('AC-19: Freigabe-Einträge des Pakets mit grund und existierender Spec', () => {
	const KONTEXT = path.join(REPO, 'docs/context/einstellungen_neu');
	const freigaben = (JSON.parse(readFileSync(path.join(KONTEXT, 'elementliste_freigaben.json'), 'utf8')).freigaben ?? []) as J[];
	const ausnahmen = (JSON.parse(readFileSync(path.join(KONTEXT, 'elementliste_besitzer.json'), 'utf8')).ausnahmen ?? []) as J[];
	const eintraege = [...freigaben, ...ausnahmen].filter((e) => /#35(27|28|29|30)\b/.test(String(e.grund ?? '')));
	const FAELLE: Array<[string, (e: J) => boolean]> = [
		['Handy-Etappenkarten (F5)', (e) => String(e.spec).includes('mobile_stages_tab_listen_only.md')],
		['Ziehgriff Orte (feat_3007 AC-8)', (e) => String(e.spec).includes('feat_3007_etappen_orte_listen.md') && /AC-8\b/.test(String(e.spec))],
		['Gelb-Token Kontrast (feat_2913_s3_bausteine AC-11)', (e) => String(e.spec).includes('feat_2913_s3_bausteine.md') && /AC-11\b/.test(String(e.spec))],
		['Ampel-Teilung (feat_2794 §4)', (e) => String(e.spec).includes('feat_2794_s3a_teil3_wetter.md') && /§\s?4/.test(String(e.spec))],
		['Dringlichkeit „–“ (feat_2795 AC-17)', (e) => String(e.spec).includes('feat_2795_s3b_teil1_zustellung.md') && /AC-17\b/.test(String(e.spec))],
		['Region-Oberzeile (fix_3438 Punkt 2c)', (e) => String(e.spec).includes('fix_3438_wetter_ganzseite.md') && /2c/.test(String(e.spec))],
		['Stift-Symbol', (e) => /Stift/.test(String(e.grund))]
	];
	for (const [name, passt] of FAELLE) {
		test(`AC-19: ${name} — Eintrag mit grund (#3527–#3530) und spec, Spec-Datei existiert`, () => {
			const treffer = eintraege.filter(passt);
			assert.ok(treffer.length >= 1, `TDD RED: kein Freigabe-/Ausnahme-Eintrag für „${name}“ mit Issue #3527–#3530 im grund`);
			for (const e of treffer) {
				assert.ok(String(e.grund ?? '').trim().length >= 20, `${name}: grund zu kurz`);
				const datei = String(e.spec ?? '').trim().split(/\s+/)[0];
				assert.match(datei, /^docs\/(specs|adr)\/.+\.md$/, `${name}: spec ohne Dateipfad: ${e.spec}`);
				assert.ok(existsSync(path.join(REPO, datei)), `${name}: Spec-Datei fehlt: ${datei}`);
			}
		});
	}
});
