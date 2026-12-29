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
import { test as basis } from '@playwright/test';
import { starteAuslieferung, type Auslieferung } from './pwaHelpers.ts';

type Rahmen = { netz: Auslieferung | null };

export const test = basis.extend<Rahmen>({
	netz: [
		async ({ browserName }, use, testInfo) => {
			if (browserName !== 'webkit') {
				await use(null);
				return;
			}
			const ziel = testInfo.project.use.baseURL ?? 'http://localhost:4173';
			const a = await starteAuslieferung(ziel);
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
		if (netz) {
			context.setOffline = async (offline: boolean) => {
				if (offline) netz.trenne();
				else netz.verbinde();
			};
		}
		await use(context);
	}
});
