// TDD RED — Issue #3030 B3/B4 (Paket s3b-3030-3495-zustellung-rest, Scheibe S3b #2795, Epic #2791).
// Spec: docs/specs/modules/rework_3030_3495_zustellung_rest.md — AC-1 bis AC-6.
//
// Geprueft wird der WIRKSAME Stil am serverseitig gerenderten Markup (svelte/server) der echten Bausteine:
// cssKaskade.ts rechnet die Kaskade aus app.css + kompiliertem Komponenten-CSS nach (Tokens aufgeloest,
// Media-Queries gegen Handy 390 px / Desktop 1280 px) — Muster bereichskopf_3006.test.ts,
// hub_kopf_c2_bildabgleich.test.ts. Kein Mock, kein Quelltext-Grep fuer das Verhalten.
//
//   B3 (AC-1..AC-4): am Handy liefert `<main class="… px-4 …">` (routes/+layout.svelte) die 16 px Seitenrand.
//      `.zustellung-tab` (ZustellungTab, Trip UND Orts-Vergleich) und `.hub-reiterflaeche` (HubReiterflaeche:
//      Uebersicht, Orte, Etappen) tragen dort seitlich KEINEN Eigenabstand mehr (heute je 16 px -> 32 px).
//      Vorbild Wetter-Reiter (`.wt` mobil `padding: var(--g-s-4) 0 …`). Desktop bleibt unveraendert (heute
//      gemessene Werte unten festgeschrieben), ebenso der senkrechte Abstand am Handy.
//      Anlege-Seiten: TripNewEditor/CompareNewEditor mounten denselben ZustellungTab; ihr Seitenrand kommt am
//      Handy aus dem Layout-<main> (px-4, auch auf Anlege-Seiten) bzw. aus dem eigenen Inhalts-Wrapper
//      (CompareNewEditor `padding: 16px`) — nicht aus ZustellungTab. Der Layout-Anteil ist unten als
//      doc-compliance-test abgesichert (Tailwind-Utility, nicht in app.css auswertbar).
//   B4 (AC-5/AC-6): UhrzeitFeld zeigt „07:00“ ohne Luecke um den Doppelpunkt — Literal-Segment ohne
//      waagerechtes Padding; Stunde/Minute ohne zentrierte Mindestbreite. Das Tippziel bleibt: Hoehe und
//      senkrechtes Padding der Segmente nicht kleiner als heute (gemessen: Handy min-height 24 px,
//      padding-top/bottom 1 px; Feld min-height 40 px normal / 28 px kompakt).
//
//   cd frontend && npm test -- src/lib/components/shared/__tests__/zustellung_handy_rand_uhrzeit_3030.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { register } from 'node:module';
import { readFileSync } from 'node:fs';
import { fileURLToPath, pathToFileURL } from 'node:url';
import path from 'node:path';
import { parse } from 'svelte/compiler';

const HERE = path.dirname(fileURLToPath(import.meta.url));
// __tests__ -> shared -> components -> lib -> src -> frontend
const FRONTEND = path.resolve(HERE, '../../../../..');
const KOMP = path.resolve(HERE, '../..');
const reg = (p: string) => register(pathToFileURL(p).href, pathToFileURL(FRONTEND + '/').href);
reg(path.join(FRONTEND, 'src/routes/account/__tests__/app-navigation-stub-hooks.mjs'));
reg(path.join(KOMP, 'shared/__tests__/svelteTsModulHook.mjs'));
reg(path.join(FRONTEND, 'test-svelte-ssr-hooks.mjs'));

const { render } = await import('svelte/server');
const { createRawSnippet } = await import('svelte');
const { baum, alle } = await import('../hub-kopf/__tests__/htmlBaum.ts');
const { ladeQuellen, stil, herkunft, HANDY, DESKTOP } = await import('../hub-kopf/__tests__/cssKaskade.ts');
const { makePreset } = await import('./versandVergleichPruefstand.ts');
type Knoten = import('../hub-kopf/__tests__/htmlBaum.ts').Knoten;
type Kontext = import('../hub-kopf/__tests__/cssKaskade.ts').Kontext;

const q = await ladeQuellen(FRONTEND);
const lade = async (rel: string): Promise<any> => (await import(pathToFileURL(path.join(KOMP, rel)).href)).default;

/** Laenge in px; `0` ohne Einheit zaehlt als 0, fehlender Wert als 0 (kein Eigenabstand). */
function laenge(v: string | undefined): number {
	if (v === undefined) return 0;
	const t = v.trim();
	if (t === '0') return 0;
	const m = /^(-?[\d.]+)px$/.exec(t);
	return m ? Number(m[1]) : NaN;
}
function messe(k: Knoten, prop: string, ctx: Kontext): number {
	return laenge(stil(q, k, prop, ctx));
}
const wo = (k: Knoten, prop: string, ctx: Kontext) => herkunft(q, k, prop, ctx);

function einzigMit(wurzel: Knoten, testid: string): Knoten {
	const t = alle(wurzel, (n) => n.attrs['data-testid'] === testid);
	assert.strictEqual(t.length, 1, `Messaufbau: genau ein Element data-testid="${testid}" erwartet (gefunden ${t.length}).`);
	return t[0];
}

// ── B3: Seitenrand am Handy ─────────────────────────────────────────────────────────────

async function zustellungWurzel(context: 'route' | 'vergleich'): Promise<Knoten> {
	const Z = await lade('shared/zustellung-tab/ZustellungTab.svelte');
	const props =
		context === 'route'
			? { context, trip: { id: 't-3030', name: 'Probe', stages: [] } }
			: { context, preset: makePreset('p-3030') };
	return einzigMit(baum(render(Z, { props }).body), 'zustellung-tab');
}

async function reiterflaeche(): Promise<Knoten> {
	const H = await lade('shared/hub-reiterflaeche/HubReiterflaeche.svelte');
	const inhalt = createRawSnippet(() => ({ render: () => '<p>Inhalt</p>' }));
	return einzigMit(baum(render(H, { props: { testid: 'probe-reiterflaeche', children: inhalt } }).body), 'probe-reiterflaeche');
}

/** Seitenrand-Soll am Handy: <main px-4> = 16 px, Eigenabstand des Reiters = 0. */
const MAIN_RAND_HANDY = 16;

describe('B3 AC-1/AC-2: Reiter Zustellung am Handy — seitlicher Eigenabstand 0 (Rand liefert <main>)', () => {
	for (const [context, ac] of [['route', 'AC-1 (Trip)'], ['vergleich', 'AC-2 (Orts-Vergleich)']] as const) {
		test(`${ac}: GIVEN Handy 390 px WHEN der Reiter Zustellung offen ist THEN Abstand Bildschirmrand–Karte = 16 px (Eigenabstand links/rechts 0)`, async () => {
			// GIVEN / WHEN
			const zt = await zustellungWurzel(context);
			// THEN
			for (const seite of ['padding-left', 'padding-right']) {
				const eigen = messe(zt, seite, HANDY);
				assert.strictEqual(
					MAIN_RAND_HANDY + eigen,
					16,
					`${ac}: Seitenrand am Handy ist ${MAIN_RAND_HANDY + eigen} px statt 16 px — .zustellung-tab ${seite} = ${eigen} px ` +
						`(${wo(zt, seite, HANDY)}); <main px-4> liefert den Rand bereits.`
				);
			}
		});
	}

	test('AC-1/AC-2: GIVEN Handy 390 px THEN bleibt der senkrechte Abstand des Reiters unveraendert (oben 20 px, unten 40 px)', async () => {
		for (const context of ['route', 'vergleich'] as const) {
			const zt = await zustellungWurzel(context);
			assert.strictEqual(messe(zt, 'padding-top', HANDY), 20, `${context}: ${wo(zt, 'padding-top', HANDY)}`);
			assert.strictEqual(messe(zt, 'padding-bottom', HANDY), 40, `${context}: ${wo(zt, 'padding-bottom', HANDY)}`);
		}
	});
});

describe('B3 AC-3: Hub-Reiter Uebersicht/Orte/Etappen (HubReiterflaeche) am Handy — seitlich 0 wie Wetter', () => {
	test('AC-3: GIVEN Handy 390 px WHEN ein Hub-Reiter in der Reiterflaeche offen ist THEN Seitenrand 16 px (Eigenabstand links/rechts 0)', async () => {
		const hr = await reiterflaeche();
		for (const seite of ['padding-left', 'padding-right']) {
			const eigen = messe(hr, seite, HANDY);
			assert.strictEqual(
				MAIN_RAND_HANDY + eigen,
				16,
				`AC-3: Seitenrand am Handy ist ${MAIN_RAND_HANDY + eigen} px statt 16 px — .hub-reiterflaeche ${seite} = ${eigen} px (${wo(hr, seite, HANDY)}).`
			);
		}
	});

	test('AC-3: GIVEN Handy 390 px THEN bleibt der senkrechte Abstand der Reiterflaeche unveraendert (oben 20 px, unten 48 px)', async () => {
		const hr = await reiterflaeche();
		assert.strictEqual(messe(hr, 'padding-top', HANDY), 20, wo(hr, 'padding-top', HANDY));
		assert.strictEqual(messe(hr, 'padding-bottom', HANDY), 48, wo(hr, 'padding-bottom', HANDY));
	});

	test('AC-3: auch an der Grenze 760 px (Mockup-Handybreite) seitlich 0', async () => {
		const hr = await reiterflaeche();
		const grenze: Kontext = { breite: 760, theme: 'hell' };
		assert.strictEqual(messe(hr, 'padding-left', grenze), 0, wo(hr, 'padding-left', grenze));
		const zt = await zustellungWurzel('route');
		assert.strictEqual(messe(zt, 'padding-left', grenze), 0, wo(zt, 'padding-left', grenze));
	});
});

describe('B3 AC-4: Desktop unveraendert, Anlege-Seiten behalten ihren Rand', () => {
	// Heute gemessene Desktop-Werte (1280 px), vor der Aenderung festgeschrieben.
	const DESKTOP_ZUSTELLUNG = { 'padding-top': 24, 'padding-right': 40, 'padding-bottom': 48, 'padding-left': 40 };
	const DESKTOP_REITERFLAECHE = { 'padding-top': 28, 'padding-right': 40, 'padding-bottom': 60, 'padding-left': 40 };

	test('AC-4: GIVEN Desktop 1280 px THEN behaelt .zustellung-tab (Trip und Orte) seinen Abstand 24/40/48/40', async () => {
		for (const context of ['route', 'vergleich'] as const) {
			const zt = await zustellungWurzel(context);
			for (const [prop, soll] of Object.entries(DESKTOP_ZUSTELLUNG))
				assert.strictEqual(messe(zt, prop, DESKTOP), soll, `AC-4 ${context}: ${prop} ${wo(zt, prop, DESKTOP)}`);
		}
	});

	test('AC-4: GIVEN Desktop 1280 px THEN behaelt .hub-reiterflaeche ihren Abstand 28/40/60/40', async () => {
		const hr = await reiterflaeche();
		for (const [prop, soll] of Object.entries(DESKTOP_REITERFLAECHE))
			assert.strictEqual(messe(hr, prop, DESKTOP), soll, `AC-4: ${prop} ${wo(hr, prop, DESKTOP)}`);
	});

	// doc-compliance-test: liest routes/+layout.svelte als AST (Tailwind-Utility `px-4` ist nicht in app.css
	// auswertbar). Sichert die Quelle des 16-px-Randes am Handy — auch auf den Anlege-Seiten, deren
	// ZustellungTab (TripNewEditor mobil ohne eigenes Seitenpadding) sonst randlos stuende.
	test('AC-4 (doc-compliance-test): <main> im Layout traegt px-4 bedingungslos, auch auf Anlege-Seiten', () => {
		const datei = path.join(FRONTEND, 'src', 'routes', '+layout.svelte');
		const ast: any = parse(readFileSync(datei, 'utf8'), { modern: true });
		const mains: any[] = [];
		(function lauf(n: any): void {
			if (!n || typeof n !== 'object') return;
			if (Array.isArray(n)) return n.forEach(lauf);
			if (n.type === 'RegularElement' && n.name === 'main') mains.push(n);
			for (const k of Object.keys(n)) if (k !== 'parent' && k !== 'loc') lauf(n[k]);
		})(ast.fragment);
		assert.strictEqual(mains.length, 1, 'Messaufbau: genau ein <main> im Layout erwartet.');
		const attr = (mains[0].attributes as any[]).find((a) => a.type === 'Attribute' && a.name === 'class');
		const klassen = ((attr?.value ?? []) as any[]).filter((v) => v.type === 'Text').map((v) => v.data).join(' ').split(/\s+/);
		assert.ok(klassen.includes('px-4'), 'AC-4: <main> traegt kein statisches px-4 — der 16-px-Seitenrand am Handy entfiele.');
		const schalter = (mains[0].attributes as any[]).filter((a) => a.type === 'ClassDirective').map((a) => a.name as string);
		for (const s of schalter)
			assert.doesNotMatch(s, /^(px|p|pl|pr)-0$/, `AC-4: <main> schaltet den Seitenrand per class:${s} ab (z. B. auf Anlege-Seiten).`);
	});
});

// ── B4: Uhrzeitfeld ohne Luecke, Tippziel bleibt ────────────────────────────────────────────

interface Feld {
	wurzel: Knoten;
	segmente: Knoten[];
}
async function uhrzeitfeld(props: Record<string, unknown>): Promise<Feld> {
	const U = await lade('molecules/UhrzeitFeld.svelte');
	const b = baum(render(U, { props: { value: '07:00', ...props } }).body);
	const wurzel = alle(b, (n) => n.attrs['data-slot'] === 'uhrzeit-feld');
	assert.strictEqual(wurzel.length, 1, 'Messaufbau: genau ein Uhrzeitfeld erwartet.');
	return { wurzel: wurzel[0], segmente: alle(b, (n) => n.attrs['data-segment'] !== undefined) };
}
const teil = (f: Feld, part: string) => f.segmente.filter((s) => s.attrs['data-segment'] === part);

const VARIANTEN: Array<[string, Record<string, unknown>]> = [
	['normal', { groesse: 'normal' }],
	['kompakt', { groesse: 'kompakt' }],
	['Stundenraster', { groesse: 'normal', stundenraster: true }]
];
const KONTEXTE: Array<[string, Kontext]> = [
	['Handy', HANDY],
	['Desktop', DESKTOP]
];

describe('B4 AC-5: Uhrzeit „07:00“ ohne sichtbare Luecke um den Doppelpunkt', () => {
	for (const [vname, props] of VARIANTEN.slice(0, 2)) {
		for (const [kname, ctx] of KONTEXTE) {
			test(`AC-5: GIVEN Uhrzeitfeld ${vname} am ${kname} WHEN „07:00“ angezeigt wird THEN hat das Doppelpunkt-Segment kein waagerechtes Padding`, async () => {
				const f = await uhrzeitfeld(props);
				const literale = teil(f, 'literal');
				assert.ok(literale.length >= 1, 'Messaufbau: kein Literal-Segment (Doppelpunkt) gerendert.');
				for (const l of literale)
					for (const seite of ['padding-left', 'padding-right'])
						assert.strictEqual(
							messe(l, seite, ctx),
							0,
							`AC-5: Literal-Segment ${seite} = ${stil(q, l, seite, ctx)} (${wo(l, seite, ctx)}) — „07 : 00“ statt „07:00“.`
						);
			});
		}
	}

	for (const [vname, props] of VARIANTEN) {
		for (const [kname, ctx] of KONTEXTE) {
			test(`AC-5: GIVEN Uhrzeitfeld ${vname} am ${kname} THEN stehen Stunde/Minute ohne zentrierte Mindestbreite (keine Luecke zum Doppelpunkt)`, async () => {
				const f = await uhrzeitfeld(props);
				const stunden = teil(f, 'hour');
				assert.strictEqual(stunden.length, 1, 'Messaufbau: genau ein Stunden-Segment erwartet.');
				for (const s of [...stunden, ...teil(f, 'minute')]) {
					const part = s.attrs['data-segment'];
					const minBreite = messe(s, 'min-width', ctx);
					const ausrichtung = stil(q, s, 'text-align', ctx);
					// Eine Mindestbreite ist nur ohne Luecke, wenn die Ziffern zum Doppelpunkt hin anliegen:
					// Stunde rechtsbuendig, Minute linksbuendig. Zentriert erzeugt sie die Luecke.
					const anliegend =
						part === 'hour' ? ausrichtung === 'right' || ausrichtung === 'end' : ausrichtung === undefined || ausrichtung === 'left' || ausrichtung === 'start';
					assert.ok(
						!(minBreite > 0) || anliegend,
						`AC-5: ${part}-Segment hat min-width ${stil(q, s, 'min-width', ctx)} (${wo(s, 'min-width', ctx)}) mit text-align ` +
							`${ausrichtung ?? '(keins)'} (${wo(s, 'text-align', ctx)}) — die Ziffern stehen mittig, „07 : 00“.`
					);
				}
			});
		}
	}

	for (const [vname, props] of VARIANTEN) {
		for (const [kname, ctx] of KONTEXTE) {
			test(`AC-5: GIVEN Uhrzeitfeld ${vname} am ${kname} THEN bleibt das waagerechte Padding von Stunde/Minute zum Doppelpunkt hin hoechstens 1 px`, async () => {
				const f = await uhrzeitfeld(props);
				const stunden = teil(f, 'hour');
				const minuten = teil(f, 'minute');
				assert.strictEqual(stunden.length, 1, 'Messaufbau: genau ein Stunden-Segment erwartet.');
				// Stundenraster zeigt die Minute nicht als Segment — dann nur die Stunde pruefen.
				assert.strictEqual(minuten.length, props.stundenraster ? 0 : 1, 'Messaufbau: Anzahl Minuten-Segmente unerwartet.');
				// Stunde: rechte Seite zeigt zum Doppelpunkt; Minute: linke Seite.
				const paare: Array<[Knoten, string]> = [[stunden[0], 'padding-right'], ...minuten.map((m): [Knoten, string] => [m, 'padding-left'])];
				for (const [s, seite] of paare) {
					const wert = messe(s, seite, ctx);
					assert.ok(
						wert <= 1,
						`AC-5: ${s.attrs['data-segment']}-Segment ${seite} = ${stil(q, s, seite, ctx)} (${wo(s, seite, ctx)}) — ` +
							'Luecke zum Doppelpunkt, „07 : 00“ statt „07:00“.'
					);
				}
			});
		}
	}
});

describe('B4 AC-6: Tippziel mindestens so hoch wie heute', () => {
	// Heute gemessen (vor der Aenderung): Segmente Handy min-height 24 px, padding-top/bottom 1 px (beide
	// Breiten); Feld min-height 40 px (normal) bzw. 28 px (kompakt).
	const FELD_HOEHE: Record<string, number> = { normal: 40, kompakt: 28, Stundenraster: 40 };

	for (const [vname, props] of VARIANTEN) {
		test(`AC-6: GIVEN Uhrzeitfeld ${vname} am Handy THEN Stunde/Minute mindestens 24 px hoch, senkrechtes Padding mindestens 1 px`, async () => {
			const f = await uhrzeitfeld(props);
			for (const s of [...teil(f, 'hour'), ...teil(f, 'minute')]) {
				const part = s.attrs['data-segment'];
				assert.ok(messe(s, 'min-height', HANDY) >= 24, `AC-6: ${part} min-height ${stil(q, s, 'min-height', HANDY)} (${wo(s, 'min-height', HANDY)}) < 24 px.`);
				for (const seite of ['padding-top', 'padding-bottom'])
					assert.ok(messe(s, seite, HANDY) >= 1, `AC-6: ${part} ${seite} ${stil(q, s, seite, HANDY)} (${wo(s, seite, HANDY)}) < 1 px.`);
			}
		});

		test(`AC-6: GIVEN Uhrzeitfeld ${vname} am Desktop THEN senkrechtes Padding der Segmente mindestens 1 px, Feldhoehe unveraendert`, async () => {
			const f = await uhrzeitfeld(props);
			for (const s of [...teil(f, 'hour'), ...teil(f, 'minute')])
				for (const seite of ['padding-top', 'padding-bottom'])
					assert.ok(messe(s, seite, DESKTOP) >= 1, `AC-6: ${s.attrs['data-segment']} ${seite} ${wo(s, seite, DESKTOP)} < 1 px.`);
			for (const [, ctx] of KONTEXTE)
				assert.ok(
					messe(f.wurzel, 'min-height', ctx) >= FELD_HOEHE[vname],
					`AC-6: Feldhoehe ${stil(q, f.wurzel, 'min-height', ctx)} (${wo(f.wurzel, 'min-height', ctx)}) < ${FELD_HOEHE[vname]} px.`
				);
		});
	}
});
