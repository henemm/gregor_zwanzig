// doc-compliance-test
// TDD RED — Issue #3030 B5 (Paket s3b-3030-3495-zustellung-rest, Scheibe S3b #2795, Epic #2791).
// Spec: docs/specs/modules/rework_3030_3495_zustellung_rest.md — AC-7.
//
// Doku-Abgleich: das Soll-Bild docs/context/einstellungen_neu/seiten/mockup-hub-fassung4.html zeigt die
// Kanal-Tabelle `.kt` des Reiters Zustellung heute nur als Desktop-Tabelle mit Querscroll
// (`.tblwrap{overflow-x:auto}`, `.kt{min-width:620px}`). Live ist sie am Handy bewusst gestapelt zweizeilig
// (organisms/zustellung-tab/KanalTabelle.svelte, @media max-width 899px: je Kanal oben Kanal | Briefing,
// darunter Alarme und Dringlichkeit, Tabellenkopf nur fuer Screenreader). Das Mockup zieht nach:
// `@media (max-width:760px)` fuer `.kt`.
//
// Messweise: die <style>-Regeln des Mockups werden mit cssKaskade.ts (leseRegeln/stil) gegen eine Zeile
// ausgewertet, die GENAU wie die Mockup-Vorlage `viewZustellung()` gebaut ist
// (`<tr><td><b>Kanal</b>…</td><td>Briefing</td><td>Alarme</td><td>Dringlichkeit</td></tr>` in
// `.tblwrap > table.kt`) — Handy 390 px gegen Desktop 1280 px. Plus README-Vermerk.
// Der Verhaltensnachweis (Mockup in 390 px gegen Live-Zustellung) laeuft als Staging-Bild (ADR-0112).
//
//   cd frontend && npm test -- src/lib/components/shared/zustellung-tab/__tests__/mockup_kanaltabelle_handyfassung_3030.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';
import { baum, alle, type Knoten } from '../../hub-kopf/__tests__/htmlBaum.ts';
import { leseRegeln, stil, herkunft, HANDY, DESKTOP, type Quellen, type Kontext } from '../../hub-kopf/__tests__/cssKaskade.ts';

const HERE = path.dirname(fileURLToPath(import.meta.url));
// __tests__ -> zustellung-tab -> shared -> components -> lib -> src -> frontend -> Repo
const REPO = path.resolve(HERE, '../../../../../../..');
const SEITEN = path.join(REPO, 'docs', 'context', 'einstellungen_neu', 'seiten');
const MOCKUP = path.join(SEITEN, 'mockup-hub-fassung4.html');
const README = path.join(SEITEN, 'README.md');

function mockupQuellen(): Quellen {
	const html = readFileSync(MOCKUP, 'utf8');
	const css = [...html.matchAll(/<style[^>]*>([\s\S]*?)<\/style>/g)].map((m) => m[1]).join('\n');
	assert.ok(css.length > 0, 'Messaufbau: kein <style> im Mockup gefunden.');
	const app = leseRegeln(css);
	const hell: Record<string, string> = {};
	for (const r of app) if (!r.media.length && r.selektor === ':root') for (const [p, v] of r.decls) if (p.startsWith('--')) hell[p] = v;
	return { appCss: css, app, komponenten: new Map(), hell, dunkel: hell };
}

/** Eine Kanalzeile wie in der Mockup-Vorlage viewZustellung() (Kopf + eine Zeile). */
function tabelle(): { tbl: Knoten; thead: Knoten; tr: Knoten; td: Knoten[] } {
	const b = baum(
		'<div class="card"><div class="tblwrap"><table class="kt">' +
			'<thead><tr><th>Kanal</th><th>Briefing</th><th>Alarme</th><th>Alarm schon ab Dringlichkeit</th></tr></thead>' +
			'<tbody><tr><td><b>E-Mail</b><div class="status"><span class="dot ok"></span>verbunden</div></td>' +
			'<td><button class="switch" type="button" aria-pressed="true"></button></td>' +
			'<td><button class="switch" type="button" aria-pressed="true"></button></td>' +
			'<td><span class="seg"><button type="button">gering</button><button type="button">mittel</button><button type="button">hoch</button></span></td></tr></tbody>' +
			'</table></div></div>'
	);
	const tbl = alle(b, (n) => n.tag === 'table')[0];
	const thead = alle(b, (n) => n.tag === 'thead')[0];
	const tr = alle(b, (n) => n.tag === 'tr' && n.eltern?.tag === 'tbody')[0];
	const td = alle(tr, (n) => n.tag === 'td');
	assert.ok(tbl && thead && tr && td.length === 4, 'Messaufbau: Kanalzeile mit vier Zellen erwartet.');
	return { tbl, thead, tr, td };
}

const q = mockupQuellen();
const s = (k: Knoten, p: string, ctx: Kontext) => stil(q, k, p, ctx);
const wo = (k: Knoten, p: string, ctx: Kontext) => herkunft(q, k, p, ctx);
/** Anzahl Spuren einer grid-template-columns-Angabe (repeat(n, …) beruecksichtigt). */
function spuren(v: string | undefined): number {
	if (!v) return 0;
	const rep = /^repeat\(\s*(\d+)\s*,/.exec(v.trim());
	if (rep) return Number(rep[1]);
	let tiefe = 0;
	let n = 0;
	let inWort = false;
	for (const c of v.trim()) {
		if (c === '(') tiefe++;
		if (c === ')') tiefe--;
		if (c === ' ' && tiefe === 0) inWort = false;
		else if (!inWort) {
			inWort = true;
			n++;
		}
	}
	return n;
}

describe('AC-7: Mockup Fassung 4 — Handyfassung der Kanal-Tabelle gestapelt zweizeilig wie live', () => {
	test('GIVEN das Mockup in Handybreite 390 px WHEN man die Kanal-Tabelle betrachtet THEN ist jede Kanalzeile ein Raster mit zwei Spalten (Kanal | Briefing, darunter Alarme | Dringlichkeit)', () => {
		const { tr, td } = tabelle();
		const anzeige = s(tr, 'display', HANDY);
		assert.strictEqual(
			anzeige,
			'grid',
			`AC-7: Kanalzeile .kt tr hat am Handy display ${anzeige ?? '(Tabellenzeile)'} (${wo(tr, 'display', HANDY)}) — ` +
				'das Mockup zeigt keine gestapelte Handyfassung; es fehlt @media (max-width:760px) fuer .kt.'
		);
		const spalten = s(tr, 'grid-template-columns', HANDY);
		assert.strictEqual(spuren(spalten), 2, `AC-7: Kanalzeile braucht zwei Spalten, hat „${spalten}“ (${wo(tr, 'grid-template-columns', HANDY)}).`);
		// Kanal und Briefing teilen sich die erste Zeile — keine der beiden Zellen spannt ueber die volle Breite.
		for (const [i, name] of [[0, 'Kanal'], [1, 'Briefing']] as const) {
			const gc = s(td[i], 'grid-column', HANDY);
			assert.ok(gc === undefined || !/(-1|span\s*2)/.test(gc), `AC-7: Zelle ${name} spannt ueber die volle Breite (${gc}) — dann stuende Briefing nicht neben dem Kanal.`);
		}
		// Alarme und Dringlichkeit stehen darunter je ueber die volle Breite (wie live).
		for (const [i, name] of [[2, 'Alarme'], [3, 'Dringlichkeit']] as const) {
			const gc = s(td[i], 'grid-column', HANDY);
			assert.strictEqual(
				gc?.replace(/\s+/g, ''),
				'1/-1',
				`AC-7: Zelle ${name} hat am Handy grid-column ${gc ?? '(keins)'} (${wo(td[i], 'grid-column', HANDY)}) statt 1 / -1 — ` +
					'sie steht dann nicht ueber die volle Breite unter Kanal | Briefing.'
			);
		}
		// Zellen als Bloecke (keine Tabellenzellen mehr), damit das Raster greift.
		for (const z of td) assert.notStrictEqual(s(z, 'display', HANDY), 'table-cell', 'AC-7: Zellen bleiben Tabellenzellen.');
	});

	test('GIVEN das Mockup in Handybreite 390 px THEN braucht die Kanal-Tabelle kein waagerechtes Wischen (keine Mindestbreite 620 px)', () => {
		const { tbl } = tabelle();
		const mb = s(tbl, 'min-width', HANDY);
		const px = mb ? Number(/^([\d.]+)px$/.exec(mb)?.[1] ?? 0) : 0;
		assert.ok(px <= 390, `AC-7: .kt hat am Handy min-width ${mb} (${wo(tbl, 'min-width', HANDY)}) — Querscroll statt gestapelter Zeilen.`);
	});

	test('GIVEN das Mockup in Handybreite 390 px THEN steht der Tabellenkopf nicht als sichtbare Zeile ueber den gestapelten Zellen', () => {
		const { thead } = tabelle();
		const anzeige = s(thead, 'display', HANDY);
		const lage = s(thead, 'position', HANDY);
		assert.ok(
			anzeige === 'none' || lage === 'absolute',
			`AC-7: Tabellenkopf am Handy sichtbar (display ${anzeige ?? '(Standard)'}, position ${lage ?? '(Standard)'}; ` +
				`${wo(thead, 'display', HANDY)}) — live steht er nur fuer Screenreader im DOM.`
		);
	});

	test('GIVEN das Mockup am Desktop 1280 px THEN bleibt die Kanal-Tabelle die vierspaltige Tabelle (Bewachung)', () => {
		const { tbl, tr } = tabelle();
		assert.notStrictEqual(s(tr, 'display', DESKTOP), 'grid', `Desktop: Kanalzeile wurde zum Raster (${wo(tr, 'display', DESKTOP)}).`);
		assert.strictEqual(s(tbl, 'min-width', DESKTOP), '620px', `Desktop: .kt min-width ${wo(tbl, 'min-width', DESKTOP)}.`);
	});

	test('GIVEN die Mockup-Doku THEN vermerkt seiten/README.md die Handyfassung der Kanal-Tabelle', () => {
		const text = readFileSync(README, 'utf8');
		assert.match(
			text,
			/Handy[\s\S]{0,200}Kanal-?Tabelle|Kanal-?Tabelle[\s\S]{0,200}Handy/i,
			'AC-7: README.md der Mockup-Seiten nennt die Handyfassung der Kanal-Tabelle nicht.'
		);
	});
});
