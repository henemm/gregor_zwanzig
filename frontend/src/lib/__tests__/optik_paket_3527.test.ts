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

describe('#3527 AC-3 Handy: Fortbewegung und Grundtempo nebeneinander (Adversary F002)', () => {
	const css = () => cssVon(TEMPO_KARTE);
	test('AC-3: Karte am Handy als Raster mit zwei Spalten (Felder in EINER Zeile, bricht nicht um)', () => {
		const d = wirksam(css(), endetMit('.tempo-karte'), HANDY);
		assert.equal(aufl(d.display), 'grid', `Handy-Karte display ${aufl(d.display)} statt grid (gestapelt/umbrechend)`);
		assert.equal(aufl(d['grid-template-columns']), 'auto auto', `Handy-Spalten ${aufl(d['grid-template-columns'])} statt „auto auto“`);
		assert.notEqual(aufl(d['flex-direction']), 'column', 'Handy-Karte gestapelt (flex-direction: column)');
	});
	test('AC-3: Hinweis und „Trip-Tempo verwenden“ am Handy in eigener Zeile darunter (volle Breite)', () => {
		for (const kl of ['.tempo-hinweis', '.tempo-trip-verwenden']) {
			const d = wirksam(css(), endetMit(kl), HANDY);
			assert.equal(aufl(d['grid-column']), '1 / -1', `${kl} am Handy grid-column ${aufl(d['grid-column'])} statt 1 / -1`);
		}
	});
	test('AC-3: Beschriftungen über dem Feld (Feld-Spalte column), Segmente und Label brechen nicht um', () => {
		assert.equal(aufl(wirksam(css(), endetMit('.tempo-feld'), HANDY)['flex-direction']), 'column', 'Label nicht über dem Feld');
		// #4197: die Auswahl liegt in FortbewegungWahl (auch vom Ortsvergleich benutzt).
		assert.equal(aufl(wirksam(cssVon(k('organisms/tempo-karte/FortbewegungWahl.svelte')), (t) => /\.tempo-feld \[data-slot='segmented'\]$/.test(t), HANDY)['flex-wrap']), 'nowrap', 'Segmente brechen um');
		assert.equal(aufl(wirksam(css(), endetMit('.tempo-label'), HANDY)['white-space']), 'nowrap', 'Label bricht um');
	});
	test('AC-3: Grundtempo-Feld am Handy Touch-Ziel ≥ 44px, 16px Schrift (kein iOS-Zoom)', () => {
		const d = wirksam(css(), endetMit('.tempo-zahl'), HANDY);
		assert.ok(px(d.height) >= 44, `Feldhöhe am Handy ${aufl(d.height)} < 44px`);
		assert.equal(px(d['font-size']), 16, `Feldschrift am Handy ${aufl(d['font-size'])} statt 16px`);
	});
	test('AC-3: Desktop bleibt umbrechendes Flex (Mockup `.card.pad` flex-wrap)', () => {
		const d = wirksam(css(), endetMit('.tempo-karte'), DESKTOP);
		assert.equal(aufl(d.display), 'flex');
		assert.equal(aufl(d['flex-wrap']), 'wrap');
	});
});

// AC-2a (Adversary F001/F005): strikte Eingabe. Kein DOM im Repo (kein jsdom): geprüft werden die reine
// Parse-Funktion, der change/blur-Handler an einem Feld-Objekt mit `value` (wie e.currentTarget) und per
// Svelte-AST, dass das gerenderte Feld genau diesen Handler an change UND blur bindet.
const GE = await import('../components/organisms/tempo-karte/grundtempoEingabe.ts');
describe('#3527 AC-2a Tempo-Eingabe (grundtempoEingabe)', () => {
	test('AC-2a: Komma und Punkt werden übernommen, auf 0,1 gerundet', () => {
		for (const [roh, soll] of [['4,5', 4.5], ['4.5', 4.5], [' 4,5 ', 4.5], ['4', 4], ['4,56', 4.6], ['4,55', 4.6], ['0,5', 0.5], ['60', 60], ['12.04', 12]] as const) {
			assert.equal(GE.parseGrundtempo(roh), soll, `„${roh}“ → ${GE.parseGrundtempo(roh)} statt ${soll}`);
		}
	});
	test('AC-2a: ungültige Eingaben werden abgelehnt (abc, leer, 1e1, 0x1, negativ, außerhalb des Bereichs)', () => {
		for (const roh of ['abc', '', '   ', '1e1', '0x1', '-1', '-4,5', '+4', '0', '0,4', '61', '60,1', '4,5,5', '4.', ',5', '4 5', 'Infinity', 'NaN']) {
			assert.equal(GE.parseGrundtempo(roh), null, `„${roh}“ wurde als ${GE.parseGrundtempo(roh)} übernommen`);
		}
	});
	for (const [lang, eingabe, anzeige] of [['de', '4,5', '4,5'], ['de', '4.5', '4,5'], ['en', '4.5', '4.5'], ['en', '4,5', '4.5'], ['de', '4,55', '4,6'], ['en', '4.55', '4.6']] as const) {
		test(`AC-2a: change „${eingabe}“ (${lang.toUpperCase()}) übernimmt den Wert und zeigt „${anzeige}“ = gespeicherter Wert`, () => {
			const feld = { value: eingabe };
			const gemeldet: unknown[] = [];
			GE.grundtempoEingabe(feld, { fortbewegung: 'fuss', grundtempo_kmh: 4 }, lang, (t: unknown) => gemeldet.push(t));
			assert.equal(gemeldet.length, 1, 'onchange nicht genau einmal');
			const neu = gemeldet[0] as { fortbewegung: string; grundtempo_kmh: number };
			assert.deepEqual(neu, { fortbewegung: 'fuss', grundtempo_kmh: Number(anzeige.replace(',', '.')) });
			assert.equal(feld.value, anzeige, `Feld zeigt „${feld.value}“ statt „${anzeige}“`);
			assert.equal(GE.formatGrundtempo(neu.grundtempo_kmh, lang), feld.value, 'Anzeige ≠ gespeicherter Wert');
		});
	}
	for (const lang of ['de', 'en'] as const) {
		test(`AC-2a: ungültige Eingabe (${lang.toUpperCase()}) wird nicht übernommen, Feld zeigt wieder den gültigen Wert`, () => {
			const gueltig = lang === 'de' ? '4,0' : '4.0';
			for (const roh of ['abc', '', '1e1', '0x1', '-1', '0', '61']) {
				const feld = { value: roh };
				let aufrufe = 0;
				GE.grundtempoEingabe(feld, { fortbewegung: 'fuss', grundtempo_kmh: 4 }, lang, () => aufrufe++);
				assert.equal(aufrufe, 0, `„${roh}“ wurde übernommen`);
				assert.equal(feld.value, gueltig, `nach „${roh}“ zeigt das Feld „${feld.value}“ statt „${gueltig}“`);
			}
		});
	}
	// Adversary F-R2-01: Gleichheitsschutz — ein unveränderter Wert meldet nichts, ein geänderter genau einmal.
	for (const [lang, gleich, gleichAnders, anders] of [['de', '4,0', '4', '4,1'], ['en', '4.0', '4,0', '4.1']] as const) {
		test(`AC-2a: unveränderter Wert „${gleich}“/„${gleichAnders}“ (${lang.toUpperCase()}) löst kein onchange aus, „${anders}“ genau eines`, () => {
			const tempo = { fortbewegung: 'fuss' as const, grundtempo_kmh: 4 };
			for (const roh of [gleich, gleichAnders, '4,04']) {
				const feld = { value: roh };
				let aufrufe = 0;
				GE.grundtempoEingabe(feld, tempo, lang, () => aufrufe++);
				assert.equal(aufrufe, 0, `unveränderter Wert „${roh}“ wurde gemeldet`);
				assert.equal(feld.value, gleich, `Feld zeigt „${feld.value}“ statt „${gleich}“`);
			}
			const feld = { value: anders };
			const gemeldet: unknown[] = [];
			GE.grundtempoEingabe(feld, tempo, lang, (t: unknown) => gemeldet.push(t));
			assert.deepEqual(gemeldet, [{ fortbewegung: 'fuss', grundtempo_kmh: 4.1 }]);
		});
	}
	// Das ECHTE Instanz-Skript der Karte (svelteInstanzPruefstand, wie tempo_verdrahtung_3196_fixloop2):
	// der Handler, den das gerenderte Feld an change und blur bindet, wird mit einem Ereignis aufgerufen.
	async function feldHandler(lang: 'de' | 'en') {
		locale.set(lang);
		const P = await import('../components/shared/__tests__/svelteInstanzPruefstand.ts');
		const gemeldet: unknown[] = [];
		const { ast, quelle, u } = await P.umgebungFuer(TEMPO_KARTE, { tempo: { fortbewegung: 'fuss', grundtempo_kmh: 4 }, onchange: (t: unknown) => gemeldet.push(t) });
		const inputs: Knoten[] = [];
		const lauf = (n: unknown): void => {
			if (!n || typeof n !== 'object') return;
			const k2 = n as Knoten;
			if (k2.type === 'RegularElement' && k2.name === 'input' && (k2.attributes ?? []).some((x: Knoten) => x.name === 'data-testid' && JSON.stringify(x.value).includes('tempo-grundtempo'))) inputs.push(k2);
			for (const v of Object.values(k2)) if (v && typeof v === 'object') lauf(v);
		};
		lauf(ast.fragment);
		assert.equal(inputs.length, 1, 'Messaufbau: genau ein Grundtempo-Feld im Template');
		const beiChange = P.attributAusdruck(inputs[0], quelle, 'onchange');
		const beiBlur = P.attributAusdruck(inputs[0], quelle, 'onblur');
		assert.ok(beiChange, 'Feld ohne onchange');
		assert.equal(beiBlur, beiChange, 'blur nutzt nicht denselben Handler wie change');
		const handler = P.werte(beiChange!, u) as (e: unknown) => void;
		assert.equal(typeof handler, 'function', 'Messaufbau: Handler nicht herleitbar');
		return { handler, gemeldet };
	}
	for (const [lang, ok, okAnzeige, gueltig] of [['de', '4,5', '4,5', '4,0'], ['en', '4.5', '4.5', '4.0']] as const) {
		test(`AC-2a: change/blur am gerenderten Feld (${lang.toUpperCase()}): „${ok}“ übernommen, „abc“/„1e1“ zurückgesetzt auf „${gueltig}“`, async () => {
			const { handler, gemeldet } = await feldHandler(lang);
			const feld = { value: ok };
			handler({ currentTarget: feld });
			assert.deepEqual(gemeldet, [{ fortbewegung: 'fuss', grundtempo_kmh: 4.5 }]);
			assert.equal(feld.value, okAnzeige);
			for (const roh of ['abc', '1e1', '', '61']) {
				const f2 = { value: roh };
				handler({ currentTarget: f2 });
				assert.equal(f2.value, gueltig, `nach „${roh}“ zeigt das Feld „${f2.value}“ statt „${gueltig}“`);
			}
			assert.equal(gemeldet.length, 1, `ungültige Eingaben wurden gemeldet: ${JSON.stringify(gemeldet)}`);
		});
	}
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

describe('#3527 Handy-Etappenkarte: zusammengesetzte Meta-Zeile (Adversary F004)', () => {
	for (const [lang, soll] of [['de', '7,8 km · ↑520 m · 3 WP'], ['en', '7.8 km · ↑520 m · 3 WP']] as const) {
		test(`AC-5: Meta-Zeile „${soll}“ (${lang.toUpperCase()}, Trenner auch vor WP)`, async () => {
			locale.set(lang);
			const K = await T.komp(STAGE_CARD_M);
			const b = baum(ohneKommentare(render(K as never, { props: { stage: structuredClone(STAGE_78), index: 0 } } as never).body));
			const metas = alle(b as never, (n: Knoten) => /\bmeta\b/.test(n.attrs?.class ?? '')).map((n: Knoten) => textVon(n).replace(/\s+/g, ' ').trim());
			assert.ok(metas.includes(soll), `Meta-Zeile nicht „${soll}“: ${JSON.stringify(metas)}`);
		});
	}
	test('AC-5: ohne Kennzahlen (< 2 Wegpunkte) nur „1 WP“ ohne führenden Trenner', async () => {
		locale.set('de');
		const K = await T.komp(STAGE_CARD_M);
		const stage = { ...structuredClone(STAGE_78), waypoints: [structuredClone(STAGE_78.waypoints[0])] };
		const b = baum(ohneKommentare(render(K as never, { props: { stage, index: 0 } } as never).body));
		const metas = alle(b as never, (n: Knoten) => /\bmeta\b/.test(n.attrs?.class ?? '')).map((n: Knoten) => textVon(n).replace(/\s+/g, ' ').trim());
		assert.ok(metas.includes('1 WP'), `Meta-Zeile nicht „1 WP“: ${JSON.stringify(metas)}`);
	});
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
	test('AC-8: .wt-mehr auf Kartenhintergrund (nicht getönt), Chip-Zeilenabstand bleibt 18px (44px-Trefferflächen, AC-40)', () => {
		const regeln = cssVon(path.join(WT, 'NichtImBriefing.svelte'));
		for (const breite of [DESKTOP, HANDY]) {
			const d = wirksam(regeln, endetMit('.wt-mehr'), breite);
			const grund = aufl(d.background ?? d['background-color'] ?? 'transparent');
			assert.ok(grund === 'transparent' || grund === tok('--g-card'), `TDD RED: Hintergrund ${grund} statt Karte (getönt card-alt = ${tok('--g-card-alt')})`);
			assert.equal(px(d['row-gap'] ?? d.gap?.split(' ')[0]), 18, `Zeilenabstand ${aufl(d['row-gap'])} statt 18px (sonst überlappen die 44px-Trefferflächen der 26px-Chips)`);
		}
	});
});

describe('#3528 AC-8 Freigabe engerer Chip-Abstand', () => {
	test('AC-8: elementliste_besitzer.json führt den Mockup-Abstand als Freigabe (#3528, feat_2794 AC-40)', () => {
		const ausnahmen = (JSON.parse(readFileSync(path.join(REPO, 'docs/context/einstellungen_neu/elementliste_besitzer.json'), 'utf8')).ausnahmen ?? []) as J[];
		const treffer = ausnahmen.filter((e) => /#3528\b/.test(String(e.grund)) && /18px/.test(String(e.grund)) && String(e.spec) === 'docs/specs/modules/feat_2794_s3a_teil3_wetter.md AC-40');
		assert.ok(treffer.length >= 1, 'kein Freigabe-Eintrag für den Chip-Zeilenabstand');
		assert.ok(treffer.some((e) => e.text === 'Nicht im Briefing:'), 'Freigabe nicht am DE-Titel „Nicht im Briefing:“');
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
		// Abnahme #3009 (Bildprüfer Runde 1): Mockup Fassung 4 trennt mit Trennstrich an Silbengrenzen
		// („Regenwahr-scheinlichkeit“); ohne `hyphens: auto` brach „Niederschla/g“ ohne Trennstrich um.
		test(`AC-10: Metrikname .et-name wird an Silbengrenzen mit Trennstrich getrennt (${name}: hyphens: auto, Rückfall break-word)`, () => {
			const d = wirksam(regeln(), endetMit('.et-name'), breite);
			assert.equal(aufl(d.hyphens), 'auto', `.et-name hyphens ${aufl(d.hyphens) || '(nicht gesetzt)'} (${name})`);
			assert.equal(aufl(d['overflow-wrap']), 'break-word', `.et-name overflow-wrap ${aufl(d['overflow-wrap'])} (${name})`);
		});
		// #3560 (Abnahme #3009 Runde 2, Mockup `.cutn`/`.kxh` ohne `hyphens`): Hinweiszellen brechen nur am
		// Leerzeichen — weder Silbentrennung noch `break-word`/`anywhere` (sonst „Stundenw|ert“, „Tele-/gram“).
		test(`AC-10/#3560: Marke, Kopfzelle und Haken-Grund brechen nur am Leerzeichen (${name}: kein hyphens:auto, kein break-word)`, () => {
			for (const sel of ['.et-marke', '.et-kopfzelle', "em[data-slot='haken-grund']"]) {
				const d = wirksam(regeln(), endetMit(sel), breite);
				assert.notEqual(aufl(d.hyphens), 'auto', `${sel} hyphens auto (${name})`);
				assert.ok(!/break-word|anywhere/.test(aufl(d['overflow-wrap'])), `${sel} overflow-wrap ${aufl(d['overflow-wrap'])} (${name})`);
			}
		});
	}
	test('AC-10: keine Regel der EinstellTabelle setzt overflow-wrap: anywhere (Basis- und @media-Zweige)', () => {
		const treffer = regeln().filter((r) => /anywhere/.test(aufl(r.decl['overflow-wrap'] ?? r.decl['word-wrap'])));
		assert.deepEqual(treffer.map((r) => `${r.bed ?? 'basis'} → ${normSel(r.sel)}`), []);
		// Gegenprobe: der @media-Zweig für Marke/Haken-Grund existiert (Handy-Schrift, mittig).
		const media = regeln().filter((r) => r.bed && teile(r.sel).map(normSel).some(endetMit("em[data-slot='haken-grund']")));
		assert.ok(media.length > 0, '@media-Regel für haken-grund fehlt');
	});
	test('AC-10: Handy (4 Stellen) Spalten 14px minmax(0,1fr) 50px 50px 36px 50px', () => {
		const passt = (teil: string) => /\.et-raster$/.test(teil) && (!/data-stellen/.test(teil) || /data-stellen='4'/.test(teil));
		const d = wirksam(regeln(), passt, HANDY);
		assert.equal(aufl(d['grid-template-columns']), '14px minmax(0,1fr) 50px 50px 36px 50px', `TDD RED: Handy-Raster ${aufl(d['grid-template-columns'])}`);
	});
	// Mockup `.kx.s5` hat als dritte Spalte 32 px; mit bedienbaren Haken (44-px-Tippfläche, 3 px Abstand)
	// überlappten die Tippflächen benachbarter Spalten (e2e ET-8, CI-Lauf 46237109328). Daher 44 px.
	test('AC-10: Handy (5 Stellen, Orte) Spalten 14px minmax(0,1fr) 45px 45px 44px 45px 45px, Abstand 4px 3px', () => {
		const passt = (teil: string) => /\.et-raster$/.test(teil) && (!/data-stellen/.test(teil) || /data-stellen='5'/.test(teil));
		const d = wirksam(regeln(), passt, HANDY);
		assert.equal(aufl(d['grid-template-columns']), '14px minmax(0,1fr) 45px 45px 44px 45px 45px', `Handy-Raster (5 Stellen) ${aufl(d['grid-template-columns'])}`);
		assert.equal(aufl(d.gap), '4px 3px', `Handy-Abstand (5 Stellen) ${aufl(d.gap)}`);
		// Gegenprobe: das 4-Stellen-Raster bleibt unberührt.
		const vier = wirksam(regeln(), (t) => /\.et-raster$/.test(t) && (!/data-stellen/.test(t) || /data-stellen='4'/.test(t)), HANDY);
		assert.equal(aufl(vier['grid-template-columns']), '14px minmax(0,1fr) 50px 50px 36px 50px');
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
	test('AC-14/AC-20 (Adversary F-R2-02): Polster der Brotkrume am Handy aus dem Abstands-Token --g-s-3, nicht hartkodiert', () => {
		const d = wirksam(cssVon(HUB_KOPF), endetMit('.breadcrumb-path'), HANDY);
		const pad = (d['padding-inline-start'] ?? '').replace(/\s+/g, ' ').trim();
		const rand = (d['margin-inline-start'] ?? '').replace(/\s+/g, ' ').trim();
		assert.equal(pad, 'var(--g-s-3)', `padding-inline-start „${pad || '–'}“ statt var(--g-s-3)`);
		assert.equal(rand, 'calc(-1 * var(--g-s-3))', `margin-inline-start „${rand || '–'}“ statt calc(-1 * var(--g-s-3))`);
		assert.ok(!/\d+px/.test(pad) && !/\d+px/.test(rand), 'hartkodierte px-Werte im Polster der Brotkrume');
		assert.equal(px(d['padding-inline-start']), 12, 'Messaufbau: --g-s-3 ist nicht 12px');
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

// ════════════════════════════════════════════════════════════════════════════════════════════════
// Abnahme #3009, Bildprüfer Runde 1 (kleiner Fix 2)
// ════════════════════════════════════════════════════════════════════════════════════════════════
describe('#3009 Abnahme-Fix Runde 1', () => {
	const APP_CSS = parse(readFileSync(path.join(FRONTEND, 'src', 'app.css'), 'utf8').replace(/\/\*[\s\S]*?\*\//g, ''));
	async function karteHtml(): Promise<string> {
		locale.set('de');
		const K = await T.komp(path.join(WT, 'VorlageKarte.svelte'));
		return ohneKommentare(render(K as never, { props: {
			context: 'route', vorlageId: 'wandern', liste: [{ id: 'wandern', label: 'Wandern', anzahl: 1, stichworte: ['wind'] }], eigene: [], abweichungen: 2,
			metrikName: (id: string) => id, aboAmpel: {}, onUebernehmen: noop, onEigene: noop, onZuruecksetzen: noop, onGespeichert: noop
		} } as never).body);
	}
	test('A: „Als eigene Vorlage speichern“ nutzt den Kompakt-Weg wie MetrikZeile (size tap + data-tap="true")', async () => {
		const knopf = tagsMit(await karteHtml(), 'data-testid="wetter-vorlage-als-eigene"');
		assert.equal(knopf.length, 1, 'Messaufbau: genau ein Speichern-Knopf');
		assert.equal(attr(knopf[0], 'data-size'), 'tap', 'Speichern-Knopf nicht size tap');
		assert.equal(attr(knopf[0], 'data-tap'), 'true', 'TDD RED: Speichern-Knopf ohne data-tap="true" (sichtbar 44 px statt Mockup btn sm)');
	});
	for (const [name, breite] of [['Desktop', DESKTOP], ['Handy', HANDY]] as const) {
		test(`A: Speichern-Knopf sichtbar 28px (Mockup btn sm), Trefferfläche ≥ --g-tap-min (${name})`, async () => {
			const b = baum(await karteHtml());
			const knopf = mitTestid(b, 'wetter-vorlage-als-eigene')[0];
			const klassen = vorfahren(knopf as never).flatMap((v: Knoten) => (v.attrs?.class ?? '').split(/\s+/)).filter((c: string) => c && !c.startsWith('svelte-'));
			const kompakt = knopf.attrs?.['data-tap'] === 'true';
			const istBtn = (t: string) => /\[data-slot='btn'\]/.test(t) && !/::?(before|after)|:hover|:focus|:active/.test(t);
			const passtApp = (t: string) => istBtn(t) && /^\[data-slot='btn'\](\[[^\]\s]+\])*$/.test(t) && (!/data-size/.test(t) || /data-size='tap'\]/.test(t)) && (!/data-tap/.test(t) || (kompakt && /data-tap='true'/.test(t))) && !/data-variant/.test(t);
			const passtKarte = (t: string) => istBtn(t) && klassen.some((c: string) => t.startsWith(`.${c} `)) && !/data-variant='quiet'/.test(t) && !/data-aktiv/.test(t) && (!/data-tap/.test(t) || (kompakt && /data-tap='true'/.test(t))) && (!/data-variant/.test(t) || /:not\(\[data-variant='quiet'\]\)|data-variant='ghost'/.test(t));
			const d = { ...wirksam(APP_CSS, passtApp, breite), ...wirksam(cssVon(path.join(WT, 'VorlageKarte.svelte')), passtKarte, breite) };
			const hoehe = px(d.height ?? d['min-height']);
			const tapMin = px('var(--g-tap-min)');
			assert.ok(tapMin >= 44, `Messaufbau: --g-tap-min ${tapMin}`);
			assert.notEqual(hoehe, tapMin, `TDD RED: Speichern-Knopf sichtbar ${hoehe}px = --g-tap-min (Mockup btn sm ≈ 28px)`);
			assert.equal(hoehe, px('var(--g-size-28px)'), `sichtbare Höhe ${aufl(d.height)} statt 28px`);
			assert.ok(/^var\(--/.test((d.height ?? '').trim()), `Höhe nicht über ein Token: ${d.height}`);
			// Trefferfläche: ::before des Kompakt-Wegs in app.css wächst auf max(100%, --g-tap-min).
			const vor = wirksam(APP_CSS, (t) => t === "[data-slot='btn'][data-size='tap'][data-tap='true']::before", breite);
			assert.equal(aufl(vor.height), `max(100%,${tok('--g-tap-min')})`, `Trefferfläche ::before height ${aufl(vor.height)}`);
			assert.equal(aufl(vor.width), `max(100%,${tok('--g-tap-min')})`, `Trefferfläche ::before width ${aufl(vor.width)}`);
			assert.equal(aufl(d.position), 'relative', 'Knopf nicht position:relative (::before-Trefferfläche greift nicht)');
			for (const r of cssVon(path.join(WT, 'VorlageKarte.svelte'))) {
				assert.ok(!teile(r.sel).map(normSel).some((t) => /::?before/.test(t) && /data-slot='btn'/.test(t)), `Karte überschreibt die Trefferfläche: ${r.sel}`);
			}
		});
		test(`B: feste Zeile „Amtliche Warnungen“ — .et-fest .et-name in Farbe und Gewicht wie .et-name (${name})`, () => {
			const regeln = cssVon(EINSTELL);
			const normal = wirksam(regeln, (t) => endetMit('.et-name')(t) && !/\.et-fest/.test(t), breite);
			const fest = wirksam(regeln, endetMit('.et-name'), breite);
			assert.equal(aufl(normal.color), tok('--g-ink'), `Messaufbau: .et-name Farbe ${aufl(normal.color)}`);
			assert.equal(aufl(fest.color), aufl(normal.color), `TDD RED: feste Zeile Farbe ${aufl(fest.color)} statt ${aufl(normal.color)}`);
			assert.equal(aufl(fest['font-weight']), aufl(normal['font-weight']), `TDD RED: feste Zeile Gewicht ${aufl(fest['font-weight'])} statt ${aufl(normal['font-weight'])}`);
			assert.equal(aufl(normal['font-weight']), '600', 'Messaufbau: .et-name nicht 600 (Mockup .kn)');
		});
	}
});
