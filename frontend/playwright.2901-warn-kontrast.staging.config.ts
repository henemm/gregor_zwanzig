import { defineConfig } from '@playwright/test';
import { ausUmgebung } from './e2e/stagingZugang';
import { assertNotProdBaseURL } from './e2e/prodUrlGuard';
// Issue #2901 (Spec docs/specs/fast/fix-2901-hell-warn-kontrast.md): Staging-Abnahme Kontrast von
// Warn-Pill, Toast (alle kinds) und AvatarStack auf /_design-system, hell und dunkel (AC-1 bis AC-4)
// gegen https://staging.gregor20.henemm.com (nur /e2e-verify, nie gegen Produktion). Staging steht hinter
// nginx-Basic-Auth; angemeldet wird in der Spec mit dem Prüfkonto (e2e/pruefkontoZugang.ts).
// Rein lesend: nichts wird angelegt, gespeichert oder gelöscht, auch die Kontosprache bleibt unberührt.
//   ssh henemm-pruefen spec-run playwright.2901-warn-kontrast.staging.config.ts e2e/warn-kontrast-2901.staging.spec.ts [--lang en]
const baseURL = process.env.GZ_SVELTE_BASE ?? 'https://staging.gregor20.henemm.com';
assertNotProdBaseURL(baseURL);
const user = ausUmgebung('GZ_VALIDATOR_USER', 'E2E_USER');
const pass = ausUmgebung('GZ_VALIDATOR_PASS', 'E2E_PASS');
const englisch = process.env.RUNLANG === 'en';

export default defineConfig({
	testDir: 'e2e',
	testMatch: /warn-kontrast-2901\.staging\.spec\.ts/,
	timeout: 90_000,
	retries: 0,
	workers: 1,
	use: {
		baseURL,
		headless: true,
		locale: englisch ? 'en-US' : 'de-DE',
		ignoreHTTPSErrors: true,
		httpCredentials: { username: user, password: pass },
		serviceWorkers: 'block',
		viewport: { width: 1280, height: 900 }
	}
});
