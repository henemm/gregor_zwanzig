// TDD RED — Issue #3587 (S6a, Teil von #2798, Epic #2791): Orte-Abo mit EINEM Ort anlegen, „1 Ort".
// Spec: docs/specs/modules/feat_3587_orte_ein_ort_anlegen.md — AC-1..AC-6
//
// Gemessen an den ECHTEN Komponenten (SSR über svelte/server bzw. Instanz-Prüfstand des echten
// Editor-Skripts), kein Nachbau der Regel:
//   AC-1  Editor mit Name + einem Ort: Weiter (Desktop + Handy) frei, Reiter Wetter frei, Orte erledigt
//   AC-2  ohne Ort: Weiter gesperrt, Hinweis „mind. einen Ort auswählen", Reiter-Sperre „erst einen Ort auswählen"
//   AC-3  Step2Orte: ein Ort = „passt" ohne Warnfarbe; kein Ort = „min. 1 erforderlich" / dicht „min. 1"
//   AC-4  „Mit Standardwerten anlegen" ab einem Ort; der Klick sendet genau EINEN POST mit genau einem Ort
//   AC-5  CompareStatusRow + Startseiten-Helfer: „1 Ort" / „3 Orte" (EN „1 location" / „3 locations")
//   AC-6  EN-Texte der Zustände aus AC-2/AC-3
//
// Warum heute rot: Untergrenze 2 im Editor (orteOk/orteContinueReady/restOrte) und in Step2Orte,
// Kataloge nennen „2", und `bausteine.vergleich.orte_anzahl` kennt keine Einzahl („1 Orte").
//
// Ausführen (aus frontend/):
//   node --import ./test-lib-loader.mjs --experimental-strip-types --experimental-test-module-mocks \
//     --test src/lib/components/compare-new/__tests__/anlegen_ein_ort_3587.test.ts

import { test, describe, beforeEach, afterEach } from 'node:test';
import assert from 'node:assert/strict';
import { pathToFileURL } from 'node:url';
import path from 'node:path';
import { locale } from '../../compare/__tests__/f10Pruefstand.ts';
import { lade, renderKomponente, innen, sichtbarerText, tagsMitTestid, attribut } from '../../shared/__tests__/infoboxSsr.ts';
import { fetchMitschnitt, vergleichEditor } from '../../shared/__tests__/compareNeuEditorPruefstand.ts';
import { derivedNeu, knopfEinbettungen, knopfAttribut, ruhe } from '../../shared/__tests__/standardwerteEditorPruefstand.ts';
import { FRONTEND } from '../../shared/__tests__/infoboxSsr.ts';

const ORTE = [
	{ id: 'loc-a', name: 'Alpbach', lat: 47.4, lon: 11.9 },
	{ id: 'loc-b', name: 'Brixen', lat: 46.7, lon: 11.6 },
	{ id: 'loc-c', name: 'Cortina', lat: 46.5, lon: 12.1 }
];

let netz: ReturnType<typeof fetchMitschnitt>;
beforeEach(() => {
	locale.set('de');
	netz = fetchMitschnitt('cmp-neu');
});
afterEach(() => {
	locale.set('de');
	netz.abbauen();
});

async function renderEditor(pickedIds: string[], mobil: boolean): Promise<string> {
	const Editor = await lade('compare-new/CompareNewEditor.svelte');
	return renderKomponente(Editor, {
		locations: ORTE,
		stateOverride: { activeTab: 'orte', isMobileViewport: mobil, name: 'Dolomiten', pickedIds }
	});
}

const MOBIL_ANKER = 'class="cm-mobile';
const teile = (html: string) => {
	const ab = html.indexOf(MOBIL_ANKER);
	assert.ok(ab > 0, 'Messaufbau: Mobil-Zweig (.cm-mobile) fehlt');
	return { desktop: html.slice(0, ab), mobil: html.slice(ab) };
};
const tagVon = (html: string, testid: string): string => {
	const t = tagsMitTestid(html, testid)[0];
	assert.ok(t, `Messaufbau: ${testid} fehlt im Dokument`);
	return t;
};
const gesperrt = (tag: string) => attribut(tag, 'data-locked') === 'true';

describe('AC-1: ein Ort schaltet Weiter, Wetter und „Orte erledigt" frei', () => {
	test('ac1_ein_ort_schaltet_wetter_und_weiter_frei', async () => {
		for (const mobil of [false, true]) {
			const { desktop, mobil: m } = teile(await renderEditor(['loc-b'], mobil));
			const wetterTab = tagVon(desktop, 'compare-editor-tab-wetter');
			assert.equal(gesperrt(wetterTab), false, `Desktop-Reiter Wetter bei einem Ort gesperrt: ${wetterTab}`);
			assert.equal(attribut(tagVon(desktop, 'compare-editor-tab-orte'), 'data-done'), 'true', 'Schritt Orte nicht erledigt (Desktop)');
			assert.doesNotMatch(tagVon(desktop, 'compare-editor-continue-wetter'), /\sdisabled(=|\s|>)/, 'Desktop-Weiter bei einem Ort gesperrt');
			assert.equal(gesperrt(tagVon(m, 'cm-mobile-tab-wetter')), false, 'Handy-Reiter Wetter bei einem Ort gesperrt');
			assert.equal(attribut(tagVon(m, 'cm-mobile-tab-orte'), 'data-done'), 'true', 'Schritt Orte nicht erledigt (Handy)');
			const text = sichtbarerText(m);
			assert.match(text, /Wetter →/, 'mobiler Weiter-Knopf (Wetter →) fehlt/gesperrt bei einem Ort');
			assert.doesNotMatch(text, /Ort(e)? nötig/, 'mobil steht bei einem Ort noch „… Ort nötig"');
		}
	});

	test('Instanz: orteOk und orteContinueReady sind bei einem Ort wahr', async () => {
		const e = await vergleichEditor({
			stateOverride: { activeTab: 'orte', isMobileViewport: false, name: 'Dolomiten', pickedIds: ['loc-b'] },
			locations: ORTE
		});
		assert.equal(e.u.orteOk, true, 'orteOk bei einem Ort falsch (Untergrenze 2?)');
		assert.equal(e.u.orteContinueReady, true, 'orteContinueReady bei einem Ort falsch (Untergrenze 2?)');
	});
});

describe('AC-2: null Orte bleibt gesperrt, mit den neuen Texten', () => {
	test('ac2_null_orte_bleibt_gesperrt_mit_neuem_text', async () => {
		const { desktop, mobil } = teile(await renderEditor([], false));
		assert.equal(gesperrt(tagVon(desktop, 'compare-editor-tab-wetter')), true, 'Reiter Wetter ohne Ort nicht gesperrt');
		assert.match(tagVon(desktop, 'compare-editor-continue-wetter'), /\sdisabled(=|\s|>)/, 'Weiter ohne Ort nicht gesperrt');
		const sperre = attribut(tagVon(desktop, 'compare-editor-tab-wetter'), 'title') ?? '';
		assert.match(sperre, /erst einen Ort auswählen/, `Reiter-Sperre: ${sperre}`);
		assert.doesNotMatch(sperre, /2/, `Reiter-Sperre nennt noch „2": ${sperre}`);
		const dt = sichtbarerText(desktop);
		assert.match(dt, /mind\. einen Ort auswählen/, 'Desktop-Hinweis „mind. einen Ort auswählen" fehlt');
		assert.doesNotMatch(dt, /2 Orte/, 'Desktop nennt noch „2 Orte"');
		assert.doesNotMatch(sichtbarerText(mobil), /2 Orte/, 'Handy nennt noch „2 Orte"');
		assert.match(sichtbarerText(mobil), /noch 1 Ort nötig/, 'Handy: bei null Orten „noch 1 Ort nötig"');
	});
});

describe('AC-3: Zähler der Orte-Auswahl', () => {
	test('ac3_zaehler_ein_ort_passt', async () => {
		const Step2 = await lade('compare/steps/Step2Orte.svelte');
		const eins = renderKomponente(Step2, { locations: ORTE, groups: [], pickedIds: ['loc-a'] });
		const zEins = innen(eins, 'compare-step2-counter');
		assert.match(sichtbarerText(zEins), /passt/, `Zähler bei einem Ort: ${sichtbarerText(zEins)}`);
		assert.doesNotMatch(zEins, /g-warn-deep/, 'Zähler bei einem Ort trägt Warnfarbe');
		const keiner = renderKomponente(Step2, { locations: ORTE, groups: [], pickedIds: [] });
		const zNull = innen(keiner, 'compare-step2-counter');
		assert.match(sichtbarerText(zNull), /min\. 1 erforderlich/, `Zähler ohne Ort: ${sichtbarerText(zNull)}`);
		assert.match(zNull, /g-warn-deep/, 'Zähler ohne Ort ohne Warnfarbe');
		const dichtEins = renderKomponente(Step2, { locations: ORTE, groups: [], dense: true, pickedIds: ['loc-a'] });
		assert.match(sichtbarerText(innen(dichtEins, 'compare-step2-counter')), /passt/, 'dichter Zähler bei einem Ort');
		const dichtNull = renderKomponente(Step2, { locations: ORTE, groups: [], dense: true, pickedIds: [] });
		const dn = sichtbarerText(innen(dichtNull, 'compare-step2-counter'));
		assert.match(dn, /min\. 1(?!\d)/, `dichter Zähler ohne Ort: ${dn}`);
		assert.doesNotMatch(dn, /min\. 2/, 'dichter Zähler nennt noch „min. 2"');
	});
});

describe('AC-4: „Mit Standardwerten anlegen" ab einem Ort', () => {
	test('ac4_mit_standardwerten_anlegen_ab_einem_ort', async () => {
		const e = await vergleichEditor({
			stateOverride: { activeTab: 'vergleich', isMobileViewport: false, name: 'Solo', pickedIds: ['loc-b'] },
			locations: ORTE
		});
		// Standardwerte-Katalog geladen (kleiner Ersatz des Live-Katalogs; Quelle ist die Netzgrenze, nicht die Regel).
		e.u.standardwerteKatalog = [];
		derivedNeu(e);
		const knoepfe = knopfEinbettungen(e.ast);
		assert.ok(knoepfe.length >= 1, 'Editor bettet <StandardwerteSpeichernKnopf> nicht ein');
		assert.equal(Boolean(knopfAttribut(knoepfe[0], e, 'enabled')), true, 'Standardwerte-Knopf bei Name + einem Ort + Katalog nicht frei');
		await (knopfAttribut(knoepfe[0], e, 'onclick') as () => unknown)();
		await ruhe();
		const posts = netz.presetPosts();
		assert.equal(posts.length, 1, `erwartet genau EINEN POST, gesehen ${posts.length}`);
		assert.deepEqual(posts[0].koerper?.location_ids, ['loc-b'], 'location_ids enthält nicht genau den einen Ort');
	});
});

describe('AC-5: Einzahl in Status-Zeile und Startseite', () => {
	const preset = (n: number) => ({
		id: 'cp-3587',
		name: 'Solo',
		location_ids: ORTE.slice(0, n).map((o) => o.id),
		schedule: 'daily',
		letzter_versand: '2026-01-02T07:00:00Z',
		created_at: '2026-01-01T00:00:00Z'
	});
	async function werkzeuge() {
		const Row = (await import(pathToFileURL(path.join(FRONTEND, 'src/lib/components/molecules/CompareStatusRow.svelte')).href)).default;
		const { homeCompareTimeline } = await import(pathToFileURL(path.join(FRONTEND, 'src/routes/_home/cockpitHelpers.ts')).href);
		return { Row, homeCompareTimeline };
	}

	test('ac5_einzahl_status_zeile_und_startseite', async () => {
		const { Row, homeCompareTimeline } = await werkzeuge();
		const zeile = (n: number) => sichtbarerText(renderKomponente(Row, { preset: preset(n) }));
		assert.match(zeile(1), /(^|\s)1 Ort(\s|$)/, `Status-Zeile 1 Ort: ${zeile(1)}`);
		assert.doesNotMatch(zeile(1), /1 Orte/, 'Status-Zeile: „1 Orte"');
		assert.match(zeile(3), /(^|\s)3 Orte(\s|$)/, `Status-Zeile 3 Orte: ${zeile(3)}`);
		const eins = homeCompareTimeline(preset(1), null);
		assert.ok(eins.length > 0, 'Messaufbau: homeCompareTimeline liefert keine Zeile');
		assert.match(JSON.stringify(eins), /1 Ort(?!e)/, `Startseite 1 Ort: ${JSON.stringify(eins)}`);
		assert.doesNotMatch(JSON.stringify(eins), /1 Orte/, 'Startseite: „1 Orte"');
		assert.match(JSON.stringify(homeCompareTimeline(preset(3), null)), /3 Orte/, 'Startseite 3 Orte');
	});

	test('ac5_en: „1 location" / „3 locations"', async () => {
		const { Row, homeCompareTimeline } = await werkzeuge();
		locale.set('en');
		const zeile = (n: number) => sichtbarerText(renderKomponente(Row, { preset: preset(n) }));
		assert.match(zeile(1), /1 location(?!s)/, `Status-Zeile EN: ${zeile(1)}`);
		assert.match(zeile(3), /3 locations/, `Status-Zeile EN 3: ${zeile(3)}`);
		assert.match(JSON.stringify(homeCompareTimeline(preset(1), null)), /1 location(?!s)/, 'Startseite EN 1 location');
	});
});

describe('AC-6: englische Texte', () => {
	test('ac6_en_texte', async () => {
		locale.set('en');
		const Step2 = await lade('compare/steps/Step2Orte.svelte');
		const { desktop, mobil } = teile(await renderEditor([], false));
		assert.match(sichtbarerText(desktop), /select at least one location/, 'EN-Hinweis „select at least one location" fehlt');
		assert.match(attribut(tagVon(desktop, 'compare-editor-tab-wetter'), 'title') ?? '', /select a location first/, 'EN-Reiter-Sperre fehlt');
		assert.match(
			sichtbarerText(innen(renderKomponente(Step2, { locations: ORTE, groups: [], pickedIds: [] }), 'compare-step2-counter')),
			/min\. 1 required/,
			'EN-Zähler „min. 1 required" fehlt'
		);
		assert.doesNotMatch(sichtbarerText(mobil), /\b2 locations\b/, 'EN nennt noch „2 locations"');
	});
});
