// Issue #2293 Scheibe S2 (AC-9, #2448): der Alarm-Speicherweg traegt nie das Briefing-Feld
// `send_premium_sms`. Der Schalter-Teil (alarmePropsAus::onChannelToggle) ist mit dem alten
// Alarme-Baustein entfallen (#3969); die Trennung im Reiter Zustellung prueft
// zustellung-tab/__tests__/zustellungSpeicherung.test.ts (Feld-Besitz je Teil).
// Spec: docs/specs/modules/feat_2293_s2_compare_alarm_kanaele.md AC-9
//
// Ausfuehrung:
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types \
//     --test src/lib/components/shared/__tests__/alarme_vergleich_premium_sms_entkoppelt.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { baueAlarmNutzlast, type AlarmSnapshot } from '../alarmeVergleichSpeicherung.ts';
import type { ComparePreset } from '../../../types.ts';

function _preset(overrides: Partial<ComparePreset> = {}): ComparePreset {
	return {
		id: 'cp-2293-ac9',
		name: 'AC9-Test',
		location_ids: ['loc-a'],
		schedule: 'manual',
		profil: 'ALLGEMEIN',
		hour_from: 8,
		hour_to: 17,
		empfaenger: ['a@example.com'],
		forecast_hours: 48,
		created_at: '2026-01-01T00:00:00Z',
		corridors: [],
		...overrides
	} as ComparePreset;
}

describe('AC-9: die Alarm-Nutzlast selbst enthaelt niemals send_premium_sms', () => {
	test('baueAlarmNutzlast sendet kein send_premium_sms, auch wenn preset einen Stale-Wert traegt', () => {
		// preset traegt einen (moeglicherweise veralteten) Briefing-Premium-SMS-
		// Wert — der Alarme-Reiter darf ihn nie zurueckschreiben (Abschnitt 4 der
		// Spec, Payload-Trennung).
		const preset = _preset({ send_premium_sms: true } as Partial<ComparePreset>);
		const current: AlarmSnapshot = {
			officialAlertsEnabled: true,
			officialWarningsEnabled: false,
			radarAlertEnabled: false,
			metricAlertLevels: {},
			telegramStyle: 'rich',
			sendTelegram: false,
			sendSms: false,
			sendPremiumSms: false,
			channelThresholds: {}
		};
		const { body } = baueAlarmNutzlast(preset, current);

		assert.ok(
			!('send_premium_sms' in body),
			'AC-9/Abschnitt 4: die Alarm-Nutzlast darf send_premium_sms (Briefing-Feld) NIE enthalten — ' +
				`gefunden: ${JSON.stringify((body as unknown as Record<string, unknown>).send_premium_sms)}`
		);
	});
});
