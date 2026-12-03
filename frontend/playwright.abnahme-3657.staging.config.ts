import { defineConfig } from '@playwright/test';
import { assertNotProdBaseURL } from './e2e/prodUrlGuard';
// Issue #3657 (Spec docs/specs/modules/feat_3657_orte_hilfe_willkommen.md): Staging-Abnahme
// Hilfeseite und Willkommen-Karte nennen „Orte-Abo“/„locations subscription“ (AC-1, AC-2), DE und EN
// (`spec-run … --lang en` setzt RUNLANG=en). Nur /e2e-verify gegen Staging, nie Produktion.
//   ssh henemm-pruefen spec-run playwright.abnahme-3657.staging.config.ts e2e/abnahme-3657.staging.spec.ts [--lang en]
//
// #2961: Zugangsdaten (nginx-Schranke, Konten) liest erst die Spec zur Laufzeit, nie diese Config
// beim Sammeln; die Spec baut ihre Kontexte deshalb selbst mit httpCredentials.
const baseURL = process.env.GZ_SVELTE_BASE ?? 'https://staging.gregor20.henemm.com';
assertNotProdBaseURL(baseURL);
const englisch = process.env.RUNLANG === 'en';

export default defineConfig({
	testDir: 'e2e',
	testMatch: /abnahme-3657\.staging\.spec\.ts/,
	timeout: 180_000,
	retries: 0,
	// Ein Wegwerf-Nutzer je Lauf, Tests bauen aufeinander auf: seriell, ein Worker.
	workers: 1,
	use: {
		baseURL,
		headless: true,
		locale: englisch ? 'en-US' : 'de-DE',
		ignoreHTTPSErrors: true,
		serviceWorkers: 'block'
	}
});
