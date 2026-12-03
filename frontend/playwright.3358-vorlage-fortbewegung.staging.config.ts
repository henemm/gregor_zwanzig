import { defineConfig } from '@playwright/test';
import { ausUmgebung } from './e2e/stagingZugang';
// Issue #3358 (Spec docs/specs/modules/fix_3358_vorlage_folgt_fortbewegung.md): Staging-Abnahme
// Beim Anlegen eines Trips wählt der Reiter Wetter die Vorlage passend zur Fortbewegung vor (AC-1) und
// lässt eine selbst gewählte Vorlage unberührt (AC-2), gegen https://staging.gregor20.henemm.com
// (nur /e2e-verify, nie gegen Produktion). Staging steht hinter nginx-Basic-Auth, Login über das Setup-Projekt.
// DE und EN (`spec-run … --lang en` setzt RUNLANG=en); geprüft wird nur über testids. Es wird nichts gespeichert.
//   ssh henemm-pruefen spec-run playwright.3358-vorlage-fortbewegung.staging.config.ts e2e/vorlage-fortbewegung-3358.staging.spec.ts [--lang en]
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
		{ name: 'setup', testMatch: /vorlage-fortbewegung-3358\.staging\.setup\.ts/ },
		{
			name: 'tests',
			testMatch: /vorlage-fortbewegung-3358\.staging\.spec\.ts/,
			dependencies: ['setup'],
			use: { storageState: 'e2e/playwright/.auth/staging-3358.json' }
		}
	]
});
