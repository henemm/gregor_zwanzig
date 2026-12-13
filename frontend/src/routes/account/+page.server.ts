import type { PageServerLoad } from './$types.js';
import { env } from '$env/dynamic/private';
import { apiBase as API } from '$lib/server/apiBase.js';
import { deriveLinkCodeExists, deriveLinkCodeLegacy } from '$lib/utils/premiumSmsLinkCodeHelpers';


/** Fallback templates when /api/templates is not available (yet). */
const FALLBACK_TEMPLATES = [
	{ id: 'alpen-trekking', label: 'Alpen-Trekking', metrics: ['temperature','wind_chill','wind','gust','precipitation','thunder','cape','rain_probability','snowfall_limit','freezing_level','cloud_total','cloud_low','visibility','uv_index'] },
	{ id: 'wandern', label: 'Wandern', metrics: ['temperature','humidity','wind','gust','precipitation','rain_probability','cloud_total','sunshine','uv_index'] },
	{ id: 'skitouren', label: 'Skitouren', metrics: ['temperature','wind_chill','wind','gust','precipitation','fresh_snow','snow_depth','snowfall_limit','freezing_level','cloud_total','cloud_low','visibility'] },
	{ id: 'wintersport', label: 'Wintersport', metrics: ['temperature','wind_chill','wind','gust','precipitation','fresh_snow','snow_depth','cloud_total','sunshine','visibility'] },
	{ id: 'radtour', label: 'Radtour', metrics: ['temperature','wind','wind_direction','gust','precipitation','rain_probability','thunder','cape','cloud_total','sunshine','uv_index'] },
	{ id: 'wassersport', label: 'Wassersport', metrics: ['temperature','wind','gust','wind_direction','precipitation','rain_probability','thunder','cape','cloud_total','visibility'] },
	{ id: 'allgemein', label: 'Allgemein', metrics: ['temperature','wind','gust','precipitation','rain_probability','cloud_total','sunshine'] },
];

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

	const templates = Array.isArray(apiTemplates) ? apiTemplates : FALLBACK_TEMPLATES;
	const metricPresets = Array.isArray(presets) ? presets : [];
	const premiumSmsLinkCodeExists = deriveLinkCodeExists(linkCodeResult);
	const premiumSmsLinkCodeLegacy = deriveLinkCodeLegacy(linkCodeResult);

	return { profile, scheduler, health, templates, trips, comparePresets, locations, metricPresets, premiumSmsLinkCodeExists, premiumSmsLinkCodeLegacy, smsDailyUsage };
};
