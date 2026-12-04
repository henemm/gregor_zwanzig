// Issue #3718 (Fix-Loop 1, Adversary F001): Alarm-Zeile der Trip-Übersicht für Trips OHNE eigene
// Anzeige-Einstellung. Spec: docs/specs/modules/fix_3718_reiter_grundauswahl_ohne_anzeige.md (AC-1, AC-7).
//
//   Modell: tripAlarmAbText(trip, aufgeloest, eig, grundauswahl) zählt auf der Grundauswahl des Laders und zeigt
//           dieselbe Zahl wie der ECHTE Reiter Wetter (WetterTabInhalt über laden2988, Grundauswahl aus echtem
//           Python/placementsOrakel); ohne Grundauswahl (ausstehend/gescheitert) „—“, kein Wurf.
//   Wirkort: HubOverview.svelte holt die Grundauswahl über GET /api/briefings/{id}/placements (echtes Python am
//           Fetch-Ausgang) und reicht sie an die Alarm-Zeile; scheitert der Abruf ⇒ „—“.
//
//   cd frontend && npm test -- src/lib/components/shared/hub-uebersicht/__tests__/hub_grundauswahl_3718.test.ts

import { test, describe, afterEach } from 'node:test';
import assert from 'node:assert/strict';
import { register } from 'node:module';
import { readFileSync } from 'node:fs';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { parse } from 'svelte/compiler';
import { umgebungFuer, effekteVon, findeKomponenten, attributAusdruck, werte, ohneTypen, type Knoten } from '../../__tests__/svelteInstanzPruefstand.ts';
import { aufgeloestVon, live, pythonAufloesung } from '../../wetter-tab/__tests__/wetterTabDaten.ts';
import { grundauswahlVon, oeffne } from '../../wetter-tab/__tests__/laden2988.ts';

const HIER = dirname(fileURLToPath(import.meta.url));
const FRONTEND = resolve(HIER, '..', '..', '..', '..', '..', '..');
const SHARED = resolve(HIER, '..', '..');
const COMPONENTS = resolve(SHARED, '..');
const HUB_OVERVIEW = join(COMPONENTS, 'trip-detail', 'HubOverview.svelte');
const REITER = join(COMPONENTS, 'organisms', 'wetter-tab', 'WetterTabInhalt.svelte');
const basis = pathToFileURL(FRONTEND + '/').href;
register(pathToFileURL(join(FRONTEND, 'test-env-dynamic-private-stub-hooks.mjs')).href, basis);
register(pathToFileURL(join(FRONTEND, 'test-app-environment-stub-hooks.mjs')).href, basis);
register(pathToFileURL(join(FRONTEND, 'test-svelte-ssr-hooks.mjs')).href, basis);

type Json = any; // eslint-disable-line @typescript-eslint/no-explicit-any
const m: Json = await import(pathToFileURL(join(HIER, '..', 'hubUebersichtModell.ts')).href);
const am: Json = await import(pathToFileURL(join(SHARED, 'wetter-tab', 'ampelModell.ts')).href);
const { tabellenPfad }: Json = await import(pathToFileURL(join(SHARED, 'wetter-tab', 'wasStehtWoSpeicherung.ts')).href);
const { tr, locale }: Json = await import(pathToFileURL(join(FRONTEND, 'src', 'lib', 'i18n', 'index.ts')).href);
locale.set('de');

const D = live();
const EIG: Json = am.eigenschaftenAusKatalog(D.metrics);
const AUFLOESUNG = '/api/ampel/aufloesung';

/** Trip ohne display_config (Schlüssel fehlt), Profil wandern: Grundauswahl ≠ Register-Standard. */
const OHNE: Json = {
	id: 't-3718-hub',
	name: 'Ohne Anzeige',
	aggregation: { profile: 'wandern' },
	report_config: { enabled: true, alert_on_changes: false },
	alert_rules: [],
	stages: [{ id: 'T1', name: 'Tag 1', date: '2099-07-01', waypoints: [{ id: 'G1', name: 'Start', lat: 47.0, lon: 11.0, elevation_m: 1000 }] }]
};
/** Derselbe Trip mit leerer Anzeige-Einstellung `{}`: Register-Standard (Messaufbau: andere Zahl). */
const LEER: Json = { ...OHNE, id: 't-3718-hub-leer', display_config: {} };

// ── Erwartung aus dem echten Reiter Wetter ───────────────────────────────────

const REITER_AST = (() => {
	const quelle = readFileSync(REITER, 'utf-8');
	return { quelle, ast: parse(quelle, { modern: true }) as Knoten };
})();
const reiterCache = new Map<string, string>();
/** Zähler-Kopfzeile des echten Reiters (Laden mit Grundauswahl aus echtem Python). */
async function reiterText(t: Json): Promise<string> {
	const schluessel = JSON.stringify(t);
	if (!reiterCache.has(schluessel)) {
		const r = await oeffne('route', t);
		for (const name of ['anzeige', 'teile', 'zaehler']) {
			const d = (REITER_AST.ast.instance.content.body as Knoten[])
				.filter((s) => s.type === 'VariableDeclaration')
				.flatMap((s) => s.declarations as Knoten[])
				.find((x) => x.id?.name === name);
			assert.ok(d, `Messaufbau: Reiter ohne Herleitung ${name}`);
			r.u[name] = werte(ohneTypen(REITER_AST.quelle, d.init.arguments[0]), r.u);
		}
		const z = r.u.zaehler;
		assert.ok(z?.schluessel, 'Messaufbau: Reiter zeigt keinen Zähler');
		reiterCache.set(schluessel, tr(z.schluessel, z.werte));
	}
	return reiterCache.get(schluessel)!;
}

describe('#3718 F001: Modell der Alarm-Zeile ohne Anzeige-Einstellung', () => {
	test('messaufbau_grundauswahl_zaehlt_anders_als_register_standard', async () => {
		const soll = await reiterText(OHNE);
		assert.match(soll, /^\d+ von \d+ Metriken lösen einen Alarm aus/, 'Messaufbau: Reiter zeigt keinen Zähler');
		assert.notEqual(soll, await reiterText(LEER), 'Messaufbau: Grundauswahl und Register-Standard zählen gleich');
	});

	test('mit_grundauswahl_zahl_gleich_reiter_wetter', async () => {
		const g = grundauswahlVon('route', OHNE);
		assert.ok(g?.metrics?.length, 'Messaufbau: keine Grundauswahl aus Python');
		assert.equal(m.tripAlarmAbText(OHNE, aufgeloestVon(OHNE), EIG, g), await reiterText(OHNE));
	});

	test('ohne_grundauswahl_strich_und_kein_wurf', () => {
		for (const g of [undefined, null]) {
			let text: string | undefined;
			assert.doesNotThrow(() => (text = m.tripAlarmAbText(OHNE, aufgeloestVon(OHNE), EIG, g)), `grundauswahl ${g}`);
			assert.equal(text, '—', `grundauswahl ${g}: nie der Register-Standard`);
		}
		assert.equal(m.tripAlarmAbText(OHNE, aufgeloestVon(OHNE), EIG), '—', 'ohne viertes Argument ebenso');
	});
});

// ── Wirkort: trip-detail/HubOverview.svelte ──────────────────────────────────

const echtesFetch = globalThis.fetch;
afterEach(() => {
	globalThis.fetch = echtesFetch;
	locale.set('de');
});

/** Fetch-Ersatz am Ausgang: Auflösung und placements rechnet echtes Python; `placementsOk` = false ⇒ 503. */
function netz(placementsOk = true) {
	const aufrufe: { methode: string; url: string }[] = [];
	const antwort = (status: number, body: unknown) => new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } });
	globalThis.fetch = (async (eingabe: unknown, opt?: RequestInit) => {
		const url = String(eingabe);
		const methode = opt?.method ?? 'GET';
		aufrufe.push({ methode, url });
		if (methode === 'POST' && url === AUFLOESUNG) {
			const rumpf = JSON.parse(String(opt?.body));
			return antwort(200, { ergebnisse: pythonAufloesung(rumpf.eintraege) });
		}
		if (methode === 'GET' && url === tabellenPfad('route', OHNE.id)) {
			if (!placementsOk) return antwort(503, { detail: 'kaputt' });
			return antwort(200, { grundauswahl: grundauswahlVon('route', OHNE) });
		}
		if (methode === 'GET' && url === '/api/templates') return antwort(200, D.templates);
		return antwort(404, { error: 'not found' });
	}) as typeof fetch;
	return { aufrufe, placements: () => aufrufe.filter((a) => a.url === tabellenPfad('route', OHNE.id)) };
}
async function setzen() {
	for (let i = 0; i < 20; i++) await new Promise((r) => setTimeout(r, 0));
}

/** HubOverview mit echtem Instanz-Skript; onMount- und $effect-Rückrufe laufen wie beim Mount. */
async function hubOverview(t: Json) {
	const beimMount: Array<() => unknown> = [];
	const ho = await umgebungFuer(
		HUB_OVERVIEW,
		{
			trip: t,
			onJump: undefined,
			metricsCatalog: D.metrics,
			nextBriefing: null,
			erstelleNaechstesBriefingLader: () => ({ wert: null }),
			onMount: (fn: () => unknown) => {
				beimMount.push(fn);
			},
			untrack: (fn: () => unknown) => fn()
		},
		{ jsAlsTs: true }
	);
	for (const stmt of (ho.ast.instance?.content?.body as Knoten[]) ?? []) {
		const c = stmt.type === 'ExpressionStatement' ? stmt.expression : null;
		if (c?.type === 'CallExpression' && c.callee?.type === 'Identifier' && c.callee.name === 'onMount') werte(ohneTypen(ho.quelle, c), ho.u);
	}
	const effekte = effekteVon(ho.ast, ho.quelle, ho.u);
	const [alarmZeile] = findeKomponenten(ho.ast, 'ReportLine').filter((e) =>
		((e.attributes ?? []) as Knoten[]).some((a) => a.name === 'kind' && a.value?.[0]?.data === 'alert')
	);
	assert.ok(alarmZeile, 'Messaufbau: <ReportLine kind="alert"> fehlt');
	const frisch = () => {
		for (const stmt of (ho.ast.instance?.content?.body as Knoten[]) ?? []) {
			if (stmt.type !== 'VariableDeclaration') continue;
			for (const d of stmt.declarations as Knoten[]) {
				if (d.id?.type !== 'Identifier' || !d.init) continue;
				if (!ho.quelle.slice(d.init.start, d.init.end).startsWith('$derived')) continue;
				ho.u[d.id.name] = werte(ohneTypen(ho.quelle, d.init), ho.u);
			}
		}
	};
	return {
		zeit: () => {
			frisch();
			return werte(attributAusdruck(alarmZeile, ho.quelle, 'time')!, ho.u) as string;
		},
		mounten: async () => {
			for (const fn of beimMount) fn();
			for (const fn of effekte) fn();
			await setzen();
		}
	};
}

describe('#3718 F001: Alarm-Zeile der Trip-Übersicht am Wirkort', () => {
	test('oeffnen_holt_grundauswahl_und_zeigt_zahl_des_reiters', async () => {
		const n = netz();
		const ho = await hubOverview(OHNE);
		assert.equal(ho.zeit(), '—', 'vor den Antworten keine geratene Zahl');
		await ho.mounten();
		assert.equal(n.placements().length, 1, `Abrufe: ${JSON.stringify(n.aufrufe.map((a) => `${a.methode} ${a.url}`))}`);
		assert.equal(ho.zeit(), await reiterText(OHNE));
	});

	test('grundauswahl_scheitert_strich', async () => {
		const n = netz(false);
		const ho = await hubOverview(OHNE);
		await ho.mounten();
		assert.equal(n.placements().length, 1, 'Messaufbau: Grundauswahl nicht angefragt');
		assert.equal(ho.zeit(), '—', 'Abruf gescheitert: nie der Register-Standard');
	});
});
