// Issue #3976: neue Orte starten mit der Auswahl der Vorlage — angezeigt UND gespeichert.
// Spec: docs/specs/fast/fix-3976-orte-anlegen-vorlage.md (AC-1 bis AC-6; AC-7 nur auf Staging)
//
// Gemessen dort, wo es WIRKT: die ECHTEN Instanz-Skripte von CompareNewEditor.svelte (samt onMount,
// Vorbelegungs-Effekt und Klick-Handlern aus dem Markup) und WetterTabInhalt.svelte, verbunden wie im
// Markup. `wetterAbo` wird im Messaufbau bei JEDEM Zugriff neu berechnet; der Browser haelt es dagegen als
// $derived fest, bis sich ein gelesener Wert aendert. Wo das zaehlt (Katalog fehlt beim Oeffnen), haelt der
// Test das Objekt selbst fest (`aboFesthalten`). Ersetzt ist nur das Netz (`fetch`): Katalog,
// Vorlagen und Ampel-Aufloesung sind die echten Antworten des Python-Kerns.
//
//   cd frontend && npm test -- src/lib/components/compare-new/__tests__/orte_anlegen_vorlage_3976.test.ts

import { test, describe, before, after, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { umgebungFuer, effekteVon, findeKomponenten, attributAusdruck, ohneTypen, werte, type Knoten } from '../../shared/__tests__/svelteInstanzPruefstand.ts';
import { derivedNeu, knopfAttribut, knopfEinbettungen, mountenUndWarten, ruhe } from '../../shared/__tests__/standardwerteEditorPruefstand.ts';
import { vergleichEditor, MATCH_MEDIA, type VergleichEditor } from '../../shared/__tests__/compareNeuEditorPruefstand.ts';
import { liveVergleichsKatalog, vorlagenAuswahlVergleich, wetterLadeAntwort } from '../../shared/wetter-tab/__tests__/wetterTabDaten.ts';
import * as Z from '../../shared/wetter-tab/wetterZustand.ts';
import { locale } from '../../../i18n/index.ts';

const HIER = dirname(fileURLToPath(import.meta.url));
const WETTER_TAB = join(HIER, '..', '..', 'organisms', 'wetter-tab', 'WetterTabInhalt.svelte');

type Eintrag = { metric_id: string; aggregation: string };
type KatalogZeile = Eintrag & { key: string };
const KATALOG = liveVergleichsKatalog() as { metrics: KatalogZeile[]; default_order: string[] };
const KATALOG_IDS = new Set(KATALOG.metrics.map((m) => m.metric_id));
/** Soll „alle Groessen“: jede Zeile des Katalogs in der Standardfolge der Mail. */
const ALLE: Eintrag[] = KATALOG.default_order.map((key) => {
	const m = KATALOG.metrics.find((x) => x.key === key)!;
	return { metric_id: m.metric_id, aggregation: m.aggregation };
});
/** Soll „Vorlage“: eingeschaltete Groessen der Vorlage, die ein Orte-Briefing ausgeben kann. */
const vorlagenGroessen = (id: string): string[] => [...new Set(vorlagenAuswahlVergleich(id).map((m) => m.metric_id))];

// ── Netz ─────────────────────────────────────────────────────────────────────
let kaputt = new Set<string>();
/** Haelt den Abruf der Vorlagen an, bis der Test ihn freigibt. */
let vorlagenWarten: Promise<void> | null = null;
let posts: Knoten[] = [];
/** Dieses Objekt liefert der Groessen-Katalog (der Lader haelt es je Sprache fest). */
const katalogAntwort = liveVergleichsKatalog() as Knoten;
let vorherFetch: typeof globalThis.fetch;
const json = (x: unknown, status = 200) => new Response(JSON.stringify(x), { status, headers: { 'content-type': 'application/json' } });
before(() => {
	vorherFetch = globalThis.fetch;
	globalThis.fetch = (async (input: unknown, init?: { method?: string; body?: unknown }) => {
		const pfad = new URL(String(input), 'http://gz.invalid').pathname;
		if (pfad === '/api/templates' && vorlagenWarten) await vorlagenWarten;
		if (kaputt.has(pfad)) return json({ detail: 'kaputt' }, 503);
		if (pfad === '/api/compare/presets' && init?.method === 'POST') {
			posts.push(JSON.parse(String(init.body)) as Knoten);
			return json({ id: 'neu-3976' }, 201);
		}
		if (pfad === '/api/compare/metrics') return Object.assign(json({}), { json: async () => katalogAntwort });
		const antwort = await wetterLadeAntwort(pfad, init?.body ? JSON.parse(String(init.body)) : undefined);
		return antwort === undefined ? json({}, 404) : json(antwort);
	}) as typeof globalThis.fetch;
});
after(() => {
	globalThis.fetch = vorherFetch;
	locale.set('de');
});
beforeEach(() => {
	kaputt = new Set();
	vorlagenWarten = null;
	posts = [];
});

// ── Editor und Reiter ────────────────────────────────────────────────────────
const ORTE = ['loc-a', 'loc-b'].map((id) => ({ id, name: id, lat: 0, lon: 0 }));

async function neuerEditor(opts: { vorlage?: Knoten; mobil?: boolean } = {}): Promise<VergleichEditor> {
	const mobil = !!opts.mobil;
	const e = await vergleichEditor({
		stateOverride: { isMobileViewport: mobil, name: 'Test 3976', pickedIds: ['loc-a', 'loc-b'] },
		vorlage: opts.vorlage ?? null,
		locations: ORTE,
		extra: { window: { matchMedia: () => ({ ...MATCH_MEDIA.matchMedia(), matches: mobil }) }, vorlageId: opts.vorlage ? 'allgemein' : null }
	});
	const decl = (e.ast.instance.content.body as Knoten[])
		.filter((s) => s.type === 'VariableDeclaration')
		.flatMap((s) => s.declarations as Knoten[])
		.find((d) => d.id?.name === 'wetterAbo');
	assert.ok(decl, 'Messaufbau: wetterAbo fehlt im Editor');
	Object.defineProperty(e.u, 'wetterAbo', { configurable: true, get: () => werte(ohneTypen(e.quelle, decl.init), e.u), set() {} });
	await mountenUndWarten(e);
	derivedNeu(e);
	return e;
}

/** Wie $derived ohne geaenderte Abhaengigkeit: einmal ausgewertet, danach immer dasselbe Objekt. */
function aboFesthalten(e: VergleichEditor): void {
	Object.defineProperty(e.u, 'wetterAbo', { configurable: true, value: e.u.wetterAbo });
}

/** Schrittwechsel wie per Klick auf den Reiter; danach laeuft der Vorbelegungs-Effekt. */
async function schritt(e: VergleichEditor, id: string): Promise<void> {
	e.u.switchTab(id);
	assert.equal(e.u.activeTab, id, `Messaufbau: Schritt ${id} ist gesperrt`);
	for (const fn of effekteVon(e.ast, e.quelle, e.u, 'vergleichVorbelegung')) fn();
	await ruhe();
	derivedNeu(e);
}

/** Reiter Wetter, eingebettet wie im Markup (Computer = erste, Handy = zweite Einbettung). */
async function reiterMontieren(e: VergleichEditor): Promise<Knoten> {
	const einbettungen = findeKomponenten(e.ast, 'WetterTab');
	assert.equal(einbettungen.length, 2, 'Messaufbau: Computer und Handy');
	const tab = einbettungen[e.u.isMobileViewport ? 1 : 0];
	const attr = (n: string) => attributAusdruck(tab, e.quelle, n)!;
	const { u } = await umgebungFuer(
		WETTER_TAB,
		{
			context: 'vergleich', createMode: werte(attr('createMode'), e.u), onAnlegeStand: werte(attr('onAnlegeStand'), e.u),
			trip: undefined, saveController: undefined, enqueueHubWrite: undefined, onTripUpdate: undefined, onCompareUpdate: undefined
		},
		{ jsAlsTs: true }
	);
	Object.defineProperty(u, 'preset', { configurable: true, get: () => werte(attr('preset'), e.u) });
	await u.laden();
	await ruhe();
	return u;
}
async function wetterBesuchen(e: VergleichEditor): Promise<Knoten> {
	await schritt(e, 'wetter');
	const wt = await reiterMontieren(e);
	assert.equal(wt.phase, 'bereit', 'Messaufbau: Reiter Wetter hat nicht geladen');
	return wt;
}
const abweichungen = (wt: Knoten) => Z.abweichungenVon(wt.stand, wt.daten.vorlagen, 'vergleich', wt.altSchluessel);

/** Klick auf „Mit Standardwerten speichern“ (Handler aus dem Markup, je Ansicht die eigene Einbettung). */
function standardwerteKlick(e: VergleichEditor): Promise<unknown> {
	derivedNeu(e);
	const knopf = knopfEinbettungen(e.ast)[e.u.isMobileViewport ? 1 : 0];
	assert.equal(knopfAttribut(knopf, e, 'enabled'), true, 'Knopf „Mit Standardwerten speichern“ ist nicht waehlbar');
	assert.equal(knopfAttribut(knopf, e, 'saving'), false, 'Knopf „Mit Standardwerten speichern“ haengt im Speichern');
	return (knopfAttribut(knopf, e, 'onclick') as () => Promise<unknown>)();
}
async function mitStandardwerten(e: VergleichEditor): Promise<void> {
	await standardwerteKlick(e);
	await ruhe();
}
/** Klick auf „Briefing aktivieren“ (im Schritt Zustellung). */
async function aktivieren(e: VergleichEditor): Promise<void> {
	await schritt(e, 'zustellung');
	assert.equal(e.u.canActivateNow, true, 'Messaufbau: „Briefing aktivieren“ ist gesperrt');
	await e.u.handleActivate();
	await ruhe();
}
const SPEICHERN = { 'Mit Standardwerten speichern': mitStandardwerten, 'Briefing aktivieren': aktivieren };
function einPost(): Knoten {
	assert.equal(posts.length, 1, `erwartet genau ein Speicherauftrag, gesehen ${posts.length}`);
	return posts[0];
}
const auswahlIm = (p: Knoten) => (p.display_config as Knoten).active_metrics as Eintrag[] | undefined;

function quelle(dc: Knoten, corridors?: Knoten[]): Knoten {
	return { id: 'q', name: 'Quelle', location_ids: ['loc-a', 'loc-b'], schedule: 'daily', profil: 'allgemein', empfaenger: [], display_config: dc, ...(corridors ? { corridors } : {}) };
}

// Muss als erster Test laufen: der Katalog (Zwischenspeicher je Sprache) darf noch nicht geladen sein.
describe('AC-4: Kopie ohne Auswahl, Katalog faellt beim Oeffnen aus', () => {
	test('Reiter laedt den Katalog danach selbst ⇒ alle Groessen, nicht die Vorlage', async () => {
		kaputt = new Set(['/api/compare/metrics']);
		const e = await neuerEditor({ vorlage: quelle({}) });
		assert.deepEqual(e.u.metrikKatalog, [], 'Messaufbau: Katalog war schon geladen');
		await schritt(e, 'wetter');
		aboFesthalten(e);
		const wt = await reiterMontieren(e);
		assert.equal(wt.phase, 'fehler', 'Messaufbau: Reiter muss den Fehler zeigen');
		kaputt.clear();
		await wt.laden(); // „Erneut laden“
		await ruhe();
		assert.equal(wt.phase, 'bereit');
		assert.deepEqual(new Set(wt.stand.auswahl), KATALOG_IDS, 'Kopie zeigt nicht alle Groessen der Quelle');
	});
});

describe('AC-1: Schritt Wetter ohne Eingabe zeigt die Vorlage unveraendert', () => {
	for (const mobil of [false, true]) {
		test(mobil ? 'Handy' : 'Computer', async () => {
			const e = await neuerEditor({ mobil });
			await schritt(e, 'wetter');
			assert.ok((e.u.wiz.corridors as unknown[]).length > 0, 'Messaufbau: Wertebereiche nicht vorbelegt');
			assert.equal(e.u.wiz.activeMetricKeys, null, 'Vorbelegung schreibt eine Auswahl');
			assert.equal(e.u.wetterAbo.display_config.active_metrics, undefined, 'Reiter bekommt eine Auswahl vorgegeben');
			const wt = await reiterMontieren(e);
			assert.equal(wt.stand.vorlageId, 'allgemein');
			assert.equal(abweichungen(wt), 0, `Vorlage meldet ${abweichungen(wt)} Abweichungen statt „unverändert“`);
			const soll = vorlagenGroessen('allgemein');
			assert.ok(soll.length > 0 && soll.length < KATALOG_IDS.size, 'Messaufbau: Vorlage muss kleiner sein als „alle Groessen“');
			assert.deepEqual([...wt.stand.auswahl].sort(), [...soll].sort());
		});
	}
});

describe('AC-2: „Mit Standardwerten speichern“ gleich dem unveraenderten Besuch', () => {
	async function nachBesuch(): Promise<Knoten> {
		const e = await neuerEditor();
		await wetterBesuchen(e);
		await aktivieren(e);
		const p = einPost();
		posts = [];
		return p;
	}

	for (const mobil of [false, true]) {
		test(`${mobil ? 'Handy' : 'Computer'}: ganzer Speicherauftrag gleich, Auswahl ausdruecklich die der Vorlage`, async () => {
			const ref = await nachBesuch();
			await mitStandardwerten(await neuerEditor({ mobil }));
			const p = einPost();
			assert.deepEqual(auswahlIm(p), vorlagenAuswahlVergleich('allgemein'), 'Auswahl der Vorlage fehlt im Speicherauftrag');
			assert.deepEqual(p, ref);
		});
	}

	test('Doppelklick legt ein Abo an', async () => {
		const e = await neuerEditor();
		const klick = (knopfAttribut(knopfEinbettungen(e.ast)[0], e, 'onclick') as () => Promise<unknown>);
		await Promise.all([klick(), klick()]);
		await ruhe();
		einPost();
	});

	for (const [name, speichern] of Object.entries(SPEICHERN)) {
		test(`Schritt Wetter besucht, Reiter hat noch nichts gemeldet, „${name}“ ⇒ trotzdem die Vorlage`, async () => {
			const ref = await nachBesuch();
			const e = await neuerEditor();
			await schritt(e, 'wetter');
			await speichern(e);
			const auswahl = auswahlIm(einPost());
			assert.deepEqual(auswahl, vorlagenAuswahlVergleich('allgemein'));
			assert.deepEqual(auswahl, auswahlIm(ref));
		});
	}
});

describe('AC-3: eigene Auswahl bleibt und wird genau so gespeichert', () => {
	const AENDERUNGEN: Record<string, (wt: Knoten) => string[]> = {
		'eine Groesse entfernt': (wt) => {
			const soll = wt.stand.auswahl.slice(1);
			wt.entfernen(wt.stand.auswahl[0]);
			return soll;
		},
		'Vorlage Wassersport': (wt) => {
			wt.vorlageSetzen(Z.mitVorlage(wt.stand, 'wassersport', wt.daten.vorlagen, 'vergleich', wt.altSchluessel));
			return vorlagenGroessen('wassersport');
		},
		'alles entfernt': (wt) => {
			for (const id of [...wt.stand.auswahl]) wt.entfernen(id);
			return [];
		}
	};
	for (const [was, aendern] of Object.entries(AENDERUNGEN)) {
		for (const [name, speichern] of Object.entries(SPEICHERN)) {
			test(`${was}, zurueckgekehrt, „${name}“`, async () => {
				const e = await neuerEditor();
				const soll = aendern(await wetterBesuchen(e)).sort();
				await ruhe();
				await schritt(e, 'orte');
				const wt = await wetterBesuchen(e);
				assert.deepEqual([...wt.stand.auswahl].sort(), soll, 'nach der Rueckkehr nicht mehr angezeigt');
				await speichern(e);
				const p = einPost();
				assert.ok(Array.isArray(auswahlIm(p)), 'Speicherauftrag ohne Auswahl (= alle Groessen)');
				assert.deepEqual([...new Set(auswahlIm(p)!.map((m) => m.metric_id))].sort(), soll);
				assert.equal((p.display_config as Knoten).ampel.template, wt.stand.vorlageId);
			});
		}
	}
});

describe('AC-3: der Reiter meldet, waehrend der Knopf noch laedt', () => {
	test('gemeldete Auswahl UND gewaehlte Vorlage (Wassersport) gelten, nicht „Allgemein“', async () => {
		const e = await neuerEditor();
		const wt = await wetterBesuchen(e);
		wt.vorlageSetzen(Z.mitVorlage(wt.stand, 'wassersport', wt.daten.vorlagen, 'vergleich', wt.altSchluessel));
		await ruhe();
		const eigene = e.u.wetterAuswahl as Eintrag[];
		const meldung = { ...(e.u.wetterAbo as Knoten), display_config: { active_metrics: eigene, ampel: e.u.wetterAmpel } };

		const spaet = await neuerEditor();
		await schritt(spaet, 'wetter');
		let frei = () => {};
		vorlagenWarten = new Promise((r) => (frei = r));
		const klick = standardwerteKlick(spaet);
		await spaet.u.handleWetterAnlegeStand(meldung);
		frei();
		await klick;
		await ruhe();
		assert.notDeepEqual(eigene, vorlagenAuswahlVergleich('allgemein'), 'Messaufbau: Auswahl gleicht der Vorlage Allgemein');
		assert.deepEqual(auswahlIm(einPost()), eigene);
		assert.equal((einPost().display_config as Knoten).ampel.template, 'wassersport', 'gewaehlte Vorlage verloren');
	});
});

describe('AC-4/AC-5: Kopie uebernimmt die Auswahl der Quelle', () => {
	const eigene = [ALLE.at(-1)!, ALLE[0]];
	const FAELLE: Array<[string, Knoten, Eintrag[]]> = [
		['nie eingestellt', {}, ALLE],
		['bewusst leer', { active_metrics: [] }, []],
		['eigene Auswahl', { active_metrics: eigene }, eigene]
	];
	const BEREICHE = [{ metric: 'wind_max_kmh', range: [0, 25], notify: true, mark: true }];
	for (const [was, dc, soll] of FAELLE) {
		for (const corridors of [undefined, BEREICHE]) {
			const titel = `${was}, ${corridors ? 'mit' : 'ohne'} Wertebereiche`;
			test(`${titel}: angezeigt und nach dem Besuch gespeichert`, async () => {
				const e = await neuerEditor({ vorlage: quelle(dc, corridors) });
				const wt = await wetterBesuchen(e);
				assert.deepEqual([...wt.stand.auswahl].sort(), [...new Set(soll.map((m) => m.metric_id))].sort());
				await aktivieren(e);
				assert.deepEqual(auswahlIm(einPost()), soll);
			});
			for (const besucht of [false, true]) {
				test(`${titel}: „Mit Standardwerten speichern“ ${besucht ? 'bevor der Reiter fertig ist' : 'ohne Besuch'}`, async () => {
					const e = await neuerEditor({ vorlage: quelle(dc, corridors) });
					if (besucht) await schritt(e, 'wetter');
					await mitStandardwerten(e);
					assert.deepEqual(auswahlIm(einPost()), soll);
				});
			}
		}
	}
});

describe('AC-6: Vorlage nicht ladbar', () => {
	// Englisch: der Vergleichs-Katalog ist je Sprache zwischengespeichert und hier noch nicht geladen.
	for (const [i, pfad] of ['/api/compare/metrics', '/api/metrics', '/api/templates', '/api/ampel/aufloesung'].entries()) {
		for (const besucht of [false, true]) {
			if (i === 0 && besucht) continue; // danach ist der Katalog geladen
			test(`${pfad} faellt aus${besucht ? ' (Schritt Wetter besucht, dort Fehler)' : ''}: kein Speicherauftrag, zweiter Klick speichert die Vorlage`, async () => {
				const e = await neuerEditor();
				if (i === 0) locale.set('en');
				kaputt = new Set([pfad]);
				if (besucht) {
					await schritt(e, 'wetter');
					assert.equal((await reiterMontieren(e)).phase, 'fehler', 'Messaufbau: Reiter muss den Fehler zeigen');
				}
				await mitStandardwerten(e);
				assert.equal(posts.length, 0, 'Speicherauftrag trotz Ladefehler');
				assert.deepEqual(e.gotos, [], 'Seite verlassen trotz Ladefehler');
				assert.equal(e.u.wiz.name, 'Test 3976');
				assert.deepEqual(e.u.wiz.pickedIds, ['loc-a', 'loc-b']);
				kaputt.clear();
				await mitStandardwerten(e);
				assert.deepEqual(auswahlIm(einPost()), vorlagenAuswahlVergleich('allgemein'));
				assert.deepEqual(e.gotos, ['/compare/neu-3976']);
			});
		}
	}

	test('Groessen-Katalog antwortet 200 mit leerer Liste: kein Speicherauftrag, danach die Vorlage', async () => {
		const voll = { ...katalogAntwort };
		Object.assign(katalogAntwort, { metrics: [], default_order: [] });
		let e: VergleichEditor;
		try {
			e = await neuerEditor();
			assert.deepEqual(e.u.metrikKatalog, [], 'Messaufbau: Katalog ist nicht leer');
			await mitStandardwerten(e);
			assert.equal(posts.length, 0, 'Speicherauftrag trotz leeren Katalogs');
			assert.deepEqual(e.gotos, []);
		} finally {
			Object.assign(katalogAntwort, voll);
		}
		await mitStandardwerten(e);
		assert.deepEqual(auswahlIm(einPost()), vorlagenAuswahlVergleich('allgemein'));
	});

	test('„Briefing aktivieren“ nach Ladefehler im Reiter: kein Speicherauftrag, danach die Vorlage', async () => {
		const e = await neuerEditor();
		kaputt = new Set(['/api/templates']);
		await schritt(e, 'wetter');
		await aktivieren(e);
		assert.equal(posts.length, 0, 'Speicherauftrag trotz Ladefehler');
		assert.equal(e.u.activating, false, 'Knopf bleibt gesperrt');
		kaputt.clear();
		await aktivieren(e);
		assert.deepEqual(auswahlIm(einPost()), vorlagenAuswahlVergleich('allgemein'));
	});
});
