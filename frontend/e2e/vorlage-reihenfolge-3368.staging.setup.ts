import { test as setup, expect } from '@playwright/test';
import { assertNotProdBaseURL } from './prodUrlGuard';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { ausUmgebung } from './stagingZugang';
import { laufSprache, setzeKontosprache } from './kontosprache';
// Staging-Auth für die Abnahme #3368 (Vorlage übernehmen/Zurücksetzen übernehmen die Reihenfolge).
// Vorbild: fix-1895-modus-rueckbau.staging.setup.ts (Login per API, Kontosprache = Laufsprache, #3671).
const __dirname = path.dirname(fileURLToPath(import.meta.url));
const authFile = path.join(__dirname, 'playwright', '.auth', 'staging-3368.json');

setup('authenticate via API (staging) — 3368_vorlage_reihenfolge', async ({ playwright }) => {
	const base = process.env.GZ_SVELTE_BASE ?? 'https://staging.gregor20.henemm.com';
	assertNotProdBaseURL(base);
	const nginxUser = ausUmgebung('GZ_VALIDATOR_USER');
	const nginxPass = ausUmgebung('GZ_VALIDATOR_PASS');
	const appUser = ausUmgebung('GZ_AUTH_USER', 'E2E_USER');
	const appPass = ausUmgebung('GZ_AUTH_PASS', 'E2E_PASS');

	const ctx = await playwright.request.newContext({
		baseURL: base,
		ignoreHTTPSErrors: true,
		httpCredentials: { username: nginxUser, password: nginxPass }
	});
	const res = await ctx.post('/api/auth/login', { data: { username: appUser, password: appPass } });
	expect(res.ok(), `login HTTP ${res.status()}`).toBeTruthy();
	await setzeKontosprache(ctx, laufSprache(process.env));
	await ctx.storageState({ path: authFile });
	await ctx.dispose();
});
