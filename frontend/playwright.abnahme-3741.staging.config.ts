import { defineConfig } from '@playwright/test';
import { assertNotProdBaseURL } from './e2e/prodUrlGuard';
// Issue #3741 (Spec docs/specs/modules/rework_3741_wertebereiche_speicherung_entfernen.md): Staging-Abnahme AC-9,
// Reiterwechsel-Flush im Orte-Hub nach dem Rückbau der Wertebereiche-Speicherung. Nur /e2e-verify gegen Staging.
//   ssh henemm-pruefen spec-run playwright.abnahme-3741.staging.config.ts e2e/abnahme-3741.staging.spec.ts
// #2961: Zugangsdaten liest erst die Spec zur Laufzeit.
const baseURL = process.env.GZ_SVELTE_BASE ?? 'https://staging.gregor20.henemm.com';
assertNotProdBaseURL(baseURL);

export default defineConfig({
	testDir: 'e2e',
	testMatch: /abnahme-3741\.staging\.spec\.ts/,
	timeout: 180_000,
	retries: 0,
	workers: 1,
	use: { baseURL, headless: true, locale: 'de-DE', ignoreHTTPSErrors: true, serviceWorkers: 'block' }
});
