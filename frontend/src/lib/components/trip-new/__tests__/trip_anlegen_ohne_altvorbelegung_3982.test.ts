// Issue #3982: ein neuer Trip speichert keine alten Wertebereiche mehr; „Mit Standardwerten speichern“ wartet
// nur noch auf die Wettergroessen. Spec: docs/specs/fast/fix-3982-anlegen-ohne-altvorbelegung.md (AC-1, AC-4).
// Ersetzt standardwerte_wartet_auf_wertebereiche_vorbelegung.test.ts (#2347 S4, #2794 S3a Teil-PR 4a).
//
// Gemessen dort, wo es WIRKT: die ECHTEN Instanz-Skripte von TripNewEditor.svelte (onMount, alle Effekte,
// Knoepfe aus dem Markup) und WetterTabInhalt.svelte, verbunden wie im Markup. Ersetzt ist nur das Netz
// (`fetch`): Katalog, Vorlagen und Ampel-Aufloesung sind die echten Antworten des Python-Kerns.
//
//   cd frontend && npm test -- src/lib/components/trip-new/__tests__/trip_anlegen_ohne_altvorbelegung_3982.test.ts

import { test, describe, before, after, beforeEach } from 'node:test';
import assert from 'node:assert/strict';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';

import { umgebungFuer, findeKomponenten, attributAusdruck, werte, type Knoten } from '../../shared/__tests__/svelteInstanzPruefstand.ts';
import {
	TRIP_EDITOR,
	editorUmgebung,
	derivedNeu,
	mountenUndWarten,
	ruhe,
	knopfEinbettungen,
	knopfAttribut,
	type EditorUmgebung
} from '../../shared/__tests__/standardwerteEditorPruefstand.ts';
import { wetterLadeAntwort } from '../../shared/wetter-tab/__tests__/wetterTabDaten.ts';

const WETTER_TAB = join(dirname(fileURLToPath(import.meta.url)), '..', '..', 'organisms', 'wetter-tab', 'WetterTabInhalt.svelte');
const GPX = { file: 'a.gpx', km: 10, asc: 500 };

// ── Netz ─────────────────────────────────────────────────────────────────────
let kaputt = new Set<string>();
/** Haelt den Vergleichs-Katalog an (Quelle der frueheren Vorbelegung), bis der Test ihn freigibt. */
let vergleichsKatalogWarten: Promise<void> | null = null;
let posts: Knoten[] = [];
let vorherFetch: typeof globalThis.fetch;
const json = (x: unknown, status = 200) => new Response(JSON.stringify(x), { status, headers: { 'content-type': 'application/json' } });
before(() => {
	vorherFetch = globalThis.fetch;
	globalThis.fetch = (async (input: unknown, init?: { method?: string; body?: unknown }) => {
		const pfad = new URL(String(input), 'http://gz.invalid').pathname;
		if (pfad === '/api/compare/metrics' && vergleichsKatalogWarten) await vergleichsKatalogWarten;
		if (kaputt.has(pfad)) return json({ detail: 'kaputt' }, 503);
		if (pfad === '/api/trips' && init?.method === 'POST') {
			posts.push(JSON.parse(String(init.body)) as Knoten);
			return json({ id: 'neu-3982' }, 201);
		}
		const antwort = await wetterLadeAntwort(pfad, init?.body ? JSON.parse(String(init.body)) : undefined);
		return antwort === undefined ? json({}, 404) : json(antwort);
	}) as typeof globalThis.fetch;
});
after(() => {
	globalThis.fetch = vorherFetch;
});
beforeEach(() => {
	kaputt = new Set();
	vergleichsKatalogWarten = null;
	posts = [];
});

// ── Editor und Reiter ────────────────────────────────────────────────────────
async function neuerEditor(mobil = false): Promise<EditorUmgebung> {
	const e = await editorUmgebung(TRIP_EDITOR, {
		stateOverride: { isMobileViewport: mobil },
		name: 'Trip X',
		startDate: '2026-07-01',
		stages: [1, 2].map((id) => ({ id, name: `E${id}`, gpx: GPX, waypoints: [] }))
	});
	await setzen(e);
	return e;
}
/** Mounts und alle Effekte des Editors laufen lassen, dann alle Herleitungen neu rechnen. */
async function setzen(e: EditorUmgebung): Promise<void> {
	await mountenUndWarten(e);
	await mountenUndWarten({ ...e, mounts: [] }); // Effekte erneut, jetzt mit geladenen Daten
	derivedNeu(e);
}

/** Reiter Wetter, eingebettet wie im Markup (Computer = erste, Handy = zweite Einbettung). */
async function wetterLaden(e: EditorUmgebung): Promise<Knoten> {
	const einbettungen = findeKomponenten(e.ast, 'WetterTab');
	assert.equal(einbettungen.length, 2, 'Messaufbau: Computer und Handy');
	const tab = einbettungen[e.u.isMobileViewport ? 1 : 0];
	const attr = (n: string) => werte(attributAusdruck(tab, e.quelle, n)!, e.u);
	const { u } = await umgebungFuer(
		WETTER_TAB,
		{
			context: 'route', trip: attr('trip'), createMode: attr('createMode'), onAnlegeStand: attr('onAnlegeStand'),
			preset: undefined, saveController: undefined, enqueueHubWrite: undefined, onTripUpdate: undefined, onCompareUpdate: undefined
		},
		{ jsAlsTs: true }
	);
	await u.laden();
	await ruhe();
	derivedNeu(e);
	return u;
}

const knoepfe = (e: EditorUmgebung): boolean[] => {
	const alle = knopfEinbettungen(e.ast);
	assert.ok(alle.length >= 2, 'Messaufbau: Standardwerte-Knopf fehlt auf Computer oder Handy');
	return alle.map((k) => Boolean(knopfAttribut(k, e, 'enabled')));
};
const alleGesperrt = (e: EditorUmgebung) => knoepfe(e).every((a) => !a);
const alleFrei = (e: EditorUmgebung) => knoepfe(e).every((a) => a);

type Klick = (e: EditorUmgebung) => () => Promise<unknown>;
const SPEICHERN: Record<string, Klick> = {
	'Mit Standardwerten speichern': (e) => {
		const k = knopfEinbettungen(e.ast)[e.u.isMobileViewport ? 1 : 0];
		return knopfAttribut(k, e, 'onclick') as () => Promise<unknown>;
	},
	'Briefing aktivieren': (e) => {
		for (const schritt of ['wetter', 'zustellung']) {
			e.u.switchTab(schritt);
			derivedNeu(e);
		}
		assert.equal(e.u.ready, true, 'Messaufbau: „Briefing aktivieren“ ist gesperrt');
		return e.u.makeSaveHandler() as () => Promise<unknown>;
	}
};

/** Speicherauftrag ohne die im Browser vergebenen Zufallskennungen. */
function einPost(): Knoten {
	assert.equal(posts.length, 1, `erwartet genau ein Speicherauftrag, gesehen ${posts.length}`);
	const p = structuredClone(posts[0]);
	for (const o of [p, ...(p.stages as Knoten[])]) delete o.id;
	return p;
}

// Muss als erster Test laufen: der Vergleichs-Katalog wird je Sprache zwischengespeichert.
describe('AC-4: „Mit Standardwerten speichern“ wartet nur auf die Wettergroessen', () => {
	test('Wettergroessen gemeldet, Vergleichs-Katalog antwortet noch nicht ⇒ frei, Klick speichert einmal', async () => {
		let frei = () => {};
		vergleichsKatalogWarten = new Promise((r) => (frei = r));
		try {
			const e = await neuerEditor();
			assert.ok(alleGesperrt(e), 'frei, bevor die Wettergroessen geladen sind');
			await SPEICHERN['Mit Standardwerten speichern'](e)();
			await ruhe();
			assert.equal(posts.length, 0, 'Klick vor dem Laden der Wettergroessen hat gespeichert');

			const wt = await wetterLaden(e);
			assert.equal(wt.phase, 'bereit', 'Messaufbau: Reiter Wetter hat nicht geladen');
			await setzen(e);
			assert.ok((e.u.weatherMetrics as unknown[]).length > 0, 'Messaufbau: keine Auswahl gemeldet');
			assert.ok(alleFrei(e), 'Knopf wartet nach dem Laden der Wettergroessen auf etwas Weiteres');
			await SPEICHERN['Mit Standardwerten speichern'](e)();
			await ruhe();
			assert.ok(((einPost().display_config as Knoten).metrics as unknown[]).length > 0, 'Speicherauftrag ohne Auswahl');
		} finally {
			frei();
			await ruhe();
		}
	});

	test('Wettergroessen nicht ladbar ⇒ gesperrt; nach erneutem Laden frei', async () => {
		const e = await neuerEditor();
		kaputt = new Set(['/api/templates']);
		const wt = await wetterLaden(e);
		assert.equal(wt.phase, 'fehler', 'Messaufbau: Reiter muss den Fehler zeigen');
		await setzen(e);
		assert.ok(alleGesperrt(e), 'frei, obwohl die Wettergroessen fehlen');
		kaputt.clear();
		await wt.laden();
		await setzen(e);
		assert.ok(alleFrei(e), 'nach erneutem Laden noch gesperrt');
	});

	test('alle Wettergroessen entfernt ⇒ bleibt frei', async () => {
		const e = await neuerEditor();
		const wt = await wetterLaden(e);
		for (const id of [...wt.stand.auswahl]) wt.entfernen(id);
		await setzen(e);
		assert.deepEqual((e.u.weatherMetrics as Knoten[]).filter((m) => m.enabled), [], 'Messaufbau: es sind noch Groessen gewaehlt');
		assert.ok(alleFrei(e), 'ohne Wettergroesse dauerhaft gesperrt');
	});
});

describe('AC-1: der neue Trip traegt keine Altwerte, Auswahl und Ampel sind die angezeigten', () => {
	for (const mobil of [false, true]) {
		const auftraege: Knoten[] = [];
		for (const [name, klick] of Object.entries(SPEICHERN)) {
			test(`${mobil ? 'Handy' : 'Computer'}, „${name}“`, async () => {
				const e = await neuerEditor(mobil);
				const wt = await wetterLaden(e);
				await setzen(e);
				await klick(e)();
				await ruhe();
				const p = einPost();
				const dc = p.display_config as Knoten;
				assert.deepEqual(p.corridors, [], 'alte Wertebereiche im Speicherauftrag');
				assert.deepEqual(dc.metric_alert_levels ?? {}, {}, 'alte Empfindlichkeiten im Speicherauftrag');
				assert.ok(!('ideal_ranges' in dc), 'alte Idealwerte im Speicherauftrag');
				const gewaehlt = (dc.metrics as Knoten[]).filter((m) => m.enabled).map((m) => m.metric_id);
				assert.ok(gewaehlt.length > 0, 'Messaufbau: Auswahl ist leer');
				assert.deepEqual([...gewaehlt].sort(), [...wt.stand.auswahl].sort());
				assert.equal(dc.ampel?.template, 'allgemein', 'Ampel fehlt im Speicherauftrag');
				assert.deepEqual(dc.ampel, JSON.parse(JSON.stringify(e.u.wetterAmpel)));
				auftraege.push(p);
			});
		}
		test(`${mobil ? 'Handy' : 'Computer'}: beide Knoepfe speichern dasselbe`, () => {
			assert.equal(auftraege.length, 2, 'Messaufbau: es fehlt ein Speicherauftrag');
			assert.deepEqual(auftraege[0], auftraege[1]);
		});
	}

	for (const [name, klick] of Object.entries(SPEICHERN)) {
		test(`Doppelklick auf „${name}“ legt einen Trip an`, async () => {
			const e = await neuerEditor();
			await wetterLaden(e);
			await setzen(e);
			const los = klick(e);
			await Promise.all([los(), los()]);
			await ruhe();
			einPost();
		});
	}
});
