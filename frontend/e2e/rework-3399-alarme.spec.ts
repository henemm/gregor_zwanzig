// E2E (Staging) — Issue #3399 S1, AC-1: „Alarm ab" beim Anlegen kommt aus der Vorlage, die der
// SERVER aufgelöst hat (POST /api/ampel/aufloesung), nie aus einer im Frontend errechneten.
// Spec: docs/specs/modules/rework_3399_vorlage_aufloesung.md (Test Plan „Live", AC-1).
//
// #3962: „Alarm ab" steht beim Anlegen nur noch im Schritt Wetter (der alte Alarme-Block im Schritt Zustellung
// ist entfallen). Gemessen wird je kind: das gewaehlte Segment `wetter-alarm-ab-<metrik>-<stufe>`. Der Test
// ermittelt die Soll-Stufe selbst: die Anfrage, die die Seite an die Aufloesung stellt, wird mitgeschnitten
// und mit der angemeldeten Sitzung erneut gestellt; die Vorlage muss in GET /api/templates stehen.
// Wegwerf-Daten (Praefix E2E-GZ-), kein fester Schlaf, nie gegen Produktion.
//
//   cd frontend && npx playwright test --config playwright.3399.staging.config.ts rework-3399-alarme

import { test, expect, type Page, type Request } from '@playwright/test';
import { ANLEGE_SEL, anlegenPflicht, cleanupTracked, E2E_TEST_PREFIX, HUB_KINDS, type HubKind } from './helpers';
import { DESKTOP } from './s3b2795-zustellung.helpers';

const AUFLOESUNG = '/api/ampel/aufloesung';
/** Alarmfaehige Groessen (Katalog-ID der Ampel); geprueft wird, was in der Auswahl steht. */
const METRIKEN = ['gust', 'precipitation', 'temperature', 'thunder'];
const STUFEN = ['never', 'yellow', 'orange', 'red'];

test.afterEach(async ({ page }) => {
	await cleanupTracked(page.request);
});

// Sprachneutral: Trip-Reiter über data-testid (`trip-new-tab-<id>`), nicht über das übersetzte Label.
function reiterSel(page: Page, kind: HubKind, id: string) {
	return kind === 'route' ? page.locator(`.tn-desktop [data-testid="trip-new-tab-${id}"]`) : ANLEGE_SEL[kind].reiter(page, id);
}

async function schritt(page: Page, kind: HubKind, id: string): Promise<void> {
	await reiterSel(page, kind, id).click();
	await expect.poll(async () => (await ANLEGE_SEL[kind].zustand(reiterSel(page, kind, id))).aktiv, { timeout: 10_000 }).toBe(true);
}

for (const kind of HUB_KINDS) {
	test(`AC-1 (${kind}): „Alarm ab" zeigt die Stufe der vom Server aufgelösten Vorlage, nie „—"`, async ({ page }) => {
		const anfragen: Request[] = [];
		page.on('request', (r) => {
			if (r.method() === 'POST' && new URL(r.url()).pathname === AUFLOESUNG) anfragen.push(r);
		});
		await anlegenPflicht(page, kind, { name: `${E2E_TEST_PREFIX}R3399-${kind}-${Date.now()}`, viewport: DESKTOP });
		await schritt(page, kind, 'wetter');

		const reiter = ANLEGE_SEL[kind].inhalt['wetter-metriken'](page);
		await expect(reiter, 'Reiter Wetter fehlt im Schritt Wetter').toBeVisible({ timeout: 15_000 });
		await expect(reiter.locator('[data-testid^="wetter-alarm-ab-"]').first(), 'keine „Alarm ab"-Wahl im Schritt Wetter').toBeVisible({ timeout: 15_000 });

		// Die Seite hat die Aufloesung wirklich befragt; dieselbe Anfrage stellt der Test selbst.
		await expect.poll(() => anfragen.length, { message: 'kein POST /api/ampel/aufloesung', timeout: 15_000 }).toBeGreaterThan(0);
		const antwort = await page.request.post(AUFLOESUNG, { data: anfragen[0].postDataJSON() });
		expect(antwort.ok(), `Aufloesung HTTP ${antwort.status()}`).toBeTruthy();
		const erg = ((await antwort.json()) as { ergebnisse: { vorlage_id: string; ampel: { metrics: Record<string, { alarm_ab?: string }> } }[] }).ergebnisse[0];
		expect(erg.vorlage_id, 'Server liefert eine Vorlagen-ID').toBeTruthy();

		// Die aufgeloeste Vorlage ist eine echte Vorlage des Nutzers/Systems.
		const vorlagen = (await (await page.request.get('/api/templates')).json()) as { id?: string; ampel?: { metrics?: Record<string, { alarm_ab?: string }> } }[];
		const vorlage = vorlagen.find((v) => v.id === erg.vorlage_id);
		expect(vorlage, `Vorlage ${erg.vorlage_id} nicht in /api/templates`).toBeTruthy();

		let geprueft = 0;
		for (const metrik of METRIKEN) {
			if ((await reiter.getByTestId(`wetter-zeile-${metrik}`).count()) === 0) continue; // nicht in der Auswahl
			const soll = erg.ampel.metrics?.[metrik]?.alarm_ab ?? vorlage?.ampel?.metrics?.[metrik]?.alarm_ab ?? 'never';
			expect(STUFEN, `${metrik}: unbekannte Soll-Stufe`).toContain(soll);
			await expect(
				reiter.getByTestId(`wetter-alarm-ab-${metrik}-${soll}`),
				`${metrik}: Anzeige weicht von der Server-Vorlage ${erg.vorlage_id} ab`
			).toHaveAttribute('aria-checked', 'true');
			geprueft++;
		}
		expect(geprueft, 'keine Ampel-Zeile geprueft').toBeGreaterThan(0);
	});
}
