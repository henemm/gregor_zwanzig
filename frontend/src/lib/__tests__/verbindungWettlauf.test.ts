// TDD RED — Issue #3788: eine verspaetete Erfolgsantwort hebt die Offline-Sperre
// nicht auf, solange das Geraet selbst „offline" meldet.
// Spec: docs/specs/modules/fix_3788_offline_sperre_wettlauf.md (AC-1..AC-3).
//
// Ablauf des Wettlaufs: Eine Lade-Anfrage geht vor dem Netzverlust raus und
// antwortet erst danach. `api.ts` meldet `gz-abruf-gelungen`; der Store darf
// sich dann NICHT entsperren, solange `navigator.onLine === false` ist — das
// negative Geraetesignal ist verlaesslich (Store-Kopfkommentar, #2131 Abschnitt
// H). Meldet das Geraet wieder online, entsperrt ein gelungener Abruf bzw. die
// Probe wie bisher (#2361).
//
// Aufbau wie `verbindungProbe.test.ts`: echter Svelte-Compiler
// (`layout-ssr-hooks.mjs`), `window`/`document` als EventTarget-Stand-ins,
// kurzes Probe-Intervall, fetch-Ersatz fuer `/api/health`. Dazu ein
// `navigator`-Stand-in mit veraenderbarem `onLine` (per defineProperty, weil
// `navigator` in neueren Node-Versionen ein Getter auf globalThis ist).
// Kein Mock()/patch(): echte Ereignisse, echter Store.
//
// Der Store ist ein Singleton; jeder Test stellt seine Ausgangslage selbst her
// und `afterEach` raeumt auf (online melden, entsperren, Probe beenden).
//
// Ausfuehren:
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types \
//     --experimental-test-module-mocks --test src/lib/__tests__/verbindungWettlauf.test.ts

import { test, describe, before, after, afterEach } from 'node:test';
import assert from 'node:assert/strict';
import { register } from 'node:module';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';

const HIER = dirname(fileURLToPath(import.meta.url));
const FRONTEND = resolve(HIER, '../../..');
register(
	pathToFileURL(join(FRONTEND, 'src/routes/__tests__/layout-ssr-hooks.mjs')).href,
	pathToFileURL(FRONTEND + '/').href
);

// DOM-Stand-ins VOR dem Laden der Module.
const windowStandIn = new EventTarget();
(globalThis as { window?: unknown }).window = windowStandIn;
const documentStandIn = Object.assign(new EventTarget(), { visibilityState: 'visible' as 'visible' | 'hidden' });
(globalThis as { document?: unknown }).document = documentStandIn;

// navigator-Stand-in mit veraenderbarem onLine; Ausgangslage online.
const echterNavigator = Object.getOwnPropertyDescriptor(globalThis, 'navigator');
const navigatorStandIn = { onLine: true };
Object.defineProperty(globalThis, 'navigator', { value: navigatorStandIn, configurable: true });

type Store = { offline: boolean; starte: () => void };
type Modul = { verbindung: Store; setzeProbeIntervall: (ms: number) => void };

let modul: Modul;
const INTERVALL = 20;
const FRIST = { timeout: 1500 };
const warte = (ms: number) => new Promise((r) => setTimeout(r, ms));

before(async () => {
	modul = (await import('../stores/verbindung.svelte.ts')) as unknown as Modul;
	modul.setzeProbeIntervall(INTERVALL);
	modul.verbindung.starte();
});

after(() => {
	if (echterNavigator) Object.defineProperty(globalThis, 'navigator', echterNavigator);
	else delete (globalThis as { navigator?: unknown }).navigator;
});

/** fetch-Ersatz: `/api/health` antwortet mit `status` (Netzfehler bei null); umschaltbar. */
function installiereFetch(status: number | null): {
	health: () => number;
	setzeStatus: (s: number | null) => void;
	restore: () => void;
} {
	const echtesFetch = globalThis.fetch;
	const pfade: string[] = [];
	let aktuell = status;
	(globalThis as { fetch: unknown }).fetch = async (input: unknown) => {
		pfade.push(String(input));
		if (aktuell === null) throw new TypeError('Failed to fetch');
		return new Response(JSON.stringify({ status: 'ok' }), {
			status: aktuell,
			headers: { 'Content-Type': 'application/json' }
		});
	};
	return {
		health: () => pfade.filter((p) => p === '/api/health').length,
		setzeStatus: (s) => {
			aktuell = s;
		},
		restore: () => {
			(globalThis as { fetch: unknown }).fetch = echtesFetch;
		}
	};
}

const geraetMeldet = (online: boolean) => {
	navigatorStandIn.onLine = online;
	windowStandIn.dispatchEvent(new Event(online ? 'online' : 'offline'));
};
const abrufFehlgeschlagen = () => windowStandIn.dispatchEvent(new CustomEvent('gz-abruf-fehlgeschlagen'));
/** Die verspaetete Erfolgsmeldung einer vor dem Netzverlust abgeschickten Anfrage. */
const abrufGelungen = () => windowStandIn.dispatchEvent(new CustomEvent('gz-abruf-gelungen'));
function sichtbarkeit(stand: 'visible' | 'hidden'): void {
	documentStandIn.visibilityState = stand;
	documentStandIn.dispatchEvent(new Event('visibilitychange'));
}

let netz: ReturnType<typeof installiereFetch> | null = null;
afterEach(async () => {
	// Ausgangslage fuer den naechsten Test: Geraet online, Store entsperrt,
	// Probe beendet (ueber die Sichtbarkeit — unabhaengig vom Online-Pfad).
	navigatorStandIn.onLine = true;
	sichtbarkeit('hidden');
	abrufGelungen();
	sichtbarkeit('visible');
	await warte(INTERVALL * 2);
	netz?.restore();
	netz = null;
});

describe('#3788 AC-1: Geraet meldet offline ⇒ verspaetete Erfolgsmeldung entsperrt nicht', () => {
	test('gesperrt + navigator.onLine=false ⇒ gz-abruf-gelungen laesst offline auf true', FRIST, async () => {
		netz = installiereFetch(null);
		geraetMeldet(false);
		assert.equal(modul.verbindung.offline, true, 'Messaufbau: Geraetemeldung offline ⇒ Store gesperrt');
		abrufGelungen();
		assert.equal(
			modul.verbindung.offline,
			true,
			'solange das Geraet offline meldet, darf eine verspaetete Erfolgsantwort die Sperre nicht aufheben'
		);
	});

	test('gesperrt + navigator.onLine=false ⇒ nach gz-abruf-gelungen laeuft die Probe weiter', FRIST, async () => {
		// Selbst eine „gelingende" Probe entsperrt nicht, solange das Geraet
		// offline meldet; die Probe darf nicht gestoppt werden.
		netz = installiereFetch(200);
		geraetMeldet(false);
		assert.equal(modul.verbindung.offline, true, 'Messaufbau: Store gesperrt');
		abrufGelungen();
		const nachMeldung = netz.health();
		await warte(INTERVALL * 5);
		assert.ok(
			netz.health() >= nachMeldung + 2,
			`die Probe muss nach der verspaeteten Erfolgsmeldung weiterlaufen (vorher ${nachMeldung}, nachher ${netz.health()})`
		);
		assert.equal(modul.verbindung.offline, true, 'die App bleibt gesperrt, solange das Geraet offline meldet');
	});
});

describe('#3788 AC-2: Geraet meldet online ⇒ gelungener Abruf entsperrt wie bisher', () => {
	test('gesperrt + navigator.onLine=true ⇒ gz-abruf-gelungen setzt offline auf false, Probe stoppt', FRIST, async () => {
		netz = installiereFetch(null);
		navigatorStandIn.onLine = true;
		abrufFehlgeschlagen();
		assert.equal(modul.verbindung.offline, true, 'Messaufbau: gescheiterter Abruf ⇒ Store gesperrt');
		abrufGelungen();
		assert.equal(modul.verbindung.offline, false, 'bei Geraetemeldung online entsperrt ein gelungener Abruf');
		const nachEntsperren = netz.health();
		await warte(INTERVALL * 4);
		assert.equal(netz.health(), nachEntsperren, 'nach dem Entsperren darf keine Probe mehr laufen (#2361)');
	});
});

describe('#3788 AC-3: Rueckkehr des Netzes ⇒ Probe entsperrt', () => {
	test('gesperrt bei onLine=false, dann onLine=true ⇒ gelungene Probe entsperrt', FRIST, async () => {
		netz = installiereFetch(null);
		geraetMeldet(false);
		assert.equal(modul.verbindung.offline, true, 'Messaufbau: Store gesperrt');
		await warte(INTERVALL * 3);
		assert.equal(modul.verbindung.offline, true, 'Messaufbau: ohne Netz bleibt die App gesperrt');
		// Netz kehrt zurueck: Geraet meldet online, der Server antwortet.
		netz.setzeStatus(200);
		geraetMeldet(true);
		assert.equal(modul.verbindung.offline, true, 'das online-Ereignis allein entsperrt nicht (#2131)');
		await warte(INTERVALL * 4);
		assert.equal(modul.verbindung.offline, false, 'nach Rueckkehr des Netzes entsperrt die gelungene Probe');
	});
});
