// Issue #1461 Scheibe S3b-2a — AC-10: der Nutzer sieht je Kanal die
// eingestellte Dringlichkeits-Schwelle und kann sie aendern; die Aenderung
// loest die konsolidierte Speicherung aus (route-Speicherweg).
//
// Reine Logik-Tests (kein DOM-Rendering, keine Mocks, kein Playwright).
// Svelte-5-Komponenten sind ohne @testing-library/svelte (nicht in
// package.json) in diesem Test-Setup nicht mountbar — ADR-0020 zieht daraus
// bewusst die Konsequenz: Unit-Tests bleiben auf reine Funktionen/Helpers
// beschraenkt, UI-Rendering-/Klick-Verhalten gehoert in Playwright-E2E.
//
// Teil C (Klick-Logik applyThresholdChange) und die Stufen-Beschriftung sind mit dem alten
// AlertChannelPicker entfallen (#3969); die Stufenwahl im Reiter Zustellung prueft
// alertChannelVorbelegung.test.ts (T10).
//
// Ausfuehrung:
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types --test \
//     src/lib/components/shared/alarme-tab/alertChannelThresholds.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import {
	resolveAlertChannelThresholds
} from './alertChannelState.ts';
import { buildAlarmeDeliveryPayload } from './alarmeDeliveryPayload.ts';

// ─────────────────────────────────────────────────────────────────────────
// Nachweisbarer Teil A: Zustand — "erkennt er, ab welcher Dringlichkeit
// dieser ihn erreicht" (Startwert 'gering', Bestand wird angezeigt).
// ─────────────────────────────────────────────────────────────────────────
describe('AC-10: resolveAlertChannelThresholds() zeigt den aktuellen Wert je Kanal', () => {
	// Issue #2801 (ADR-0131): Vorbelegung je Kanal statt „alle LOW“ (PO 2026-11-28).
	test('ohne Bestand: E-Mail/Telegram LOW (gering), SMS MODERATE (mittel), Premium-SMS HIGH (hoch)', () => {
		const state = resolveAlertChannelThresholds(null);
		assert.deepEqual(state, { telegram: 'LOW', sms: 'MODERATE', email: 'LOW', premium_sms: 'HIGH' });
	});

	test('mit Bestand: der eingestellte Wert eines Kanals erscheint unveraendert, die anderen behalten ihre Vorbelegung', () => {
		const state = resolveAlertChannelThresholds({ telegram: 'HIGH' });
		assert.equal(state.telegram, 'HIGH', 'telegram muss den Bestandswert HIGH zeigen');
		assert.equal(state.sms, 'MODERATE', 'sms ohne Bestand: Vorbelegung MODERATE (#2801)');
		assert.equal(state.email, 'LOW', 'email ohne Bestand bleibt beim Startwert LOW');
		assert.equal(state.premium_sms, 'HIGH', 'premium_sms ohne Bestand: Vorbelegung HIGH (#2801)');
	});

});

// ─────────────────────────────────────────────────────────────────────────
// Nachweisbarer Teil B: "kann diese Einstellung aendern, und die dadurch
// ausgeloeste Speicherung" — die konsolidierte Payload traegt den
// geaenderten Wert.
// ─────────────────────────────────────────────────────────────────────────
describe('AC-10: eine geaenderte Schwelle erscheint in der gespeicherten Payload', () => {
	test('buildAlarmeDeliveryPayload() sendet alert_channel_thresholds mit allen vier Kanaelen', () => {
		const payload = buildAlarmeDeliveryPayload({
			officialWarningsEnabled: true,
			channels: { email: false, telegram: true, sms: true, premium_sms: false },
			channelThresholds: { email: 'LOW', telegram: 'HIGH', sms: 'MODERATE', premium_sms: 'LOW' }
		}) as { alert_channel_thresholds: Record<string, string> };
		assert.deepEqual(payload.alert_channel_thresholds, {
			email: 'LOW',
			telegram: 'HIGH',
			sms: 'MODERATE',
			premium_sms: 'LOW'
		});
	});

	test('eine hochgesetzte Telegram-Schwelle steht unveraendert (kein Runden/Clamping) in der Payload', () => {
		const payload = buildAlarmeDeliveryPayload({
			officialWarningsEnabled: false,
			channels: { email: true, telegram: true, sms: false, premium_sms: false },
			channelThresholds: { email: 'LOW', telegram: 'HIGH', sms: 'LOW', premium_sms: 'LOW' }
		}) as { alert_channel_thresholds: { telegram: string } };
		assert.equal(
			payload.alert_channel_thresholds.telegram,
			'HIGH',
			'die vom Nutzer gewaehlte Stufe muss unveraendert in der Speicher-Payload stehen'
		);
	});
});
