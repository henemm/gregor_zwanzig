// TDD RED — Issue #3639 (S6c, Epic #2791): der Bereich heißt in Anlege-Assistent, Menü, Liste,
// Hub-Kopf und Startseite „Orte“ (EN „Locations“), nicht mehr „Vergleich“/„Orts-Vergleich“.
// Spec: docs/specs/modules/feat_3639_orte_namen_oberflaeche.md (AC-1..AC-4, Test Plan)
//
// Echte Komponenten, serverseitig gerendert (svelte/server) über die vorhandenen Prüfstände —
// kein Mock, keine nachgebauten Kopien. Erwartete Texte sind feste Literale aus der Spec,
// nie aus dem Katalog gelesen (sonst wäre der Test tautologisch).
//
// Renderbarkeit (Begründung der Wahl der Komponente):
//   * Orte-Liste: echte `routes/compare/+page.svelte` mit leerer Liste (Prüfstand f3HomeListenSsr).
//   * Menü: echtes `+layout.svelte` (Sidebar + BottomNav, Prüfstand f4KontoAdminNavSsr).
//   * Startseite: die kleinste echte Komponente, die den Knopf zeigt, ist `EmptyKachel.svelte`
//     (Willkommen-Karte); die ganze Startseite braucht Cockpit-Daten ohne Mehrwert für AC-4.
//   * „＋ Hinzufügen“ (`vergleich.orte.zum_vergleich`) steht im Step2Orte nur im Zustand
//     „Ort erkannt“ (interner `preview`-Zustand, per SSR nicht erreichbar); er wird deshalb
//     im Katalogtest (ac1_katalog_de_en) belegt. „Ausgewählt · n“ (`im_vergleich`) steht
//     immer im gerenderten Editor.
//
// RED HEUTE: Kataloge tragen noch „Vergleich“/„Orts-Vergleich“/„comparison“.
//
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types \
//     --experimental-test-module-mocks --test src/lib/i18n/__tests__/orte_bereichsname_oberflaeche_3639.test.ts

import { test, describe, afterEach } from 'node:test';
import assert from 'node:assert/strict';
import { de } from '../messages/de/index.ts';
import { en } from '../messages/en/index.ts';
import { trFor } from '../index.ts';
import { lade, renderKomponente, sichtbarerText, innen } from '../../components/shared/__tests__/infoboxSsr.ts';
import { locale, navRendern, layoutDaten } from '../../../routes/__tests__/f4KontoAdminNavSsr.ts';
import { seiteRendern, mitApi, archivApi, archivLoad, cookiesFuer } from '../../../routes/__tests__/f3HomeListenSsr.ts';
import { render, ohneKommentare, teilbaum, ladeKomponente, EMPTY_KACHEL_DATEI } from '../../../routes/__tests__/onboardingSsr.ts';

afterEach(() => locale.set('de'));

type Lang = 'de' | 'en';
const KAT: Record<Lang, Record<string, string>> = { de: de as Record<string, string>, en: en as Record<string, string> };

/** Sollwerte aus Spec „Implementation Details“. */
const SOLL: Record<string, { de: string; en: string }> = {
	'vergleich.anlegen.reiter': { de: 'Name', en: 'Name' },
	'vergleich.anlegen.sperre_orte': { de: 'erst Namen vergeben', en: 'enter a name first' },
	'vergleich.neu.neuer_vergleich': { de: 'Neues Orte-Abo', en: 'New locations subscription' },
	'vergleich.neu.name': { de: 'Name des Orte-Abos', en: 'Name of the locations subscription' },
	'vergleich.orte.zum_vergleich': { de: '＋ Hinzufügen', en: '＋ Add' },
	'vergleich.orte.im_vergleich': { de: 'Ausgewählt · {anzahl}', en: 'Selected · {anzahl}' },
	'listen.vergleiche.titel': { de: 'Orte', en: 'Locations' },
	'nav.hauptmenue.vergleich': { de: 'Orte', en: 'Locations' },
	'nav.unten.vergleich': { de: 'Orte', en: 'Locations' },
	'onboarding.willkommen.neuer_vergleich': { de: '+ Neues Orte-Abo', en: '+ New locations subscription' }
};

const ALT = /vergleich|comparison/i;
const alterTreffer = (t: string) => t.match(/.{0,40}(vergleich|comparison).{0,40}/i)?.[0];

describe('AC-1..AC-4 Katalog', () => {
	test('ac1_katalog_de_en: zehn Schlüssel haben die neuen Werte, keiner nennt „Vergleich“/„comparison“', () => {
		for (const [key, soll] of Object.entries(SOLL)) {
			for (const lang of ['de', 'en'] as const) {
				assert.equal(KAT[lang][key], soll[lang], `${key} (${lang})`);
				assert.doesNotMatch(KAT[lang][key], ALT, `${key} (${lang}) nennt noch den alten Bereichsnamen`);
			}
		}
	});
});

describe('AC-3 Anlege-Assistent (echter CompareNewEditor)', () => {
	const editor = async (lang: Lang, activeTab: 'vergleich' | 'orte') => {
		locale.set(lang);
		const Editor = await lade('compare-new/CompareNewEditor.svelte');
		const html = renderKomponente(Editor, {
			locations: [
				{ id: 'loc-a', name: 'Alpbach', lat: 47.4, lon: 11.9 },
				{ id: 'loc-b', name: 'Brixen', lat: 46.7, lon: 11.6 }
			],
			stateOverride: { activeTab, isMobileViewport: false, name: '', pickedIds: ['loc-a', 'loc-b'] }
		});
		return { text: sichtbarerText(html), html };
	};

	for (const [lang, neu, reiter, sperre, orte, ausgewaehlt] of [
		['de', 'Neues Orte-Abo', 'Name', 'erst Namen vergeben', 'Orte', 'Ausgewählt · 2'],
		['en', 'New locations subscription', 'Name', 'enter a name first', 'Locations', 'Selected · 2']
	] as const) {
		test(`ac2_anlegen_gerendert (${lang}): Eyebrow, Reiter, Sperrhinweis, Spaltenkopf, Brotkrumen, kein „Vergleich“`, async () => {
			const { text: t, html: rohHtml } = await editor(lang, 'vergleich');
			assert.ok(t.includes(neu), `„${neu}“ fehlt: ${t.slice(0, 400)}`);
			assert.ok(t.includes(reiter), `Reiter „${reiter}“ fehlt`);
			// Der Sperrhinweis steht im title der gesperrten Reiter (AnlegeReiter.svelte), nicht im Fliesstext.
			assert.ok(rohHtml.includes(sperre), `Sperrhinweis „${sperre}“ fehlt im Reiter-Titel`);
			assert.ok(t.includes(orte), `Brotkrumen-Elternteil „${orte}“ fehlt`);
			assert.doesNotMatch(t, ALT, `alter Bereichsname im sichtbaren Text: ${alterTreffer(t)}`);
			const { text: o } = await editor(lang, 'orte');
			assert.ok(o.includes(ausgewaehlt), `Spaltenkopf „${ausgewaehlt}“ fehlt: ${o.slice(0, 400)}`);
			assert.doesNotMatch(o, ALT, `alter Bereichsname im Orte-Schritt: ${alterTreffer(o)}`);
		});
	}
});

describe('AC-2 Liste und Hub-Kopf', () => {
	for (const [lang, titel] of [
		['de', 'Orte'],
		['en', 'Locations']
	] as const) {
		test(`ac2_liste_und_hub_gerendert (${lang}): Überschrift der Liste und Brotkrumen-Elternteil des HubKopf`, async () => {
			locale.set(lang);
			const liste = seiteRendern('compare', { presets: [], profile: null });
			const h1 = /<h1\b[^>]*>([\s\S]*?)<\/h1>/.exec(liste);
			assert.ok(h1, 'Messaufbau: keine h1 in der Orte-Liste');
			assert.equal(sichtbarerText(h1[1]), titel, 'Überschrift der Orte-Liste');

			const HubKopf = await lade('shared/hub-kopf/HubKopf.svelte');
			locale.set(lang);
			const kopf = renderKomponente(HubKopf, {
				context: 'vergleich',
				// Elternteil wie die Hub-Seite (compare/[id]) ihn setzt: Katalogtext von aktionen.kopf.eltern_orte
				parent: { label: trFor(lang, 'aktionen.kopf.eltern_orte' as never), href: '/compare' },
				crumb: 'Dolomiten Süd',
				sendLabel: 'x',
				onSend: () => {},
				sendMode: 'senden',
				onSetup: () => {},
				actions: [],
				onSelect: () => {},
				mobil: false,
				onSheetOpen: () => {},
				name: 'Dolomiten Süd',
				region: '',
				profile: 'trekking',
				profileOptions: [{ value: 'trekking', label: 'Trekking' }],
				profileLabel: 'Trekking',
				regionMaxLength: 60,
				testidPrefix: 'kopf',
				titleSize: 38,
				onSaveField: async () => {}
			});
			const krume = sichtbarerText(innen(kopf, 'hub-kopf-breadcrumb'));
			assert.ok(krume.startsWith(titel), `Brotkrumen-Elternteil „${titel}“ erwartet, ist: ${krume}`);
			assert.doesNotMatch(krume, ALT);
		});
	}
});

describe('AC-1 Menü (echtes Layout: Sidebar + Handy-Leiste)', () => {
	for (const [lang, titel] of [
		['de', 'Orte'],
		['en', 'Locations']
	] as const) {
		test(`ac1_menue_gerendert (${lang}): Hauptmenü und Handy-Leiste heißen „${titel}“`, () => {
			navRendern(layoutDaten('de'));
			const h = navRendern(layoutDaten(lang));
			const sb = teilbaum(h, 'desktop-sidebar')!;
			const punkte = [...sb.matchAll(/<span style="flex: 1;">([^<]*)<\/span>/g)].map((m) => m[1].trim());
			assert.ok(punkte.includes(titel), `Hauptmenü ohne „${titel}“: ${punkte.join(' | ')}`);
			const leiste = teilbaum(h, 'bottom-nav')!;
			const labels = [...leiste.matchAll(/<span class="bottom-nav__label[^"]*">([^<]*)<\/span>/g)].map((m) => m[1].trim());
			assert.ok(labels.includes(titel), `Handy-Leiste ohne „${titel}“: ${labels.join(' | ')}`);
		});
	}
});

describe('AC-4 Startseite (Willkommen-Karte)', () => {
	for (const [lang, knopf] of [
		['de', '+ Neues Orte-Abo'],
		['en', '+ New locations subscription']
	] as const) {
		test(`ac4_startseite (${lang}): Anlege-Knopf der Orte`, async () => {
			locale.set(lang);
			const EmptyKachel = await ladeKomponente(EMPTY_KACHEL_DATEI);
			const h = ohneKommentare(render(EmptyKachel as never, { props: { willkommen: true } as never }).body);
			const t = sichtbarerText(h);
			assert.ok(t.includes(knopf), `„${knopf}“ fehlt: ${t}`);
			// Der Beschreibungstext der Karte („Ortsvergleichen“) ist Hilfetext und nicht Teil dieser Scheibe.
		});
	}
});

describe('AC-5 Listen- und Archivtexte', () => {
	const EXAKT: Record<string, { de: string; en: string }> = {
		'listen.vergleiche.eyebrow': { de: 'Workspace · Orte', en: 'Workspace · Locations' },
		'listen.archiv.vergleiche': { de: 'Orte', en: 'Locations' },
		'listen.typ.vergleich': { de: 'Orte', en: 'Locations' },
		'listen.leer.vergleich': { de: 'Noch keine Orte-Abos angelegt.', en: 'No locations subscriptions yet.' },
		'listen.leer.vergleich_suche': {
			de: 'Keine Orte-Abos für »{suche}« gefunden.',
			en: 'No locations subscriptions found for »{suche}«.'
		},
		'listen.zaehler.vergleiche': { de: '{gefiltert} von {gesamt} Orte-Abos', en: '{gefiltert} of {gesamt} locations subscriptions' },
		'listen.dialog.vergleich_loeschen': { de: 'Orte-Abo löschen?', en: 'Delete locations subscription?' }
	};
	const TEIL: Record<string, { de: string; en: string }> = {
		'listen.vergleiche.intro': {
			de: 'Einmal eingerichtet, läuft jedes Orte-Abo, bis du es stoppst.',
			en: 'Once set up, each locations subscription runs until you stop it.'
		},
		'listen.archiv.intro': { de: 'Abgelegte Trips und Orte-Abos.', en: 'Stored trips and locations subscriptions.' }
	};

	test('ac5_liste_texte katalog: neun Schlüssel DE/EN, kein „Vergleich“/„comparison“', () => {
		for (const lang of ['de', 'en'] as const) {
			for (const [key, soll] of Object.entries(EXAKT)) {
				assert.equal(KAT[lang][key], soll[lang], `${key} (${lang})`);
				assert.doesNotMatch(KAT[lang][key], ALT, `${key} (${lang})`);
			}
			for (const [key, soll] of Object.entries(TEIL)) {
				assert.ok(KAT[lang][key].includes(soll[lang]), `${key} (${lang}) ohne „${soll[lang]}“: ${KAT[lang][key]}`);
				assert.doesNotMatch(KAT[lang][key], ALT, `${key} (${lang}) nennt alten Bereichsnamen`);
			}
		}
	});

	for (const [lang, kopf, leer, intro] of [
		['de', 'Workspace · Orte', 'Noch keine Orte-Abos angelegt.', 'Einmal eingerichtet, läuft jedes Orte-Abo, bis du es stoppst.'],
		['en', 'Workspace · Locations', 'No locations subscriptions yet.', 'Once set up, each locations subscription runs until you stop it.']
	] as const) {
		test(`ac5_liste_texte orte_liste (${lang}): Kopfzeile, Einleitung, Leertext der leeren Orte-Liste`, () => {
			locale.set(lang);
			const t = sichtbarerText(seiteRendern('compare', { presets: [], profile: null }));
			assert.ok(t.includes(kopf), `Kopfzeile „${kopf}“ fehlt: ${t.slice(0, 300)}`);
			assert.ok(t.includes(intro), `Einleitung „${intro}“ fehlt`);
			assert.ok(t.includes(leer), `Leertext „${leer}“ fehlt`);
			assert.doesNotMatch(t, ALT, `alter Bereichsname: ${alterTreffer(t)}`);
		});
	}

	for (const [lang, intro, reiter] of [
		['de', 'Abgelegte Trips und Orte-Abos.', 'Orte'],
		['en', 'Stored trips and locations subscriptions.', 'Locations']
	] as const) {
		test(`ac5_liste_texte archiv (${lang}): Einleitung, Reiter, Typ-Spalte`, async () => {
			locale.set(lang);
			const api = archivApi('x', 2, 2);
			const data = (await mitApi({ S: { '/api/trips': api.trips, '/api/compare/presets': api.presets } }, () =>
				archivLoad({ cookies: cookiesFuer('S'), locals: { userId: 'golden-de', lang } } as never)
			)) as Record<string, unknown>;
			locale.set(lang);
			const t = sichtbarerText(seiteRendern('archiv', data));
			assert.ok(t.includes(intro), `Einleitung „${intro}“ fehlt: ${t.slice(0, 400)}`);
			assert.ok(t.includes(reiter), `Reiter „${reiter}“ fehlt`);
			// Name des Test-Eintrags („Vergleich x“) ist Nutzerdaten-Fixture, nicht Oberfläche.
			const ohneFixture = t.replace(/Vergleich x/g, '');
			assert.doesNotMatch(ohneFixture, ALT, `alter Bereichsname: ${alterTreffer(ohneFixture)}`);
		});
	}
});
