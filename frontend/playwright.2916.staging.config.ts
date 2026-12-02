import { defineConfig } from '@playwright/test';
import { ausUmgebung } from './e2e/stagingZugang';
// Issue #2916: Staging-Lauf von btn-feature-parity.spec.ts und theme-bridge.spec.ts gegen
// https://staging.gregor20.henemm.com (Filter B fuer die Aufnahme in .github/ci_e2e_specs.txt,
// nie gegen Produktion). Aufbau wie playwright.3399.staging.config.ts
// (nginx-Basic-Auth = Validator-Creds, Login ueber das Setup-Projekt von #1895).
//   cd frontend && npx playwright test --config playwright.2916.staging.config.ts
const user = ausUmgebung('GZ_VALIDATOR_USER', 'E2E_USER');
const pass = ausUmgebung('GZ_VALIDATOR_PASS', 'E2E_PASS');

export default defineConfig({
	testDir: 'e2e',
	timeout: 120_000,
	retries: 0,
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
			testMatch: /(btn-feature-parity|theme-bridge)\.spec\.ts/,
			dependencies: ['setup'],
			use: { storageState: 'e2e/playwright/.auth/staging-1895.json' }
		}
	]
});
