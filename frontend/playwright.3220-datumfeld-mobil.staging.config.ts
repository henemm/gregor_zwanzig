import { defineConfig } from '@playwright/test';
import { ausUmgebung } from './e2e/stagingZugang';
// #3220: Staging-Lauf des 390-px-Falls in mobile-stage-date-edit.spec.ts (nur /e2e-verify).
const httpCredentials = {
	username: ausUmgebung('GZ_VALIDATOR_USER', 'E2E_USER'),
	password: ausUmgebung('GZ_VALIDATOR_PASS', 'E2E_PASS')
};
export default defineConfig({
	testDir: 'e2e', timeout: 120_000, retries: 0, workers: 1,
	use: { baseURL: process.env.GZ_SVELTE_BASE ?? 'https://staging.gregor20.henemm.com', headless: true,
		locale: 'de-DE', ignoreHTTPSErrors: true, httpCredentials, serviceWorkers: 'block' },
	projects: [
		{ name: 'setup', testMatch: /fix-1895-modus-rueckbau\.staging\.setup\.ts/ },
		{ name: 'tests', testMatch: /mobile-stage-date-edit\.spec\.ts/, grep: /Mobile 390 px: Datumsfeld/,
			dependencies: ['setup'], use: { storageState: 'e2e/playwright/.auth/staging-1895.json' } }
	]
});
