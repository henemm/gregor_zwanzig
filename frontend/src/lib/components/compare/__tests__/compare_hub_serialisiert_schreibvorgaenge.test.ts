// TDD RED — Issue #3495 (Paket s3b-3030-3495-zustellung-rest, Scheibe S3b #2795, Epic #2791).
// Spec: docs/specs/modules/rework_3030_3495_zustellung_rest.md — AC-11 (Serialisierung) und AC-9
// (kein Hub-eigener Altfeld-/Katalog-Abruf beim Oeffnen von Wetter/Zustellung).
//
// Wirkstelle: die ECHTE Instanz von compare/CompareTabs.svelte, ausgewertet im Pruefstand
// svelteInstanzPruefstand.ts (Muster compare_uebersicht_liest_lebenden_stand.test.ts):
//   - AC-11: das `enqueueHubWrite`-Attribut der ECHTEN Einbettungen <ZustellungTab> und <WetterTab>
//     wird gegen die Instanz-Umgebung ausgewertet und mit zwei Schreibvorgaengen aufgerufen. Gemessen
//     wird die Reihenfolge, in der die Schreibvorgaenge tatsaechlich laufen — und dass sie in DERSELBEN
//     Warteschlange stehen wie der Hub-eigene PUT-Weg (Orte, `hubPut` -> `hubPutQueue`).
//     Heute GRUEN (Bewachung gegen die Mutation „Prop enqueueHubWrite entfernt“, Adversary-F001 #3022).
//   - AC-9: der Hub wird mit Reiter Wetter bzw. Zustellung geoeffnet (Startreiter `initialTab`), seine
//     `$effect`-Rueckrufe laufen. Gezaehlt werden (a) Netzabrufe von Metrik-Katalog/Register
//     (echtes `fetch`, durch das die geteilten Lader compareMetricCatalogLoader.ts gehen) und (b)
//     Aufrufe der Altfeld-Hydrierer (`hydrate*FromPreset`) durch den Hub. Heute ROT: die Effekte
//     `idealwerteHydrated`/`versandHydrated`/`alarmeHydrated`/`wetterMetrikenHydrated`/`layoutHydrated`
//     rufen Register und Selection ab und hydrieren `wizardState`.
//
// Kein Mock-Theater: Transport ist eine aufzeichnende `fetch`-Attrappe (antwortet 503, damit der
// geteilte Promise-Cache der Lader nach jedem Test verfaellt); die Hydrierer werden nur umhuellt
// (zaehlen, dann ECHTE Funktion aufrufen).
//
//   cd frontend && npm test -- src/lib/components/compare/__tests__/compare_hub_serialisiert_schreibvorgaenge.test.ts

import { test, describe, afterEach } from 'node:test';
import assert from 'node:assert/strict';
import { dirname, join } from 'node:path';
import { fileURLToPath } from 'node:url';
import {
	umgebungFuer,
	findeKomponenten,
	attributAusdruck,
	effekteVon,
	werte,
	type Knoten
} from '../../shared/__tests__/svelteInstanzPruefstand.ts';
import { makePreset } from '../../shared/__tests__/versandVergleichPruefstand.ts';

const HUB = join(dirname(fileURLToPath(import.meta.url)), '..', 'CompareTabs.svelte');

const warte = (ms: number) => new Promise<void>((r) => setTimeout(r, ms));

type Schreiber = <T>(fn: () => Promise<T>) => Promise<T>;

interface Aufbau {
	u: Knoten;
	ast: Knoten;
	quelle: string;
	hubApiAufrufe: string[];
}

async function hub(initialTab: string): Promise<Aufbau> {
	const hubApiAufrufe: string[] = [];
	const preset = makePreset('p-3495');
	const api = {
		get: async (pfad: string) => {
			hubApiAufrufe.push(`GET ${pfad}`);
			return {};
		},
		put: async (pfad: string, rumpf: Record<string, unknown>) => {
			hubApiAufrufe.push(`PUT ${pfad}`);
			return { ...preset, ...rumpf };
		}
	};
	const saveController = {
		setSaving() {},
		setSaved() {},
		setError() {},
		markPristine() {},
		flush: async () => {},
		registriereAbgelehnt: () => () => {}
	};
	const { u, ast, quelle } = await umgebungFuer(
		HUB,
		{ preset, locations: [], initialTab, saveController, api, onScheduleChange: undefined },
		{ jsAlsTs: true }
	);
	return { u, ast, quelle, hubApiAufrufe };
}

function schreiberDer(a: Aufbau, komponente: 'ZustellungTab' | 'WetterTab'): Schreiber {
	const einbettungen = findeKomponenten(a.ast, komponente);
	assert.strictEqual(einbettungen.length, 1, `Messaufbau: genau eine <${komponente}>-Einbettung im Orte-Hub erwartet.`);
	const ausdruck = attributAusdruck(einbettungen[0], a.quelle, 'enqueueHubWrite');
	assert.ok(
		ausdruck,
		`AC-11: <${komponente}> im Orte-Hub bekommt keine Hub-Warteschlange (Attribut enqueueHubWrite fehlt) — ` +
			'seine Schreibvorgaenge liefen parallel zu den uebrigen Hub-PUTs.'
	);
	const fn = werte(ausdruck as string, a.u);
	assert.strictEqual(typeof fn, 'function', `Messaufbau: enqueueHubWrite an <${komponente}> ist keine Funktion.`);
	return fn as Schreiber;
}

describe('AC-11: Zustellung und Wetter schreiben im Orte-Hub ueber die gemeinsame Hub-Warteschlange', () => {
	test('GIVEN ein langsamer Zustellungs-Schreibvorgang WHEN direkt danach Wetter schreibt THEN startet Wetter erst nach dem Ende von Zustellung', async () => {
		// GIVEN: der Orte-Hub mit seinen echten Einbettungen
		const a = await hub('zustellung');
		const zustellung = schreiberDer(a, 'ZustellungTab');
		const wetter = schreiberDer(a, 'WetterTab');
		const ablauf: string[] = [];

		// WHEN: beide Schreibvorgaenge kurz nacheinander ausgeloest
		const z = zustellung(async () => {
			ablauf.push('zustellung:start');
			await warte(30);
			ablauf.push('zustellung:ende');
			return 'z';
		});
		const w = wetter(async () => {
			ablauf.push('wetter:start');
			ablauf.push('wetter:ende');
			return 'w';
		});
		const [rz, rw] = await Promise.all([z, w]);

		// THEN: in Reihenfolge, nie ueberlappend, Ergebnisse durchgereicht
		assert.deepStrictEqual(
			ablauf,
			['zustellung:start', 'zustellung:ende', 'wetter:start', 'wetter:ende'],
			'AC-11: der Wetter-Schreibvorgang lief, waehrend der Zustellungs-Schreibvorgang noch offen war.'
		);
		assert.strictEqual(rz, 'z');
		assert.strictEqual(rw, 'w');
	});

	test('GIVEN ein laufender Wetter-Schreibvorgang WHEN Zustellung danach schreibt THEN wartet Zustellung (Gegenrichtung)', async () => {
		const a = await hub('wetter');
		const zustellung = schreiberDer(a, 'ZustellungTab');
		const wetter = schreiberDer(a, 'WetterTab');
		const ablauf: string[] = [];
		const w = wetter(async () => {
			ablauf.push('wetter:start');
			await warte(30);
			ablauf.push('wetter:ende');
		});
		const z = zustellung(async () => {
			ablauf.push('zustellung:start');
		});
		await Promise.all([w, z]);
		assert.deepStrictEqual(ablauf, ['wetter:start', 'wetter:ende', 'zustellung:start']);
	});

	test('GIVEN ein langsamer Zustellungs-Schreibvorgang WHEN der Hub selbst die Orte speichert THEN geht dessen PUT erst danach (dieselbe Warteschlange wie hubPutQueue)', async () => {
		const a = await hub('zustellung');
		const zustellung = schreiberDer(a, 'ZustellungTab');
		const ablauf: string[] = [];
		const z = zustellung(async () => {
			ablauf.push('zustellung:start');
			await warte(30);
			ablauf.push('zustellung:ende');
		});
		// Hub-eigener Schreibweg (Orte) — laeuft ueber hubPut -> hubPutQueue -> api.put
		const orte = (a.u.persistPickedIds as (ids: string[]) => Promise<void>)(['loc-a', 'loc-b']);
		// Waehrend Zustellung laeuft, darf der Orte-PUT noch nicht abgeschickt sein.
		await warte(10);
		assert.deepStrictEqual(
			a.hubApiAufrufe.filter((x) => x.startsWith('PUT')),
			[],
			'AC-11: der Orte-PUT des Hubs ging los, obwohl der Zustellungs-Schreibvorgang noch offen war — ' +
				'Zustellung schreibt nicht ueber die gemeinsame Hub-Warteschlange.'
		);
		await Promise.all([z, orte]);
		assert.deepStrictEqual(ablauf, ['zustellung:start', 'zustellung:ende']);
		assert.strictEqual(a.hubApiAufrufe.filter((x) => x.startsWith('PUT')).length, 1, 'Orte-PUT nach Zustellung genau einmal.');
	});
});

// ── AC-9: Oeffnen von Wetter/Zustellung loest keine Hub-eigenen Altfeld-Hydrationen aus ─────────────

const ALTFELD_HYDRIERER = [
	'hydrateHubFieldsFromPreset',
	'hydrateAlarmFieldsFromPreset',
	'hydrateVersandFieldsFromPreset',
	'hydrateWeatherMetricsFromPreset',
	'hydrateDayWindowFromPreset',
	'hydrateLayoutFieldsFromPreset',
	'hydrateWetterAlarmFelder'
];

const echtesFetch = globalThis.fetch;
afterEach(async () => {
	globalThis.fetch = echtesFetch;
	// geteilte Promise-Caches der Lader verfallen erst nach der (abgelehnten) Antwort
	await warte(20);
});

/** Oeffnet den Hub mit `reiter` und laesst seine Effekte laufen; liefert die gezaehlten Abrufe. */
async function oeffne(reiter: 'wetter' | 'zustellung') {
	const netz: string[] = [];
	globalThis.fetch = (async (eingabe: unknown) => {
		netz.push(String(eingabe));
		return new Response(JSON.stringify({ error: 'nicht im Test' }), {
			status: 503,
			headers: { 'Content-Type': 'application/json' }
		});
	}) as typeof fetch;

	const a = await hub(reiter);
	assert.strictEqual(a.u.activeTab, reiter, `Messaufbau: der Hub startet nicht im Reiter ${reiter}.`);

	// Altfeld-Hydrierer umhuellen (zaehlen, dann echte Funktion) — nur, was der Hub ueberhaupt bindet.
	const hydrationen: string[] = [];
	for (const name of ALTFELD_HYDRIERER) {
		const echt = a.u[name];
		if (typeof echt !== 'function') continue;
		a.u[name] = (...args: unknown[]) => {
			hydrationen.push(name);
			return (echt as (...x: unknown[]) => unknown)(...args);
		};
	}

	// WHEN: der Reiter ist offen — alle Effekte des Hubs laufen (wie beim Mount)
	const effekte = effekteVon(a.ast, a.quelle, a.u);
	assert.ok(effekte.length > 0, 'Messaufbau: der Hub registriert keinen einzigen $effect — nichts gemessen.');
	let gelaufen = 0;
	for (const e of effekte) {
		try {
			e();
			gelaufen++;
		} catch {
			/* ein Effekt, der im Pruefstand nicht laufen kann, zaehlt nicht als Abruf */
		}
	}
	// Positivkontrolle: mindestens der Preset-Sync-Effekt (currentPreset = snapshotForRollback(preset)) laeuft.
	assert.ok(gelaufen > 0, 'Messaufbau: kein Effekt des Hubs lief im Pruefstand — die Zaehlung waere leer gruen.');
	await warte(30);

	const katalogAbrufe = [
		...netz,
		...a.hubApiAufrufe.filter((x) => x.startsWith('GET')).map((x) => x.slice(4))
	].filter((p) => /\/api\/(compare\/)?metrics\b/.test(p));
	return { katalogAbrufe, hydrationen };
}

describe('AC-9: der Orte-Hub fuehrt beim Oeffnen von Wetter/Zustellung keine Altfeld-Hydration aus', () => {
	for (const reiter of ['zustellung', 'wetter'] as const) {
		test(`GIVEN der Orte-Hub WHEN der Reiter ${reiter} geoeffnet wird THEN ruft der Hub selbst weder Metrik-Register noch Selection ab`, async () => {
			const { katalogAbrufe } = await oeffne(reiter);
			assert.deepStrictEqual(
				katalogAbrufe,
				[],
				`AC-9: der Orte-Hub ruft beim Oeffnen von ${reiter} selbst Metrik-Katalog/Register ab ` +
					`(${katalogAbrufe.join(', ')}) — das tun die toten Hydrations-Effekte; der Reiter laedt seinen Katalog selbst.`
			);
		});

		test(`GIVEN der Orte-Hub WHEN der Reiter ${reiter} geoeffnet wird THEN hydriert der Hub keine Altfelder (kein hydrate*FromPreset)`, async () => {
			const { hydrationen } = await oeffne(reiter);
			assert.deepStrictEqual(
				hydrationen,
				[],
				`AC-9: der Orte-Hub hydriert beim Oeffnen von ${reiter} selbst Altfelder (${hydrationen.join(', ')}) — ` +
					'kein Reiter liest diesen Feldsatz (wizardState) mehr.'
			);
		});
	}
});
