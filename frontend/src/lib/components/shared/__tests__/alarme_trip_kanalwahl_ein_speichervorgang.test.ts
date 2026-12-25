// #1895 S3b1, Speicherweg Trip (AC-42, 47, 59): `AlarmeDeliveryState.metricChannelsDiff` landet als
// Top-Level `alert_metric_channels` nur bei nicht-leerem Diff. Die Faelle am alten AlarmeTab (AC-54) sind
// mit ihm entfallen (#3969).
// AC-59: fakeTripServer kennt nur Ressourcen-IDs, keine Nutzer — bewiesen ist die Trennung A/B
// auf dem Speicherweg; user_id aus dem Auth-Kontext sichert der Go-Handler (nicht hier).

import { test } from 'node:test';
import assert from 'node:assert/strict';
import { buildAlarmeDeliveryPayload } from '../alarme-tab/alarmeDeliveryPayload.ts';
import { createFakeTripServer } from '../../../__tests__/fakeTripServer.ts';

const TG = { email: false, telegram: true, sms: false, premium_sms: false };
const MAIL = { email: true, telegram: false, sms: false, premium_sms: false };
const basis = (diff?: Record<string, unknown>) =>
	buildAlarmeDeliveryPayload({ officialWarningsEnabled: false, channels: MAIL, metricLevels: { wind_gust: 'hoch' },
		...(diff !== undefined ? { metricChannelsDiff: diff } : {}) } as never) as Record<string, unknown>;

test('AC-47: Trip-PUT trägt alert_metric_channels Top-Level (nicht in display_config), ohne Änderung fehlt es', () => {
	const mit = basis({ thunder: TG });
	assert.deepStrictEqual(mit.alert_metric_channels, { thunder: TG });
	assert.ok(!('alert_metric_channels' in (mit.display_config as object)), 'nie unter display_config');
	assert.ok(!('alert_metric_channels' in basis({})), 'leerer Diff ⇒ Feld fehlt');
	assert.ok(!('alert_metric_channels' in basis()), 'kein Diff ⇒ Feld fehlt');
});

test('AC-59/AC-42: B ändert, speichert und rollt zurück — A bleibt unverändert, B behält snowfall_limit', async () => {
	const server = createFakeTripServer({ merge: true });
	server.seed('trip-a', { name: 'A', alert_metric_channels: { gust: TG } });
	server.seed('trip-b', { name: 'B', alert_metric_channels: { gust: MAIL, snowfall_limit: MAIL } });
	server.install();
	try {
		const put = (id: string, body: unknown) =>
			fetch(`/api/trips/${id}`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
		await put('trip-b', basis({ thunder: TG }));
		assert.deepStrictEqual(server.stand('trip-b').alert_metric_channels, { gust: MAIL, snowfall_limit: MAIL, thunder: TG });
		await put('trip-b', basis({ thunder: null }));
		assert.deepStrictEqual(server.stand('trip-b').alert_metric_channels, { gust: MAIL, snowfall_limit: MAIL, thunder: null });
		assert.deepStrictEqual(server.stand('trip-a').alert_metric_channels, { gust: TG }, 'A darf sich nie ändern');
	} finally {
		server.restore();
	}
});
