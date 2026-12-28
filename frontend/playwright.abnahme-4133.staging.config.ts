import { defineConfig } from '@playwright/test';
import { assertNotProdBaseURL } from './e2e/prodUrlGuard';
// Issue #4133: Staging-Abnahme Datenschutzseite /datenschutz. Nur /e2e-verify gegen Staging.
//   ssh henemm-pruefen spec-run playwright.abnahme-4133.staging.config.ts e2e/abnahme-4133.staging.spec.ts
const baseURL = process.env.GZ_SVELTE_BASE ?? 'https://staging.gregor20.henemm.com';
assertNotProdBaseURL(baseURL);

export default defineConfig({
	testDir: 'e2e',
	testMatch: /abnahme-4133\.staging\.spec\.ts/,
	timeout: 120_000,
	retries: 0,
	workers: 1,
	use: { baseURL, headless: true, locale: 'de-DE', ignoreHTTPSErrors: true, serviceWorkers: 'block' }
});
