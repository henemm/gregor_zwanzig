import { defineConfig } from '@playwright/test';
import { ausUmgebung } from './e2e/stagingZugang';
// Issue #3368 (Spec docs/specs/modules/fix_3368_vorlage_reihenfolge.md): Staging-Abnahme
// „Vorlage übernehmen“ (AC-1 Trip, AC-2 Orts-Vergleich) und „Zurücksetzen“ (AC-6 Trip) im Hub, Reiter Wetter,
// übernehmen die Reihenfolge der Vorlage auch bei eigener Metrik-Liste, gegen https://staging.gregor20.henemm.com
// (nur /e2e-verify, nie gegen Produktion). Staging steht hinter nginx-Basic-Auth, Login über das Setup-Projekt.
// DE und EN (`spec-run … --lang en` setzt RUNLANG=en); geprüft wird nur über testids und den gespeicherten Stand.
//   ssh henemm-pruefen spec-run playwright.3368-vorlage-reihenfolge.staging.config.ts e2e/vorlage-reihenfolge-3368.staging.spec.ts [--lang en]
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
		{ name: 'setup', testMatch: /vorlage-reihenfolge-3368\.staging\.setup\.ts/ },
		{
			name: 'tests',
			testMatch: /vorlage-reihenfolge-3368\.staging\.spec\.ts/,
			dependencies: ['setup'],
			use: { storageState: 'e2e/playwright/.auth/staging-3368.json' }
		}
	]
});
