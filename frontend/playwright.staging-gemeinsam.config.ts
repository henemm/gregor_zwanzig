import { defineConfig } from '@playwright/test';
import { ausUmgebung } from './e2e/stagingZugang';
// Gemeinsame Staging-Config (#3663) fuer die Specs der Scheiben #1895, #2213 und
// #1393 gegen https://staging.gregor20.henemm.com, je Spec ein eigenes Projekt.
// Login einmal ueber das 1895-Setup (EIN Login fuer den ganzen Lauf,
// Rate-Limit-Bucket #703), storageState staging-1895.json fuer alle Projekte.
// workers 1: 2213 und 1393 legen Trips unter demselben Konto an und raeumen sie
// wieder ab; das darf nicht parallel zu 1895 laufen.
// #2935: Projekt 2935 legt Trip, Ort und Orts-Briefing unter demselben Konto an
// und raeumt sie im finally wieder ab (seriell wie 2213/1393).
// Staging steht hinter nginx-Basic-Auth (Validator-Creds).
const user = ausUmgebung('GZ_VALIDATOR_USER', 'E2E_USER');
const pass = ausUmgebung('GZ_VALIDATOR_PASS', 'E2E_PASS');
const storageState = 'e2e/playwright/.auth/staging-1895.json';

export default defineConfig({
	testDir: 'e2e',
	retries: 0,
	workers: 1,
	reporter: [['list']],
	use: {
		baseURL: process.env.GZ_SVELTE_BASE ?? 'https://staging.gregor20.henemm.com',
		headless: true,
		ignoreHTTPSErrors: true,
		httpCredentials: { username: user, password: pass },
	},
	projects: [
		{ name: 'setup', testMatch: /fix-1895-modus-rueckbau\.staging\.setup\.ts/ },
		{
			name: '1895',
			testMatch: /gewitter-absolutregel-gesperrt\.spec\.ts/,
			timeout: 60_000,
			dependencies: ['setup'],
			use: { storageState },
		},
		{
			name: '2213',
			testMatch: /etappen-bauliche-aenderung-speichert\.spec\.ts/,
			timeout: 60_000,
			dependencies: ['setup'],
			use: { storageState },
		},
		{
			name: '1393',
			testMatch: /fix-1393-stage-cascade\.staging\.spec\.ts/,
			timeout: 180_000,
			dependencies: ['setup'],
			use: {
				storageState,
				// Ohne diese Schranke wartet ein nicht klickbares Element UNENDLICH
				// (Playwright-Default actionTimeout = 0) — die Testschranke schlaegt
				// dann ohne verwertbare Begruendung zu. Mit Schranke nennt Playwright
				// das ueberdeckende Element.
				actionTimeout: 15_000,
				screenshot: 'only-on-failure',
			},
		},
		{
			name: '2935',
			testMatch: /amtliche-warnungen-neuanlage-2935\.staging\.spec\.ts/,
			timeout: 90_000,
			dependencies: ['setup'],
			use: { storageState, actionTimeout: 15_000, screenshot: 'only-on-failure' },
		},
	],
});
