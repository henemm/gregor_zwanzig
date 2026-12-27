import type { PageServerLoad } from './$types.js';
import { env } from '$env/dynamic/private';
import { apiBase as API } from '$lib/server/apiBase.js';
import { deriveLinkCodeExists, deriveLinkCodeLegacy } from '$lib/utils/premiumSmsLinkCodeHelpers';


export const load: PageServerLoad = async ({ cookies }) => {
	const session = cookies.get('gz_session');
	const h = { headers: { Cookie: `gz_session=${session}` } };
	// Issue #3854: /api/health liefert die Version nur mit Status-Token. Eigener
	// Header-Satz nur fuer diesen Aufruf; das Token geht nie an andere Endpunkte
	// oder in die Seitendaten.
	const statusToken = env.GZ_STATUS_TOKEN;
	const healthInit = statusToken
		? { headers: { ...h.headers, 'X-GZ-Status-Token': statusToken } }
		: h;

	const [profile, scheduler, health, apiTemplates, trips, comparePresets, locations, presets, linkCodeResult, smsDailyUsage] =
		await Promise.all([
			fetch(`${API()}/api/auth/profile`, h).then(r => r.ok ? r.json() : null).catch(() => null),
			// Issue #2155 S2: eigener Laufzustand; der volle Status braucht das Maschinen-Token.
			fetch(`${API()}/api/scheduler/status/me`, h).then(r => r.ok ? r.json() : null).catch(() => null),
			fetch(`${API()}/api/health`, healthInit).then(r => r.ok ? r.json() : null).catch(() => null),
			fetch(`${API()}/api/templates`, h).then(r => r.ok ? r.json() : null).catch(() => null),
			fetch(`${API()}/api/trips`, h).then(r => r.ok ? r.json() : []).catch(() => []),
			// Issue #1250 Scheibe 0 (AC-2): Zähler zählt die echten ComparePresets
			// statt des stillgelegten Legacy-Drittstacks /api/subscriptions (#1131).
			fetch(`${API()}/api/compare/presets`, h).then(r => r.ok ? r.json() : []).catch(() => []),
			fetch(`${API()}/api/locations`, h).then(r => r.ok ? r.json() : []).catch(() => []),
			fetch(`${API()}/api/metric-presets`, h).then(r => r.ok ? r.json() : []).catch(() => []),
			// Issue #2154 Scheibe B (AC-10): fail-closed — null (Netzfehler/Non-200)
			// normalisiert deriveLinkCodeExists() auf true.
			fetch(`${API()}/api/auth/premium-sms-link-code`, h).then(r => r.ok ? r.json() : null).catch(() => null),
			// Issue #2412 S4b: Fail-Soft — 204 ohne Rumpf laesst r.json() werfen, .catch liefert null.
			fetch(`${API()}/api/auth/sms-daily-usage`, h).then(r => r.ok ? r.json() : null).catch(() => null),
		]);

	// Issue #4020: keine eingebauten Vorlagen (ADR-0127); ohne API-Antwort leere Liste.
	const templates = Array.isArray(apiTemplates) ? apiTemplates : [];
	const metricPresets = Array.isArray(presets) ? presets : [];
	const premiumSmsLinkCodeExists = deriveLinkCodeExists(linkCodeResult);
	const premiumSmsLinkCodeLegacy = deriveLinkCodeLegacy(linkCodeResult);

	return { profile, scheduler, health, templates, trips, comparePresets, locations, metricPresets, premiumSmsLinkCodeExists, premiumSmsLinkCodeLegacy, smsDailyUsage };
};
