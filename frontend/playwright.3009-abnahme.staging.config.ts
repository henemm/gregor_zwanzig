import { defineConfig } from '@playwright/test';
import { ausUmgebung } from './e2e/stagingZugang';
// Issue #3009 (Abschlussabnahme Einstellungen-neu, Spec feat_3009_abnahme_ganzseite.md, AC-2–AC-5):
// Lauf gegen https://staging.gregor20.henemm.com — nur /e2e-verify, nie gegen Produktion, nicht in der
// CI-Positivliste. Staging steht hinter nginx-Basic-Auth (Validator-Creds). Wie #3037 KEIN Setup-Projekt
// und KEIN storageState: die Spec meldet das Prüfkonto selbst per /api/auth/login an
// (GZ_PRUEFKONTO_* bzw. GZ_AUTH_*), damit die Seed-IDs (ELEMENTLISTE_TRIP_ID/ELEMENTLISTE_ORTE_ID) passen.
//   cd frontend && npx playwright test --config playwright.3009-abnahme.staging.config.ts
const user = ausUmgebung('GZ_VALIDATOR_USER', 'E2E_USER');
const pass = ausUmgebung('GZ_VALIDATOR_PASS', 'E2E_PASS');

export default defineConfig({
	testDir: 'e2e',
	testMatch: /abnahme-3009-ganzseite\.staging\.spec\.ts/,
	timeout: 900_000,
	retries: 0,
	// Geteiltes Prüfkonto mit Profilzustand (Sprache wird umgeschaltet) => seriell.
	workers: 1,
	use: {
		baseURL: process.env.GZ_SVELTE_BASE ?? 'https://staging.gregor20.henemm.com',
		headless: true,
		locale: 'de-DE',
		ignoreHTTPSErrors: true,
		httpCredentials: { username: user, password: pass },
		serviceWorkers: 'block'
	}
});
