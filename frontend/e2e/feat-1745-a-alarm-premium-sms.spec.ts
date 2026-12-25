// E2E (Staging, Marker `live`) — Issue #1745 Scheibe A: Premium-SMS als
// vierter Kanal in der Alarm-Kanal-Auswahl.
// Spec: docs/specs/modules/fix_1745_a_alarm_kanal_premium_sms_ui.md
//
// Hier bleibt der Mandantentrennungs-Test. Die Bedien-Fälle AC-8, AC-10 und AC-14 klickten im alten
// Alarme-Baustein und sind mit ihm entfallen (#3969). Die Kanal-Tabelle im Reiter Zustellung (Trip und
// Ortsvergleich, je eigener Speicherweg) prüfen die s3b2795-zustellung-Specs.
//
// Ausführen (gegen Staging, aus frontend/):
//   set -a; source /home/hem/gregor_zwanzig/.claude/validator.env; set +a
//   npx playwright test --config=playwright.1745-a.staging.config.ts
// (Die Config selbst legt Phase 6 an — Muster playwright.1273-s4c.staging.config.ts,
//  Setup-Projekt: e2e/feat-1745-a.staging.setup.ts.)

import { test, expect } from '@playwright/test';
import {
	createTestTrip,
	cleanupTracked,
	registriereBestaetigtenZweitnutzer
} from './helpers';
import { wegwerfPasswort } from './stagingZugang';

test.describe('Issue #1745 Scheibe A: Premium-SMS in der Alarm-Kanal-Auswahl', () => {
	test.afterEach(async ({ page }) => {
		await cleanupTracked(page.request);
	});

	// ── Mandantentrennung (Pflicht bei jedem datenbewegenden Endpoint) ───────
	test('Mandantentrennung: der Premium-SMS-Haken von Nutzer A ist für Nutzer B unsichtbar und unschreibbar', async ({
		page: pageA,
		browser
	}) => {
		const suffix = Date.now() + 3;
		let tripAId: string | null = null;
		let ctxB: Awaited<ReturnType<typeof browser.newContext>> | null = null;
		try {
			const today = new Date().toISOString().slice(0, 10);
			const tripA = await createTestTrip(pageA.request, {
				id: `e2e-1745a-mandant-${suffix}`,
				name: `1745A Mandant A ${suffix}`,
				stages: [
					{
						id: `s1745a-m-stage-${suffix}`,
						name: 'Etappe 1',
						date: today,
						waypoints: [
							{ id: `s1745a-m-wp1-${suffix}`, name: 'Start', lat: 46.6, lon: 12.9, elevation_m: 1400 }
						]
					}
				]
			});
			tripAId = tripA.id;

			const putA = await pageA.request.put(`/api/trips/${tripA.id}`, {
				data: { alert_channels: { email: true, telegram: false, sms: false, premium_sms: true } }
			});
			expect(putA.ok(), `Vorbereitungs-PUT (Nutzer A) fehlgeschlagen: ${putA.status()}`).toBeTruthy();

			ctxB = await browser.newContext({ storageState: undefined });
			const pageB = await ctxB.newPage();
			const userB = `e2e1745a${suffix}`;
			// Issue #2271: registrieren → Token ueber AS angemeldete Sitzung holen →
			// bestaetigen → erst dann anmelden. Ohne die Bestaetigung dazwischen
			// antwortet der Login mit 403 (das Gate sitzt in issueSession).
			await registriereBestaetigtenZweitnutzer(pageA.request, pageB.request, userB, wegwerfPasswort());

			// B sieht As Trip nicht.
			const getBOnA = await pageB.request.get(`/api/trips/${tripAId}`);
			expect(getBOnA.status(), 'Nutzer B darf den Trip von A nicht lesen können').toBe(404);

			// B kann As Kanal-Satz nicht überschreiben.
			const putBOnA = await pageB.request.put(`/api/trips/${tripAId}`, {
				data: { alert_channels: { email: true, telegram: true, sms: true, premium_sms: false } }
			});
			expect(putBOnA.status()).toBe(404);

			// As Bestand bleibt unverändert.
			const getA = await pageA.request.get(`/api/trips/${tripAId}`);
			expect(getA.ok()).toBeTruthy();
			expect(((await getA.json()) as { alert_channels?: Record<string, boolean> }).alert_channels?.premium_sms).toBe(
				true
			);
		} finally {
			if (tripAId) await pageA.request.delete(`/api/trips/${tripAId}`).catch(() => {});
			if (ctxB) await ctxB.close();
		}
	});
});
