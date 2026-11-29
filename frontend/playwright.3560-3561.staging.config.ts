import { defineConfig } from '@playwright/test';
import { ausUmgebung } from './e2e/stagingZugang';
// Messung #3560/#3561 gegen Staging (nur /e2e-verify, nie Produktion).
const user = ausUmgebung('GZ_VALIDATOR_USER', 'E2E_USER');
const pass = ausUmgebung('GZ_VALIDATOR_PASS', 'E2E_PASS');
export default defineConfig({
	testDir: 'e2e',
	testMatch: /abnahme-3560-3561\.staging\.spec\.ts/,
	timeout: 600_000,
	retries: 0,
	workers: 1,
	use: {
		baseURL: 'https://staging.gregor20.henemm.com',
		headless: true,
		locale: 'de-DE',
		ignoreHTTPSErrors: true,
		httpCredentials: { username: user, password: pass },
		serviceWorkers: 'block'
	}
});
