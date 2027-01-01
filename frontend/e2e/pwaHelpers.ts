// Hilfsmittel fuer die PWA-Nachweise (Issue #2128, Epic #2127).
//
// Spec: docs/specs/modules/pwa_installierbar_offline_start.md
//
// Kein Test — wird von e2e/pwa-*.spec.ts benutzt. Alle Auskuenfte kommen aus
// echten Browser-Schnittstellen (`navigator.serviceWorker`, `caches`), nicht
// aus nachgebauten Doppeln.

import type { Page } from '@playwright/test';

export type CacheEntry = { cacheName: string; url: string; contentType: string };

/** Pfad der von global.setup.ts geschriebenen Anmeldung (relativ zu frontend/). */
export const AUTH_STATE = 'playwright/.auth/admin.json';

/**
 * Laedt `path`, wartet auf einen aktiven Service Worker und darauf, dass er die
 * Seite tatsaechlich kontrolliert. Ohne `clients.claim()` uebernimmt der Worker
 * erst beim naechsten Seitenaufruf — darum das Neuladen als zweiter Schritt.
 */
export async function activateServiceWorker(page: Page, path = '/'): Promise<void> {
	await page.goto(path);
	await page.waitForFunction(
		async () => {
			if (!('serviceWorker' in navigator)) return false;
			const reg = await navigator.serviceWorker.getRegistration();
			return !!reg?.active;
		},
		undefined,
		{ timeout: 30_000 }
	);
	// EIN Neuladen genuegt nicht immer: `clients.claim()` erreicht nur Fenster,
	// die es im Moment des Aufrufs schon gibt. Faellt das Neuladen genau in das
	// Aktivierungsfenster des Workers, bleibt DIESES Dokument dauerhaft
	// unkontrolliert -- kein Warten der Welt aendert das dann noch. Gemessen auf
	// `/account` (laedt laenger als `/`): erst der zweite Anlauf uebernahm.
	for (let versuch = 0; versuch < 3; versuch++) {
		if (await page.evaluate(() => !!navigator.serviceWorker.controller)) return;
		await page.reload();
		try {
			await page.waitForFunction(() => !!navigator.serviceWorker.controller, undefined, {
				timeout: 5_000
			});
			return;
		} catch {
			// naechster Anlauf
		}
	}
	throw new Error('kein Service Worker hat die Kontrolle uebernommen');
}

/**
 * #4174: laedt die Seite waehrend einer lesenden Abfrage neu (WebKit, rund um die
 * Uebernahme durch einen Worker), bricht `evaluate` ab. Dann im neuen Dokument nochmal.
 */
async function ueberNeuladen<T>(page: Page, abfrage: () => Promise<T>): Promise<T> {
	for (let versuch = 0; ; versuch++) {
		try {
			return await abfrage();
		} catch (fehler) {
			if (versuch >= 2 || !String(fehler).includes('Execution context was destroyed')) throw fehler;
			await page.waitForLoadState('load');
		}
	}
}

/**
 * Sichtbarkeitswechsel ausloesen. Direkt nach `activateServiceWorker` laedt die App sich in
 * WebKit gelegentlich noch einmal neu (Kontrollwechsel); trifft das den Aufruf, gilt das
 * Ereignis dem neuen Dokument. `vorstellen`: vorher so viele ms vorspulen (60-s-Drossel).
 */
export async function loeseSichtbarkeitAus(page: Page, vorstellen = 0): Promise<void> {
	await ueberNeuladen(page, async () => {
		if (vorstellen) await page.clock.fastForward(vorstellen);
		await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
	});
}

/** Namen aller Speicher im Gerätespeicher (CacheStorage). */
export async function cacheNames(page: Page): Promise<string[]> {
	return ueberNeuladen(page, () => page.evaluate(() => caches.keys()));
}

/** Jeder abgelegte Eintrag aus jedem Speicher, mit seinem Inhaltstyp. */
export async function readCacheEntries(page: Page): Promise<CacheEntry[]> {
	return ueberNeuladen(page, () => page.evaluate(async () => {
		const out: { cacheName: string; url: string; contentType: string }[] = [];
		for (const cacheName of await caches.keys()) {
			const cache = await caches.open(cacheName);
			for (const request of await cache.keys()) {
				const response = await cache.match(request);
				out.push({
					cacheName,
					url: request.url,
					contentType: response?.headers.get('content-type') ?? ''
				});
			}
		}
		return out;
	}));
}

/**
 * Rohtext des abgelegten Eintrags zu `pfad` — oder `null`, wenn keiner liegt.
 *
 * Liest den BYTESTROM aus dem Speicher, nicht die angezeigte Seite. Der
 * Unterschied ist der Kern von #2131 AC-4: eine Stand-Zeile, die erst eine
 * Anzeige-Logik im Browser erzeugt, gaebe es im abgelegten Dokument gar nicht —
 * und waere vor der Hydrierung unsichtbar.
 */
export async function readCacheBody(page: Page, pfad: string): Promise<string | null> {
	return page.evaluate(async (p) => {
		for (const cacheName of await caches.keys()) {
			const cache = await caches.open(cacheName);
			for (const request of await cache.keys()) {
				if (new URL(request.url).pathname !== p) continue;
				const response = await cache.match(request);
				if (response) return response.text();
			}
		}
		return null;
	}, pfad);
}

/**
 * Namen aller Speicher, die einen Eintrag zu `pfad` fuehren.
 *
 * Bewusst ueber den INHALT statt ueber ein Namensmuster: ein Nachweis, der auf
 * `gz-daten-…` prueft, misst die Benennung und nicht die Trennung — und wuerde
 * still blind, sobald der Name sich aendert.
 */
export async function cacheNamenMitEintrag(page: Page, pfad: string): Promise<string[]> {
	return page.evaluate(async (p) => {
		const treffer: string[] = [];
		for (const cacheName of await caches.keys()) {
			const cache = await caches.open(cacheName);
			for (const request of await cache.keys()) {
				if (new URL(request.url).pathname === p) {
					treffer.push(cacheName);
					break;
				}
			}
		}
		return treffer;
	}, pfad);
}

/** Pfade aller abgelegten Trip-/Vergleichs-Ansichten (ohne `__data.json`). */
export async function abgelegteAnsichten(page: Page): Promise<string[]> {
	const entries = await readCacheEntries(page);
	const pfade = entries
		.map((e) => new URL(e.url).pathname)
		.filter((p) => /^\/(trips|compare)\/[^/]+$/.test(p));
	return [...new Set(pfade)].sort();
}

/**
 * Pfade aller Dateien, die der laufende Worker abgelegt hat — also genau die
 * Liste, die ein vorab ladender Worker anfordern wuerde. Wird aus dem echten
 * Speicher gelesen statt im Test festgeschrieben: eine feste Liste veraltete
 * mit dem naechsten Bau und wuerde still nichts mehr bewachen.
 */
export async function programmpfadeImSpeicher(page: Page): Promise<string[]> {
	const entries = await readCacheEntries(page);
	return [...new Set(entries.map((e) => new URL(e.url).pathname))];
}

/** Speicher- und Registrierungs-Stand in EINEM Zug gelesen (kein Zwischenstand). */
export async function storageAndRegistrationCount(
	page: Page
): Promise<{ caches: number; registrations: number }> {
	return page.evaluate(async () => ({
		caches: (await caches.keys()).length,
		registrations: (await navigator.serviceWorker.getRegistrations()).length
	}));
}

/**
 * Erzwingt einen echten Update-Durchlauf: dieselbe Worker-Datei unter einer
 * anderen Skript-URL registrieren. Der Browser sieht eine geaenderte Skript-URL
 * fuer denselben Geltungsbereich, installiert den Worker neu und feuert
 * `updatefound` auf der bestehenden Registrierung — genau der Weg, den auch
 * eine echte neue Programmversion nimmt.
 *
 * Rueckgabe: die neue Skript-URL (zum Vergleich der Kontrolle).
 */
export async function triggerServiceWorkerUpdate(page: Page): Promise<string> {
	const scriptUrl = `/service-worker.js?gz-e2e=${Date.now()}`;
	await page.evaluate(async (url) => {
		await navigator.serviceWorker.register(url);
	}, scriptUrl);
	await page.waitForFunction(
		async () => {
			const reg = await navigator.serviceWorker.getRegistration();
			return !!reg?.waiting;
		},
		undefined,
		{ timeout: 30_000 }
	);
	return scriptUrl;
}

/** Skript-URL des Workers, der die Seite gerade kontrolliert. */
export async function controllingScriptUrl(page: Page): Promise<string | null> {
	return page.evaluate(() => navigator.serviceWorker.controller?.scriptURL ?? null);
}

// ===========================================================================
// Issue #2316 — echter Fassungswechsel auf dem AUSLIEFERUNGSWEG
// ===========================================================================
//
// Messbefund 13.09. (Spec pwa_update_erkennung.md, Testplan): `context.route`
// faengt die Update-Pruefung des Worker-Skripts NICHT ab, `context.on('request')`
// sieht sie nicht. Ein Fassungswechsel muss deshalb vom ausliefernden Server
// kommen, und Abrufe des Worker-Skripts sind nur dort zaehlbar.
//
// `starteAuslieferung` legt dafuer eine kleine Weiterleitung vor den
// Vorschau-Server (Port 4173). Die Seite wird ueber `origin` dieser Weiterleitung
// geladen (Cookies von `localhost` gelten portuebergreifend, die Anmeldung aus
// AUTH_STATE traegt also). Die Weiterleitung
//   - zaehlt jeden ankommenden Abruf (Pfad) — die serverseitige Zaehlung;
//   - liefert nach `neueFassungAusliefern()` unter DERSELBEN URL
//     `/service-worker.js` eine byte-veraenderte Fassung B: die Bau-Kennung
//     (`/_app/version.json`) ist durch eine gleich lange andere ersetzt. Damit
//     traegt Fassung B wie ein echter neuer Bau einen EIGENEN, leeren Speicher
//     (`gz-${version}`). `registration` wird nicht uebersteuert.

export interface Auslieferung {
	/** Ursprung der Weiterleitung, z. B. http://localhost:43123 */
	origin: string;
	/** Ab jetzt liefert `/service-worker.js` die byte-veraenderte Fassung B. */
	neueFassungAusliefern: () => Promise<void>;
	/** Laufende Nummer des naechsten Abrufs — Startmarke fuer `abrufeSeit`. */
	marke: () => number;
	/** Pfade aller Abrufe, die seit `marke` beim Server angekommen sind. */
	abrufeSeit: (marke: number) => string[];
	/**
	 * #4128: Abrufe genau auf `pfad` (pathname-Gleichheit) beantwortet die
	 * Weiterleitung selbst mit `status` und Body „Bad Gateway“, ohne
	 * weiterzuleiten. `context.route` faengt Abrufe des Service Workers nicht ab.
	 */
	stoereSeite: (pfad: string, status: number, body?: string) => void;
	/** Hebt alle Stoerungen wieder auf. */
	entstoeren: () => void;
	/**
	 * #4150: Abrufe genau auf `pfad` (pathname-Gleichheit) beantwortet die Weiterleitung mit dem
	 * JSON, das `erzeuge` aus der echten Antwort macht. Noetig, weil `page.route` Abrufe, die ein
	 * Service Worker durchreicht, nicht faengt.
	 */
	antwortUeberschreiben: (pfad: string, erzeuge: (echt: any) => unknown) => void;
	/** #4174: kappt jede Verbindung (Netz weg); neue Anfragen werden sofort getrennt. */
	trenne: () => void;
	/** #4174: stellt die Verbindung wieder her. */
	verbinde: () => void;
	/**
	 * #4174: die naechsten Antworten auf `pfad` werden MIT Netz geholt, aber erst bei
	 * `ausliefern` geschickt — auch wenn zwischendurch `trenne` lief. Noetig, weil
	 * `page.route` in WebKit Abrufe unter einem Service Worker nicht sieht.
	 */
	halteZurueck: (pfad: string) => ZurueckgehalteneAntwort;
	schliessen: () => Promise<void>;
}

export interface ZurueckgehalteneAntwort {
	/** Aufgeloest, sobald die erste Antwort bereitliegt. */
	eingetroffen: Promise<void>;
	/** Schickt alle zurueckgehaltenen Antworten an den Browser. */
	ausliefern: () => Promise<void>;
}

const WORKER_SKRIPT = '/service-worker.js';

// #4174, nur WebKit: Playwright-WebKit haelt CacheStorage rein im Arbeitsspeicher und
// verliert den Speicher der alten Fassung (Name bleibt, 0 Eintraege), wenn die neue
// Fassung ihn nie geoeffnet hat und alle Fenster schliessen (gemessen in CI: ohne
// Zugriff 5 von 5 leer, mit lesendem Zugriff 7 von 7 erhalten; vgl. airos-works/summit#514).
// Darum oeffnet die AUSGELIEFERTE Worker-Datei alle Speicher einmal nur lesend. Das
// schreibt und loescht nichts: raeumt `activate` wirklich weg, bleibt es weg.
const SPEICHER_LESEND_OEFFNEN = `
for (const art of ['install', 'activate']) {
	self.addEventListener(art, (ereignis) => {
		ereignis.waitUntil((async () => {
			for (const name of await caches.keys()) await (await caches.open(name)).keys();
		})());
	});
}
`;

export async function starteAuslieferung(
	ziel = 'http://localhost:4173',
	{ speicherOffenHalten = false } = {}
): Promise<Auslieferung> {
	const http = await import('node:http');
	const zielUrl = new URL(ziel);
	const abrufe: string[] = [];
	let fassungB: { alt: string; neu: string } | null = null;
	const gestoert = new Map<string, { status: number; body?: string }>();
	const ueberschrieben = new Map<string, (echt: any) => unknown>();

	let getrennt = false;
	const verbindungen = new Set<import('node:net').Socket>();
	const gehalten = new Set<import('node:net').Socket>();
	const zurueckhalten = new Map<string, (ausliefern: () => void) => void>();
	const server = http.createServer((req, res) => {
		if (getrennt) {
			req.socket.destroy();
			return;
		}
		const pfad = new URL(req.url ?? '/', 'http://weiterleitung').pathname;
		abrufe.push(pfad);
		const halter = zurueckhalten.get(pfad);
		if (halter) {
			gehalten.add(req.socket);
			const kopf = { ...req.headers };
			delete kopf['accept-encoding'];
			http.get(
				{ hostname: zielUrl.hostname, port: zielUrl.port, path: req.url, headers: kopf },
				(antwort) => {
					const teile: Buffer[] = [];
					antwort.on('data', (t: Buffer) => teile.push(t));
					antwort.on('end', () =>
						halter(() => {
							res.writeHead(antwort.statusCode ?? 502, antwort.headers);
							res.end(Buffer.concat(teile));
							gehalten.delete(req.socket);
						})
					);
				}
			);
			return;
		}
		const stoerung = gestoert.get(pfad);
		if (stoerung) {
			// Status 0: Netzfehler statt Antwort (Funkloch auf genau diesem Pfad).
			if (stoerung.status === 0) {
				req.socket.destroy();
				return;
			}
			const typ = stoerung.body ? 'application/json' : 'text/plain';
			res.writeHead(stoerung.status, { 'content-type': typ });
			res.end(stoerung.body ?? 'Bad Gateway');
			return;
		}
		const umschreiber = ueberschrieben.get(pfad);
		if (umschreiber) {
			fetch(`${ziel}${req.url}`)
				.then((r) => r.json())
				.then((echt) => {
					res.writeHead(200, { 'content-type': 'application/json', 'cache-control': 'no-store' });
					res.end(JSON.stringify(umschreiber(echt)));
				})
				.catch(() => {
					res.writeHead(502);
					res.end();
				});
			return;
		}
		const headers = { ...req.headers };
		if (pfad === WORKER_SKRIPT) {
			// Immer den vollen Bytestrom holen, damit Fassung B ihn veraendern kann.
			delete headers['if-none-match'];
			delete headers['if-modified-since'];
			delete headers['accept-encoding'];
		}
		const weiter = http.request(
			{ hostname: zielUrl.hostname, port: zielUrl.port, path: req.url, method: req.method, headers },
			(antwort) => {
				if (pfad !== WORKER_SKRIPT || (!fassungB && !speicherOffenHalten)) {
					res.writeHead(antwort.statusCode ?? 502, antwort.headers);
					antwort.pipe(res);
					return;
				}
				const teile: Buffer[] = [];
				antwort.on('data', (t: Buffer) => teile.push(t));
				antwort.on('end', () => {
					const text = Buffer.concat(teile).toString('utf8');
					const b = fassungB;
					let veraendert = text;
					if (b) {
						veraendert = text.includes(b.alt)
							? text.split(b.alt).join(b.neu)
							: `${text}\n// gz-e2e-fassung-B ${b.neu}\n`;
					}
					if (speicherOffenHalten) veraendert += SPEICHER_LESEND_OEFFNEN;
					const body = Buffer.from(veraendert, 'utf8');
					const kopf = { ...antwort.headers, 'content-length': String(body.length) };
					delete kopf.etag;
					delete kopf['last-modified'];
					res.writeHead(antwort.statusCode ?? 200, kopf);
					res.end(body);
				});
			}
		);
		weiter.on('error', () => {
			res.writeHead(502);
			res.end();
		});
		req.pipe(weiter);
	});

	// WebKit verwendet Verbindungen weiter; schliesst Node sie nach 5 s Leerlauf gerade dann,
	// scheitert der Abruf ("Script … load failed").
	server.keepAliveTimeout = 120_000;
	server.on('connection', (s) => {
		verbindungen.add(s);
		s.on('close', () => verbindungen.delete(s));
	});

	await new Promise<void>((resolve) => server.listen(0, '127.0.0.1', resolve));
	const port = (server.address() as import('node:net').AddressInfo).port;

	return {
		origin: `http://localhost:${port}`,
		async neueFassungAusliefern() {
			const antwort = await fetch(`${ziel}/_app/version.json`);
			const { version } = (await antwort.json()) as { version: string };
			// Gleich lange, sicher andere Kennung: jede Ziffer um eins weiter.
			const neu = version.replace(/\d/g, (z) => String((Number(z) + 1) % 10));
			fassungB = { alt: version, neu: neu === version ? `${version}b` : neu };
		},
		trenne: () => {
			getrennt = true;
			// Zurueckgehaltene Antworten waren schon unterwegs: ihre Verbindung bleibt.
			for (const s of verbindungen) if (!gehalten.has(s)) s.destroy();
		},
		verbinde: () => {
			getrennt = false;
		},
		halteZurueck(pfad) {
			const bereit: (() => void)[] = [];
			let melde!: () => void;
			const eingetroffen = new Promise<void>((r) => (melde = r));
			zurueckhalten.set(pfad, (ausliefern) => {
				bereit.push(ausliefern);
				melde();
			});
			return {
				eingetroffen,
				async ausliefern() {
					zurueckhalten.delete(pfad);
					for (const schicke of bereit.splice(0)) schicke();
				}
			};
		},
		stoereSeite: (pfad, status, body) => void gestoert.set(pfad, { status, body }),
		entstoeren: () => gestoert.clear(),
		antwortUeberschreiben: (pfad, erzeuge) => void ueberschrieben.set(pfad, erzeuge),
		marke: () => abrufe.length,
		abrufeSeit: (marke) => abrufe.slice(marke),
		schliessen: () =>
			new Promise<void>((resolve) => {
				server.close(() => resolve());
				// Offene Keep-alive-Verbindungen des Browsers hielten `close` sonst auf.
				server.closeAllConnections();
			})
	};
}
