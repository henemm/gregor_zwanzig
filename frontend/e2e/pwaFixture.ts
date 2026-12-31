// Gemeinsamer Testrahmen der PWA-Nachweise (Issue #4174).
//
// In Chromium aendert sich NICHTS: `context.setOffline` bleibt der eingebaute Weg.
//
// In WebKit scheitert `context.setOffline(true)` an jeder Seite mit Service Worker:
// Playwrights Offline-Nachstellung trennt dort die Verbindung noch VOR dem Worker, die
// Navigation endet mit "WebKit encountered an internal error", und der Worker kommt nie
// dazu, seine Offline-Seite aus dem Speicher zu liefern. Auf einem echten iPhone ohne
// Netz laeuft es anders: der Worker bekommt die Navigation und antwortet selbst.
//
// Darum legt dieser Rahmen in WebKit eine Weiterleitung (`starteAuslieferung`) vor den
// Vorschau-Server, laedt die Seite ueber deren Ursprung und stellt `setOffline` auf
// "Verbindung der Weiterleitung kappen" um. Fuer den Worker und die Seite ist das ein
// echter Netzfehler (TypeError im fetch), genau wie ohne Empfang -- nur eben unterhalb
// des Browsers statt in dessen Fehlerbehandlung.
import { test as basis, type APIResponse, type BrowserContext, type Page, type Route } from '@playwright/test';
import { starteAuslieferung, type Auslieferung, type ZurueckgehalteneAntwort } from './pwaHelpers.ts';

type Rahmen = { netz: Auslieferung | null };

export const test = basis.extend<Rahmen>({
	netz: [
		async ({ browserName }, use, testInfo) => {
			if (browserName !== 'webkit') {
				await use(null);
				return;
			}
			const ziel = testInfo.project.use.baseURL ?? 'http://localhost:4173';
			const a = await starteAuslieferung(ziel, { speicherOffenHalten: true });
			try {
				await use(a);
			} finally {
				await a.schliessen();
			}
		},
		{ scope: 'test' }
	],
	baseURL: async ({ baseURL, netz }, use) => {
		await use(netz ? netz.origin : baseURL);
	},
	context: async ({ context, netz }, use) => {
		if (netz) await stelleGeraetNach(context, netz);
		await use(context);
	}
});

/**
 * `setOffline` fuer WebKit: Verbindung kappen UND dem Programm dasselbe melden wie ein
 * Geraet ohne Empfang (`navigator.onLine` false, Ereignis `offline`). Ohne die Meldung
 * reagierte die App nicht, weil die gekappte Weiterleitung fuer den Browser kein
 * Netzwechsel ist. Der Merker liegt im Cookie, damit er auch neue Dokumente erreicht.
 */
async function stelleGeraetNach(context: BrowserContext, netz: Auslieferung): Promise<void> {
	await context.addInitScript(() => {
		Object.defineProperty(navigator, 'onLine', {
			configurable: true,
			get: () => !document.cookie.includes('gz_e2e_offline=1')
		});
	});
	context.setOffline = async (offline: boolean) => {
		if (offline) {
			await context.addCookies([{ name: 'gz_e2e_offline', value: '1', url: netz.origin }]);
			netz.trenne();
		} else {
			netz.verbinde();
			await context.clearCookies({ name: 'gz_e2e_offline' });
		}
		const ereignis = offline ? 'offline' : 'online';
		for (const seite of context.pages()) {
			// Seiten mitten im Laden nehmen das Ereignis nicht an -- sie lesen den Merker selbst.
			await seite.evaluate((t) => window.dispatchEvent(new Event(t)), ereignis).catch(() => {});
		}
	};
}

/**
 * Kein Netz fuer JEDEN Abruf, auch fuer den Worker. Chromium: `route`/`abort` (laesst den
 * HTTP-Zwischenspeicher nicht antworten). WebKit: `route` sieht Abrufe des Workers nicht,
 * darum wird die Weiterleitung gekappt. Rueckgabe stellt das Netz wieder her.
 */
export async function netzWeg(
	context: BrowserContext,
	netz: Auslieferung | null
): Promise<() => Promise<void>> {
	if (netz) {
		netz.trenne();
		return async () => netz.verbinde();
	}
	await context.route('**/*', (route) => route.abort());
	return () => context.unroute('**/*');
}

/**
 * Stoert genau den Endpunkt `pfad`: mit Antwort (`status`, `body`) oder mit Netzfehler
 * (`status` 0). Gleicher Grund wie bei `netzWeg`, warum WebKit die Weiterleitung nutzt.
 */
export async function stoereEndpunkt(
	context: BrowserContext,
	netz: Auslieferung | null,
	pfad: string,
	status: number,
	body?: string
): Promise<() => Promise<void>> {
	if (netz) {
		netz.stoereSeite(pfad, status, body);
		return async () => netz.entstoeren();
	}
	const muster = `**${pfad}`;
	await context.route(muster, (route) =>
		status === 0
			? route.abort('failed')
			: route.fulfill({ status, contentType: 'application/json', body })
	);
	return () => context.unroute(muster);
}

/**
 * Holt die Antworten auf `pfad` MIT Netz und haelt sie bis `ausliefern` zurueck.
 * Chromium: `page.route`. WebKit: die Weiterleitung (Grund wie bei `netzWeg`).
 */
export async function halteAntwort(
	page: Page,
	netz: Auslieferung | null,
	pfad: string
): Promise<ZurueckgehalteneAntwort> {
	if (netz) return netz.halteZurueck(pfad);
	const gehalten: { route: Route; antwort: APIResponse }[] = [];
	let melde!: () => void;
	const eingetroffen = new Promise<void>((r) => (melde = r));
	await page.route(`**${pfad}*`, async (route) => {
		let antwort: APIResponse;
		try {
			antwort = await route.fetch();
		} catch {
			// Erst nach dem Netzverlust gestellte Anfrage: scheitert wie ohne Netz.
			await route.abort('internetdisconnected');
			return;
		}
		gehalten.push({ route, antwort });
		melde();
	});
	return {
		eingetroffen,
		async ausliefern() {
			for (const { route, antwort } of gehalten) await route.fulfill({ response: antwort });
		}
	};
}
