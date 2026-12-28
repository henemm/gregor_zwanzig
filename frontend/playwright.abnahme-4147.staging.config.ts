import { defineConfig } from '@playwright/test';
import { assertNotProdBaseURL } from './e2e/prodUrlGuard';
// Issue #4147 (Epic #4120 S0, Spec docs/specs/modules/was_ist_neu.md AC-1/AC-2): Staging-Abnahme der
// Rangfolge der Systemhinweise (Update zuerst), mobil 393 px und Desktop, DE und EN
// (`spec-run … --lang en` setzt RUNLANG=en). Nur /e2e-verify gegen Staging, nie Produktion.
//   ssh henemm-pruefen spec-run playwright.abnahme-4147.staging.config.ts e2e/abnahme-4147.staging.spec.ts [--lang en]
//
// #2961: Zugangsdaten liest erst die Spec zur Laufzeit; sie baut ihre Kontexte selbst mit httpCredentials.
const baseURL = process.env.GZ_SVELTE_BASE ?? 'https://staging.gregor20.henemm.com';
assertNotProdBaseURL(baseURL);
const englisch = process.env.RUNLANG === 'en';

export default defineConfig({
	testDir: 'e2e',
	testMatch: /abnahme-4147\.staging\.spec\.ts/,
	// Staging antwortet langsamer als der Vorschauserver; Worker-Aktivierung kommt oben drauf.
	timeout: 120_000,
	retries: 0,
	workers: 1,
	use: {
		baseURL,
		headless: true,
		locale: englisch ? 'en-US' : 'de-DE',
		ignoreHTTPSErrors: true,
		// Die Abnahme braucht einen ECHTEN Service Worker (wartende neue Fassung).
		serviceWorkers: 'allow'
	}
});
