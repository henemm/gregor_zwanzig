import { defineConfig } from '@playwright/test';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { ausUmgebung } from './e2e/stagingZugang';
// Staging-Abnahme für Issue #4128 (PWA-07: „Dienst gestört“ getrennt von „Kein Netz“).
// Prüft den WIRKLICH ausgelieferten Stand (nginx davor, echter Service Worker):
// Störungsseite ausgeliefert und vorab gespeichert, zweisprachig, ohne Netz „Kein Netz“.
// Den 5xx-Weg des Service Workers belegt die CI (e2e/pwa-dienst-gestoert.spec.ts).
// Läuft NICHT in der CI (.staging.spec.ts ist dort ausgeschlossen), sondern per Prüfzugang:
//   spec-run playwright.4128.staging.config.ts e2e/pwa-dienst-gestoert.staging.spec.ts
// Legt keine Daten an, darum kein globalTeardown (wie playwright.2128.staging.config.ts).
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const nginxUser = ausUmgebung('GZ_VALIDATOR_USER', 'E2E_USER');
const nginxPass = ausUmgebung('GZ_VALIDATOR_PASS', 'E2E_PASS');

export default defineConfig({
	testDir: 'e2e',
	timeout: 90_000,
	retries: 0,
	use: {
		baseURL: process.env.GZ_SVELTE_BASE ?? 'https://staging.gregor20.henemm.com',
		headless: true,
		ignoreHTTPSErrors: true,
		serviceWorkers: 'allow',
		httpCredentials: { username: nginxUser, password: nginxPass }
	},
	projects: [
		{ name: 'setup', testMatch: /pwa-2128\.staging\.setup\.ts/ },
		{
			name: 'tests',
			testMatch: /pwa-dienst-gestoert\.staging\.spec\.ts/,
			dependencies: ['setup'],
			use: {
				storageState: path.join(__dirname, 'e2e', 'playwright', '.auth', 'staging-2128.json')
			}
		}
	]
});
