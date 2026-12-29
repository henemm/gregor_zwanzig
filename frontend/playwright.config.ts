import { defineConfig, devices } from '@playwright/test';

// Issue #1284 Fix-Loop 5: der Default MUSS im selben Prozess gesetzt werden,
// der auch den webServer-Kindprozess (unten, `bash e2e/start-preview.sh`)
// spawnt -- ein `export` INNERHALB von start-preview.sh lebt nur in dessen
// eigenem Prozess und propagiert nicht zurück zu diesem Prozess, in dem
// e2e/global.setup.ts denselben Wert prüft (assertNotProdApiProxyTarget
// gegen process.env.GZ_API_BASE). Ohne diese Zeile hier sähen Guard-Check und
// tatsächlicher SvelteKit-Server unterschiedliche Werte. start-preview.sh
// behält denselben Default redundant für den Fall eines direkten Aufrufs
// ohne Playwright.
process.env.GZ_API_BASE ??= 'http://localhost:8091';

// #4131 (PWA-15): zusaetzlich in WebKit, der Technik des iPhones, in Handygroesse
// (iPhone 14: 390 x 664, Touch, mobile Safari-Kennung). Das Projekt `webkit`
// gibt es NUR mit GZ_WEBKIT=1 -- sonst wuerden sie bei jedem
// `npx playwright test <Dateien>` der Chromium-Laeufe (Positivliste, Zaehl-
// Schwellen E2E_MIN_EXECUTED_*) mitlaufen und deren Zahlen verdoppeln. Die CI
// ruft es in einem eigenen Schritt (ci.yml, "WebKit-Lauf") mit eigener Schwelle.
const WEBKIT_AN = process.env.GZ_WEBKIT === '1';
// Handy-Nachweise der Bestandsstrecke, die in WebKit mitlaufen (Auswahl, nicht
// die ganze Positivliste: Ziel ist die Engine-Abdeckung der Handy-Oberflaeche).
// Die PWA-Strecke (pwa-*.spec.ts) laeuft bewusst NICHT in WebKit: sie ist auf
// Chromium gebaut (CDP-Sitzung, Offline-Simulation und Service-Worker-Zustand;
// im CI-Lauf 36 von 70 Faellen rot, u. a. "WebKit encountered an internal error"
// beim Offline-Laden, "CDP session is only available in Chromium"). Folgearbeit
// ist als eigenes Issue erfasst.
const WEBKIT_MOBIL = [
	/mobile-bottom-nav-floating\.spec\.ts/,
	/mobile-konto-sheet\.spec\.ts/,
	/tastatur-speichern-sichtbar\.spec\.ts/,
	/was-ist-neu\.spec\.ts/
];

export default defineConfig({
	testDir: 'e2e',
	// #1329 Maßnahme B: Sicherheitsnetz-Räumlauf nach Suite-Ende (auch bei
	// Testfehlern/Abbrüchen) — löscht alle E2E-GZ--Präfix-Objekte.
	globalTeardown: './e2e/global.teardown.ts',
	timeout: 30_000,
	// #1771 Scheibe 2 + #3137: immer genau ein Worker, auch lokal ohne CI.
	// Alle Tests teilen dasselbe Admin-Konto, dieselben Seed-IDs (`e2e-loc-*`)
	// und dieselbe Datenwurzel; parallele Worker stoeren sich gegenseitig
	// (z. B. stellt ein Sprach-Umschalter die Kontosprache auf Englisch,
	// waehrend ein anderer Fall deutsche Texte erwartet). Der Waechter in
	// e2e/global.setup.ts bricht bei `--workers` > 1 ab.
	workers: 1,
	retries: 0,
	use: {
		baseURL: 'http://localhost:4173',
		headless: true,
		// Epic #2644: ohne angemeldeten Nutzer folgt die Sprache dem Browser
		// (Accept-Language). Die Pruefungen erwarten deutsche Texte, also Deutsch fest.
		locale: 'de-DE',
		// Diagnose im Runner; Artefakt nur bei Fehlschlag hochgeladen (ci.yml).
		trace: process.env.CI ? 'retain-on-failure' : 'off',
	},
	projects: [
		{
			name: 'setup',
			testMatch: /global\.setup\.ts/,
		},
		{
			// Bestandsstrecke (#2128 AC-16): seit es src/service-worker.ts gibt,
			// registriert SvelteKit auf JEDER Seite einen Worker -- auch im
			// Vorschaubetrieb. Fuer die Bestandspruefungen wird er abgeschaltet,
			// damit ihr Verhalten unveraendert bleibt.
			name: 'tests',
			testIgnore: [/global\.setup\.ts/, /pwa-.*\.spec\.ts/],
			dependencies: ['setup'],
			use: {
				storageState: 'playwright/.auth/admin.json',
				serviceWorkers: 'block',
			},
		},
		{
			// Nur die PWA-Nachweise laufen mit aktivem Worker (#2128).
			// `--project=pwa` waehlt in der CI OHNE Datei-Argumente aus (ci.yml,
			// Zweitlauf) -- deshalb muss die Staging-Fassung hier ausdruecklich
			// heraus: pwa-nachweis.staging.spec.ts passt auf dasselbe Muster,
			// zielt aber auf https://staging.… (eigene Config, eigene Anmeldung)
			// und wuerde gegen den lokalen Vorschauserver zuverlaessig scheitern.
			name: 'pwa',
			testMatch: /pwa-.*\.spec\.ts/,
			testIgnore: /\.staging\.spec\.ts/,
			dependencies: ['setup'],
			use: {
				storageState: 'playwright/.auth/admin.json',
				serviceWorkers: 'allow',
			},
		},
		...(WEBKIT_AN
			? [
					{
						name: 'webkit',
						testMatch: WEBKIT_MOBIL,
						dependencies: ['setup'],
						use: {
							...devices['iPhone 14'],
							locale: 'de-DE',
							storageState: 'playwright/.auth/admin.json',
							serviceWorkers: 'block' as const
						}
					},
					{
						// #4174: PWA-Nachweise in WebKit (Service Worker aktiv wie im Projekt `pwa`)
						name: 'webkit-pwa',
						testMatch: /pwa-.*\.spec\.ts/,
						testIgnore: /\.staging\.spec\.ts/,
						dependencies: ['setup'],
						use: {
							...devices['Desktop Safari'],
							locale: 'de-DE',
							storageState: 'playwright/.auth/admin.json',
							serviceWorkers: 'allow' as const
						}
					}
				]
			: [])
	],
	webServer: {
		command: 'bash e2e/start-preview.sh',
		port: 4173,
		// CI-Runner ist pro Lauf frisch -- kein Alt-Prozess zum Wiederverwenden.
		reuseExistingServer: !process.env.CI,
		timeout: 120_000,
	},
});
