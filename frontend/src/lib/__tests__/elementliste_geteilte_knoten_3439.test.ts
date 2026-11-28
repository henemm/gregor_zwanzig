// Issue #3439 (AC-1) — Elementlisten-Abgleich: geteilte Textknoten. Ein Soll-Element wie „Trips /“ oder
// „▾ 1 Abweichung“ (Muster `▾ {zahl} Abweichung`) steht live in 2–3 direkt benachbarten Textblöcken desselben
// Abschnitts („Trips“ + „/“, „▾“ + „1 Abweichung“). Der Abgleich wertet die Verkettung (mit Leerzeichen) als EINEN
// Treffer, die verbrauchten Blöcke erscheinen nicht zusätzlich als Zusatztext. Vertauscht, Lücke, fehlender
// Block, mehr als 3 Blöcke oder Einzelblock-Treffer: bisherige Bewertung, nichts wird maskiert.
// Reine Logik (echte Abgleich-Funktionen, kein Mock, kein Browser).
// Spec: docs/specs/modules/feat_3439_abgleich_freigaben.md (AC-1)
//
//   cd frontend && npm test -- src/lib/__tests__/elementliste_geteilte_knoten_3439.test.ts
import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { bewerteAbschnitt, findeZusaetzliche, type ListenElement, type Sprache } from '../../../e2e/elementliste_abgleich_logik.ts';

const el = (id: string, ordnung: number, text_de: string, extra: Partial<ListenElement> = {}): ListenElement => ({
	id,
	ctx: 'trip',
	reiter: 'wetter',
	zustand: 'normal',
	segment: null,
	abschnitt: 'kopf',
	ordnung,
	rolle: 'text',
	text_de,
	muster: null,
	i18n_key: null,
	text_en: null,
	luecke: false,
	...extra
});

// Soll wie in docs/context/einstellungen_neu/elementliste.json (Kopf und Vorlagenkarte).
const TRIPS = el('trips', 1, 'Trips /', { i18n_key: 'listen.trips.titel', text_en: 'Trips /' });
const ORTE = el('orte', 1, 'Orte /', { ctx: 'orte', i18n_key: 'aktionen.kopf.eltern_orte', text_en: 'Locations /' });
const NAME = el('name', 2, 'GR221 Mallorca', { muster: 'GR{zahl} Mallorca', text_en: 'GR{zahl} Mallorca', sprachneutral: true });
const ABWEICHUNG = el('abw', 1, '▾ 1 Abweichung', { abschnitt: 'vorlage', rolle: 'knopf', muster: '▾ {zahl} Abweichung' });
const UNVERAENDERT = el('unv', 1, '▾ unverändert', { ctx: 'orte', abschnitt: 'vorlage', rolle: 'knopf' });
const VIER = el('vier', 1, 'Eins zwei drei vier');

const hin = (liste: ListenElement[], texte: string[], abschnitt = 'kopf', sprache: Sprache = 'de') =>
	bewerteAbschnitt(liste, { marker: true, texte }, sprache, abschnitt);
const zusatz = (liste: ListenElement[], texte: string[], ctx = 'trip', sprache: Sprache = 'de') =>
	findeZusaetzliche({ ctx, reiter: 'wetter', texte }, liste, [], [], sprache).map((z) => z.text);

describe('AC-1 Positiv: Soll über 2–3 benachbarte Blöcke ist EIN Treffer', () => {
	test('„Trips /“ live als „Trips“ + „/“ ⇒ gefunden', () => {
		const r = hin([TRIPS], ['Trips', '/']);
		assert.equal(r.get('trips')?.status, 'gefunden', `AC-1: „Trips“ + „/“ nicht als „Trips /“ erkannt: ${JSON.stringify(r.get('trips'))}`);
	});
	test('„Trips /“ aus 2 Blöcken: verbrauchte Blöcke sind kein Zusatztext', () => {
		const z = zusatz([TRIPS], ['Trips', '/']);
		assert.deepEqual(z, [], `AC-1: verbrauchte Blöcke erscheinen als zusätzlich: ${JSON.stringify(z)}`);
	});
	test('Treffer aus 2 Blöcken rückt den Cursor vor: Folge-Element in Reihenfolge gefunden', () => {
		const r = hin([TRIPS, NAME], ['Trips', '/', 'GR221 Mallorca']);
		assert.equal(r.get('trips')?.status, 'gefunden', `AC-1: ${JSON.stringify(r.get('trips'))}`);
		assert.equal(r.get('name')?.status, 'gefunden', `AC-1: Folge-Element nach geteiltem Knoten: ${JSON.stringify(r.get('name'))}`);
	});
	test('Muster „▾ {zahl} Abweichung“ live als „▾“ + „1 Abweichung“ ⇒ gefunden, kein Zusatztext', () => {
		const r = hin([ABWEICHUNG], ['▾', '1 Abweichung'], 'vorlage');
		assert.equal(r.get('abw')?.status, 'gefunden', `AC-1: ${JSON.stringify(r.get('abw'))}`);
		const z = zusatz([ABWEICHUNG], ['▾', '1 Abweichung']);
		assert.deepEqual(z, [], `AC-1: „▾“/„1 Abweichung“ erscheinen als zusätzlich: ${JSON.stringify(z)}`);
	});
	test('Muster „▾ {zahl} Abweichung“ über 3 Blöcke („▾“ + „1“ + „Abweichung“) ⇒ gefunden, kein Zusatztext', () => {
		const r = hin([ABWEICHUNG], ['▾', '1', 'Abweichung'], 'vorlage');
		assert.equal(r.get('abw')?.status, 'gefunden', `AC-1: drei Blöcke nicht zusammengeführt: ${JSON.stringify(r.get('abw'))}`);
		const z = zusatz([ABWEICHUNG], ['▾', '1', 'Abweichung']);
		assert.deepEqual(z, [], `AC-1: drei verbrauchte Blöcke erscheinen als zusätzlich: ${JSON.stringify(z)}`);
	});
	test('„▾ unverändert“ (Orte) live als „▾“ + „unverändert“ ⇒ gefunden, kein Zusatztext', () => {
		const r = hin([UNVERAENDERT], ['▾', 'unverändert'], 'vorlage');
		assert.equal(r.get('unv')?.status, 'gefunden', `AC-1: ${JSON.stringify(r.get('unv'))}`);
		const z = zusatz([UNVERAENDERT], ['▾', 'unverändert'], 'orte');
		assert.deepEqual(z, [], `AC-1: ${JSON.stringify(z)}`);
	});
	test('EN: „Locations /“ live als „Locations“ + „/“ ⇒ gefunden, kein Zusatztext', () => {
		const r = hin([ORTE], ['Locations', '/'], 'kopf', 'en');
		assert.equal(r.get('orte')?.status, 'gefunden', `AC-1 (EN): ${JSON.stringify(r.get('orte'))}`);
		const z = zusatz([ORTE], ['Locations', '/'], 'orte', 'en');
		assert.deepEqual(z, [], `AC-1 (EN): ${JSON.stringify(z)}`);
	});
});

describe('AC-1 Negativ: bisherige Bewertung, nichts wird maskiert', () => {
	test('vertauschte Reihenfolge („/“ + „Trips“) bleibt abweichend, beide Blöcke zusätzlich', () => {
		assert.equal(hin([TRIPS], ['/', 'Trips']).get('trips')?.status, 'abweichend');
		assert.deepEqual(zusatz([TRIPS], ['/', 'Trips']).sort(), ['/', 'Trips']);
	});
	test('Lücke dazwischen („Trips“, „X“, „/“) bleibt abweichend, Blöcke zusätzlich', () => {
		assert.equal(hin([TRIPS], ['Trips', 'X', '/']).get('trips')?.status, 'abweichend');
		const z = zusatz([TRIPS], ['Trips', 'X', '/']);
		assert.ok(z.includes('Trips') && z.includes('/'), JSON.stringify(z));
	});
	test('fehlender Block (nur „Trips“) bleibt abweichend und zusätzlich', () => {
		assert.equal(hin([TRIPS], ['Trips']).get('trips')?.status, 'abweichend');
		assert.deepEqual(zusatz([TRIPS], ['Trips']), ['Trips']);
	});
	test('Verkettung nicht exakt („Trips“ + „/ mehr“) bleibt abweichend', () => {
		assert.equal(hin([TRIPS], ['Trips', '/ mehr']).get('trips')?.status, 'abweichend');
		assert.equal(zusatz([TRIPS], ['Trips', '/ mehr']).length, 2);
	});
	test('mehr als 3 Blöcke („Eins“ + „zwei“ + „drei“ + „vier“) bleibt abweichend, alle zusätzlich', () => {
		const texte = ['Eins', 'zwei', 'drei', 'vier'];
		assert.equal(hin([VIER], texte).get('vier')?.status, 'abweichend');
		assert.deepEqual(zusatz([VIER], texte).sort(), [...texte].sort());
	});
	test('mehr als 3 Blöcke auch beim Muster („▾“ + „1“ + „2“ + „Abweichung“) bleibt abweichend', () => {
		const texte = ['▾', '1', '2', 'Abweichung'];
		assert.equal(hin([ABWEICHUNG], texte, 'vorlage').get('abw')?.status, 'abweichend');
	});
	test('Einzelblock-Vorrang: „Trips /“ als eigener Block ⇒ gefunden, „Trips“ und „/“ bleiben zusätzlich', () => {
		const texte = ['Trips /', 'Trips', '/'];
		assert.equal(hin([TRIPS], texte).get('trips')?.status, 'gefunden');
		const z = zusatz([TRIPS], texte);
		assert.ok(z.includes('Trips') && z.includes('/'), `Einzelblock trifft bereits, nichts darf maskiert werden: ${JSON.stringify(z)}`);
	});
});

// Fix-Loop 1 (Adversary F001): Lage des geteilten Knotens zum Cursor und Cursor-Vorschub hinter den LETZTEN Block.
describe('AC-1 Cursor: geteilter Knoten nur in Reihenfolge, Cursor hinter dem letzten verbrauchten Block', () => {
	const ALPHA = el('alpha', 1, 'Alpha');
	const TRIPS_2 = el('trips2', 2, 'Trips /', { i18n_key: 'listen.trips.titel', text_en: 'Trips /' });
	const SLASH = el('slash', 2, '/');
	test('geteilter Knoten VOR dem Cursor (Soll „Alpha“, „Trips /“; live „Trips“, „/“, „Alpha“) ⇒ „Reihenfolge im Abschnitt“', () => {
		const r = hin([ALPHA, TRIPS_2], ['Trips', '/', 'Alpha']);
		assert.equal(r.get('alpha')?.status, 'gefunden', JSON.stringify(r.get('alpha')));
		const t = r.get('trips2');
		assert.equal(t?.status, 'abweichend', `AC-1: geteilter Knoten vor dem Cursor darf kein Treffer sein: ${JSON.stringify(t)}`);
		assert.equal(t?.grund, 'Reihenfolge im Abschnitt', `AC-1: bisherige Bewertung „Reihenfolge im Abschnitt“ erwartet: ${JSON.stringify(t)}`);
	});
	test('zweites Vorkommen hinter dem Cursor wird genommen (live „Trips“, „/“, „Alpha“, „Trips“, „/“) ⇒ gefunden', () => {
		const r = hin([ALPHA, TRIPS_2], ['Trips', '/', 'Alpha', 'Trips', '/']);
		assert.equal(r.get('trips2')?.status, 'gefunden', `AC-1: Knoten hinter dem Cursor nicht erkannt: ${JSON.stringify(r.get('trips2'))}`);
	});
	test('Folge-Soll „/“ nach geteiltem Knoten „Trips“ + „/“ wird nicht aus dem verbrauchten Block gefunden', () => {
		const r = hin([TRIPS, SLASH], ['Trips', '/']);
		assert.equal(r.get('trips')?.status, 'gefunden', JSON.stringify(r.get('trips')));
		const s = r.get('slash');
		assert.equal(s?.status, 'abweichend', `AC-1: Cursor steht nicht hinter dem letzten verbrauchten Block: ${JSON.stringify(s)}`);
		assert.equal(s?.grund, 'Reihenfolge im Abschnitt', JSON.stringify(s));
	});
	test('Cursor nach 3-Block-Knoten steht hinter dem dritten Block (Folge-Soll „Abweichung“ nicht aus dem Knoten)', () => {
		const folge = el('folge', 2, 'Abweichung', { abschnitt: 'vorlage' });
		const r = hin([ABWEICHUNG, folge], ['▾', '1', 'Abweichung'], 'vorlage');
		assert.equal(r.get('abw')?.status, 'gefunden', JSON.stringify(r.get('abw')));
		assert.equal(r.get('folge')?.status, 'abweichend', `AC-1: Folge-Soll aus verbrauchtem Block gefunden: ${JSON.stringify(r.get('folge'))}`);
	});
	test('Folge-Soll hinter dem Knoten wird gefunden (live „Trips“, „/“, „/“) ⇒ beide gefunden', () => {
		const r = hin([TRIPS, SLASH], ['Trips', '/', '/']);
		assert.equal(r.get('trips')?.status, 'gefunden', JSON.stringify(r.get('trips')));
		assert.equal(r.get('slash')?.status, 'gefunden', JSON.stringify(r.get('slash')));
	});
});
