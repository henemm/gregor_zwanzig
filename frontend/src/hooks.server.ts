import { createHash } from 'node:crypto';
import { redirect, type Handle } from '@sveltejs/kit';
import { env } from '$env/dynamic/private';
import { verifySession } from '$lib/auth.js';
import { assertSessionSecretConfigured } from '$lib/sessionSecretGate.js';
import { resolveLang } from '$lib/i18n/resolveLang.js';
import { sicherheitsKopfzeilenSetzen } from '$lib/server/sicherheitsKopfzeilen.js';
import { OAUTH_METADATEN_PFADE } from '$lib/server/oauthMetadaten.js';
import { FUNKTIONEN_PFADE } from '$lib/funktionen_seiten.js';

assertSessionSecretConfigured(env.GZ_SESSION_SECRET, env.GZ_TEST_FIXTURE_DIR);

/**
 * Issue #2131 — Mandantenkennung fuer den Gerätespeicher (ADR-0003).
 *
 * Der Service Worker kennt den angemeldeten Nutzer nicht; `page.data` sieht er
 * nicht, und das Sitzungs-Cookie selbst zu deuten waere eine zweite
 * Wahrheitsquelle. Darum haengt die Kennung an der Antwort, die dieselbe
 * signierte Sitzung ohnehin schon autorisiert hat. Gehasht, weil im
 * Gerätespeicher kein Klarname stehen muss.
 */
const MANDANT_HEADER = 'x-gz-mandant';

/**
 * Issue #2520 / #3319 — oeffentliche Seiten fuer Ausgeloggte: exakt `/`
 * (Startseite), exakt `/funktionen` und exakt `/funktionen/<slug>` je Seite der
 * Seitenliste (`$lib/funktionen_seiten`, dieselbe Quelle wie Uebersicht und
 * Navigation). Bewusst ein Set exakter Pfade, KEIN `startsWith`:
 * `/funktionen/unbekannt`, `/funktionen/trips/x`, `/funktionenx`, `/funktionen/`
 * bleiben geschuetzt. Kein userId, kein Mandant-Header (#2131).
 */
// Issue #4133: exakt `/datenschutz` (Datenschutzseite); `/datenschutz/x` bleibt geschuetzt.
const OEFFENTLICHE_SEITEN: ReadonlySet<string> = new Set(['/', '/datenschutz', ...FUNKTIONEN_PFADE]);

function mandantenKennung(userId: string): string {
	return createHash('sha256').update(userId).digest('hex').slice(0, 16);
}

const kern: Handle = async ({ event, resolve: weiter }) => {
	// Issue #2647 (i18n S2) — Sprache je Anfrage: Cookie gz_lang > Accept-Language > de.
	// Fuer Angemeldete ueberschreibt +layout.server.ts sie mit der Profilsprache;
	// darum liest transformPageChunk `locals.lang` erst beim Ersetzen von %lang%.
	event.locals.lang = resolveLang({
		cookie: event.cookies.get('gz_lang'),
		acceptLanguage: event.request.headers.get('accept-language')
	});
	const resolve = (ev: typeof event) =>
		weiter(ev, { transformPageChunk: ({ html }) => html.replace('%lang%', ev.locals.lang) });

	const publicPaths = ['/login', '/register', '/logout', '/forgot-password', '/reset-password', '/verify-email', '/magic-link', '/magic-link/verify', '/lang', '/version-notizen'];
	// Issue #3281: OAuth-Metadaten des MCP-Konnektors (Claude-App ohne Sitzung).
	if (publicPaths.includes(event.url.pathname) || OAUTH_METADATEN_PFADE.has(event.url.pathname)) {
		const response = await resolve(event);
		const ct = response.headers.get('content-type') ?? '';
		if (ct.includes('text/html')) {
			response.headers.set('cache-control', 'no-cache');
		}
		return response;
	}

	// Der Fallback traegt nur noch den Fixture-/E2E-Pfad: dort laeuft auch die
	// Go-API mit ihrem envconfig-Default, beide Seiten muessen dasselbe Secret
	// benutzen. Ausserhalb davon hat der Top-Level-Gate den Prozess schon
	// beendet, bevor handle je aufgerufen wird.
	const secret = env.GZ_SESSION_SECRET ?? 'dev-secret-change-me';
	const session = event.cookies.get('gz_session');
	const result = session ? verifySession(session, secret) : null;

	if (!result) {
		// Issue #2520 / #3319 — oeffentliche Seiten ausser den Auth-Pfaden: exakt
		// `/` und exakt die Funktionsseiten (Query egal). Bewusst KEIN `startsWith`;
		// kein userId, kein Mandant-Header (#2131).
		if (OEFFENTLICHE_SEITEN.has(event.url.pathname)) {
			const oeffentlich = await resolve(event);
			if ((oeffentlich.headers.get('content-type') ?? '').includes('text/html')) {
				oeffentlich.headers.set('cache-control', 'no-cache');
			}
			return oeffentlich;
		}
		redirect(302, '/login');
	}

	event.locals.userId = result.userId;
	const response = await resolve(event);
	const ct = response.headers.get('content-type') ?? '';
	if (ct.includes('text/html')) {
		response.headers.set('cache-control', 'no-cache');
	}
	// Issue #2131: an JEDE authentifizierte Nicht-`/api/`-Antwort — also an die
	// Seitenantwort UND an die `__data.json`-Antwort der Client-Navigation
	// (SvelteKit setzt `url.pathname` dabei auf den Seitenpfad). `/api/` bleibt
	// aussen vor: diese Antworten legt der Worker grundsaetzlich nicht ab.
	if (!event.url.pathname.startsWith('/api/')) {
		response.headers.set(MANDANT_HEADER, mandantenKennung(result.userId));
	}
	return response;
};

/**
 * Issue #2961 (FE6): jede Antwort traegt die Sicherheits-Kopfzeilen. Eine
 * geworfene Umleitung (z. B. auf /login) laeuft unveraendert durch SvelteKit.
 */
export const handle: Handle = async (eingabe) => sicherheitsKopfzeilenSetzen(await kern(eingabe));
