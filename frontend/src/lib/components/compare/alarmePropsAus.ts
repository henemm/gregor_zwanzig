// Alarm-Kanal-Bestand eines Orts-Vergleichs aus dem gespeicherten Preset.
//
// Der Dateiname stammt vom frueheren Prop-Buendel `alarmePropsAus` des alten
// Alarme-Bausteins (Issue #2276 S6c); Buendel und Baustein sind mit #3969 geloescht.
//
// gz-eigenstaendig: liest das Vergleichs-Preset; Trip-Pendant ist
// shared/alarme-tab/tripChannelReconstruction.ts (reconstructTripAlertChannels).
//
// Kein Browser-/SvelteKit-Import — lauffähig unter node --experimental-strip-types.

import type { AlertChannelState } from '../shared/alarme-tab/alertChannelState.ts';

/**
 * Issue #2293 Scheibe S2 (Implementation Details Abschnitt 3) — Vorbild
 * `shared/alarme-tab/tripChannelReconstruction.ts::reconstructTripAlertChannels`.
 * Vorrang `preset.alert_channels` (seit der Go-Materialisierung bei JEDEM
 * geladenen Preset gesetzt) — 1:1 uebernommen, KEIN hartes `email:true`.
 * Defense-in-Depth-Rueckfall auf die flachen `send_telegram`/`send_sms`/
 * `send_premium_sms`-Felder (E-Mail dabei immer `true`) fuer den nur noch
 * theoretischen Fall eines Rohobjekts ohne `alert_channels`.
 */
export function reconstructCompareAlertChannels(preset: {
	alert_channels?: { email?: boolean; telegram?: boolean; sms?: boolean; premium_sms?: boolean } | null;
	send_telegram?: boolean;
	send_sms?: boolean;
	send_premium_sms?: boolean;
}): AlertChannelState {
	const ac = preset.alert_channels;
	if (ac) {
		return {
			email: ac.email ?? false,
			telegram: ac.telegram ?? false,
			sms: ac.sms ?? false,
			premium_sms: ac.premium_sms ?? false
		};
	}
	return {
		email: true,
		telegram: preset.send_telegram ?? false,
		sms: preset.send_sms ?? false,
		premium_sms: preset.send_premium_sms ?? false
	};
}
