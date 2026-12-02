import { defineConfig } from '@playwright/test';
import { ausUmgebung } from './e2e/stagingZugang';
import { assertNotProdBaseURL } from './e2e/prodUrlGuard';
// Issue #3587 (Spec docs/specs/modules/feat_3587_orte_ein_ort_anlegen.md): Staging-Abnahme
// Orte mit EINEM Ort anlegen (AC-1 bis AC-6) gegen https://staging.gregor20.henemm.com
// (nur /e2e-verify, nie gegen Produktion). Staging steht hinter nginx-Basic-Auth; angemeldet wird in der
// Spec mit dem Prüfkonto (e2e/pruefkontoZugang.ts), dessen Kontosprache für den Lauf auf die Laufsprache
// gesetzt und danach zurückgestellt wird. DE und EN (`spec-run … --lang en` setzt RUNLANG=en).
// Zwei Projekte: Computer (1280 px) und Handy (390 px). Je Projekt entsteht ein Orte-Abo mit Namensmarker
// E2E-GZ-3587-…, das die Spec am Ende wieder löscht.
//   ssh henemm-pruefen spec-run playwright.3587-abnahme.staging.config.ts e2e/orte-ein-ort-3587.staging.spec.ts [--lang en]
const baseURL = process.env.GZ_SVELTE_BASE ?? 'https://staging.gregor20.henemm.com';
assertNotProdBaseURL(baseURL);
const user = ausUmgebung('GZ_VALIDATOR_USER', 'E2E_USER');
const pass = ausUmgebung('GZ_VALIDATOR_PASS', 'E2E_PASS');
const englisch = process.env.RUNLANG === 'en';

export default defineConfig({
	testDir: 'e2e',
	testMatch: /orte-ein-ort-3587\.staging\.spec\.ts/,
	timeout: 180_000,
	retries: 0,
	// Prüfkonto mit Profilsprache wird geteilt: seriell, ein Worker.
	workers: 1,
	use: {
		baseURL,
		headless: true,
		locale: englisch ? 'en-US' : 'de-DE',
		ignoreHTTPSErrors: true,
		httpCredentials: { username: user, password: pass },
		serviceWorkers: 'block'
	},
	projects: [
		{ name: 'computer', use: { viewport: { width: 1280, height: 900 } } },
		{ name: 'handy', use: { viewport: { width: 390, height: 844 } } }
	]
});
