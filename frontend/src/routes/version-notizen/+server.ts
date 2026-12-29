// Issue #4150 (Epic #4120, S3) — Neuigkeiten der WARTENDEN Version, frisch vom Netz.
// Oeffentlich (ohne Anmeldung, `publicPaths` in hooks.server.ts), nur die oeffentlichen Texte
// des Katalogs, kein Nutzerbezug, nie zwischengespeichert; ausserhalb /api, der Service Worker
// reicht sie als Netz-Anfrage ohne Ablage durch (Regel 5). Spec: docs/specs/modules/was_ist_neu.md
import { json } from '@sveltejs/kit';
import { version } from '$app/environment';
import { eintraege } from '$lib/neuigkeiten/neuigkeiten';
import { notizenFuer } from '$lib/pwa/versionNotizen';
import { resolveLang } from '$lib/i18n/resolveLang';
import type { Lang } from '$lib/i18n/locale';
import type { RequestHandler } from './$types';

export const GET: RequestHandler = ({ url, request }) => {
	// `?lang=` gewinnt, sonst die Browsersprache; bewusst NICHT locals.lang: das haengt am
	// Cookie, die Sprache des Hinweises ist aber die der Oberflaeche, die der Client mitgibt.
	const gewuenscht = url.searchParams.get('lang');
	const lang: Lang =
		gewuenscht === 'de' || gewuenscht === 'en'
			? gewuenscht
			: resolveLang({ acceptLanguage: request.headers.get('accept-language') });
	return json(notizenFuer(eintraege(lang), lang, version), {
		headers: { 'cache-control': 'no-store' }
	});
};
