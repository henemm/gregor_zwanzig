// gz-eigenstaendig: prüft beide Anlegeseiten (/trips/new, /compare/new) mit denselben Schritten
// E2E (Staging) — der Block „Kanäle je Wettergröße" kehrt im Anlegen nicht zurück (#3962).
//
// Die Bedien-Fälle im Trip- und Ortsvergleich-Hub (#1895 S3b1, AC-52/54/55/62) sind mit dem alten
// Alarme-Baustein entfallen (#3969); den Speicherweg des Felds `alert_metric_channels` prüfen die
// Kern-Tests (shared/__tests__/alarme_vergleich_kanalwahl_speicherweg.test.ts und
// alarme_trip_kanalwahl_ein_speichervorgang.test.ts).
//
// Sprache: Cookie gz_lang (Standard de; GZ_LANG=en für die EN-Variante).
//
// Ausführen (gegen Staging, aus frontend/):
//   set -a; source /home/hem/gregor_zwanzig/.claude/validator.env; set +a
//   (GZ_AUTH_USER/GZ_AUTH_PASS = Staging-.env /home/hem/gregor_zwanzig_staging/.env)
//   npx playwright test --config=e2e/playwright.kanal-je-wettergroesse-block.staging.config.ts

import { test, expect } from '@playwright/test';
import { ANLEGE_SEL, anlegenPflicht, cleanupTracked } from './helpers';

const LANG = (process.env.GZ_LANG ?? 'de') === 'en' ? 'en' : 'de';
const MOBIL = { width: 390, height: 844 };
const DESKTOP = { width: 1280, height: 900 };

test.beforeEach(async ({ context, baseURL }) => {
	await context.addCookies([{ name: 'gz_lang', value: LANG, url: baseURL ?? 'https://staging.gregor20.henemm.com' }]);
});
test.afterAll(async ({ request }) => await cleanupTracked(request));

// ── Anlegen-Seiten: der Block ist entfallen (#3962) ─────────────────────────
//
// „Kanäle je Wettergröße" steht beim Anlegen nicht mehr (PO 2026-11-12, feat_2795_s3b_teil1 AC-27; Spec
// feat-3962-anlegen-ohne-alarme-baustein). Die früheren Fälle AC-54/55/58/76 auf /trips/new und /compare/new
// haben keine Bedienstelle mehr; geprüft wird, dass der Block dort nicht zurückkehrt.

for (const kind of ['route', 'vergleich'] as const) {
	for (const l of [{ mobil: true, vp: MOBIL, name: 'mobil' }, { mobil: false, vp: DESKTOP, name: 'Desktop' }]) {
		test(`#3962: Anlege-Seite ${ANLEGE_SEL[kind].url} (${l.name}) — kein Block „Kanäle je Wettergröße" im Schritt Zustellung`, async ({ page }) => {
			await anlegenPflicht(page, kind, { name: `E2E-GZ-3962-ohne-Kanalblock-${Date.now()}`, mobil: l.mobil, viewport: l.vp });
			for (const reiter of ['wetter', 'zustellung']) await ANLEGE_SEL[kind].reiter(page, reiter, l.mobil).click({ force: true });
			await expect(page.locator('[data-testid="zustellung-kanal-tabelle"]:visible')).toHaveCount(1, { timeout: 15_000 });
			await expect(page.getByTestId('kanal-block')).toHaveCount(0);
			await expect(page.getByTestId('alarme-tab')).toHaveCount(0);
		});
	}
}
