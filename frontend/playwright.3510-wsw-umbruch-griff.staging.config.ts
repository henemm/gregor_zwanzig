import { defineConfig } from '@playwright/test';
import { ausUmgebung } from './e2e/stagingZugang';
// Issue #3510 (Umbruch und Griff „Was steht wo“): Lauf der Baustein-Prüfung gegen Staging (Spec
// fix_3510_wsw_umbruch_griffe.md, AC-1 bis AC-3, AC-6) gegen https://staging.gregor20.henemm.com — nur /e2e-verify,
// nie gegen Produktion, nicht in der CI-Positivliste. Staging steht hinter nginx-Basic-Auth (Validator-Creds),
// Login über das Setup-Projekt von #1895. Analog playwright.2980-c2-bildabgleich.staging.config.ts.
//   cd frontend && npx playwright test --config playwright.3510-wsw-umbruch-griff.staging.config.ts
const user = ausUmgebung('GZ_VALIDATOR_USER', 'E2E_USER');
const pass = ausUmgebung('GZ_VALIDATOR_PASS', 'E2E_PASS');

export default defineConfig({
	testDir: 'e2e',
	timeout: 300_000,
	retries: 0,
	// Gemeinsames Staging-Konto mit Profilzustand (Sprache wird umgeschaltet) => seriell.
	workers: 1,
	use: {
		baseURL: process.env.GZ_SVELTE_BASE ?? 'https://staging.gregor20.henemm.com',
		headless: true,
		locale: 'de-DE',
		ignoreHTTPSErrors: true,
		httpCredentials: { username: user, password: pass },
		serviceWorkers: 'block'
	},
	projects: [
		{ name: 'setup', testMatch: /fix-1895-modus-rueckbau\.staging\.setup\.ts/ },
		{
			name: 'tests',
			testMatch: /einstelltabelle-umbruch-griff-3510\.spec\.ts/,
			dependencies: ['setup'],
			use: { storageState: 'e2e/playwright/.auth/staging-1895.json' }
		}
	]
});
