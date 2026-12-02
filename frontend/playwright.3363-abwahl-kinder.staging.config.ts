import { defineConfig } from '@playwright/test';
import { ausUmgebung } from './e2e/stagingZugang';
// Issue #3363 (Spec docs/specs/bugfix/bug_3363_abgeleitete_mit_abwaehlen.md): Staging-Abnahme
// „−“ an Temperatur/gefühlter Temperatur nimmt die mitgelaufenen abgeleiteten Größen mit (AC-1 bis AC-4)
// gegen https://staging.gregor20.henemm.com (nur /e2e-verify, nie gegen Produktion). Staging steht hinter
// nginx-Basic-Auth (Validator-Creds), Login über das eigene Setup-Projekt. DE und EN (`spec-run … --lang en`
// setzt RUNLANG=en und die EN-Zugangsdaten); geprüft wird nur über testids und den gespeicherten Stand.
//   ssh henemm-pruefen spec-run playwright.3363-abwahl-kinder.staging.config.ts e2e/abwahl-kinder-3363.staging.spec.ts [--lang en]
const user = ausUmgebung('GZ_VALIDATOR_USER', 'E2E_USER');
const pass = ausUmgebung('GZ_VALIDATOR_PASS', 'E2E_PASS');
const englisch = process.env.RUNLANG === 'en';

export default defineConfig({
	testDir: 'e2e',
	timeout: 180_000,
	retries: 0,
	// Geteiltes Staging-Konto mit Profilsprache: seriell.
	workers: 1,
	use: {
		baseURL: process.env.GZ_SVELTE_BASE ?? 'https://staging.gregor20.henemm.com',
		headless: true,
		locale: englisch ? 'en-US' : 'de-DE',
		ignoreHTTPSErrors: true,
		httpCredentials: { username: user, password: pass },
		serviceWorkers: 'block'
	},
	projects: [
		{ name: 'setup', testMatch: /abwahl-kinder-3363\.staging\.setup\.ts/ },
		{
			name: 'tests',
			testMatch: /abwahl-kinder-3363\.staging\.spec\.ts/,
			dependencies: ['setup'],
			use: { storageState: 'e2e/playwright/.auth/staging-3363.json' }
		}
	]
});
