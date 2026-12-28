// #4020: entfernt Prüf-Reste „E2E-GZ #2913“ (Vergleich, Ort, Trip) aus dem Prüfkonto, nur Staging, nur diese Namen.
import { test, expect } from '@playwright/test';
import { assertNotProdBaseURL } from './prodUrlGuard.ts';
import { pruefkontoZugang } from './pruefkontoZugang.ts';

const PRAEFIX = 'E2E-GZ #2913';

test('Prüf-Reste E2E-GZ #2913 entfernen', async ({ page, baseURL }) => {
	assertNotProdBaseURL(baseURL ?? '');
	const api = page.request;
	const konto = pruefkontoZugang();
	const login = await api.post('/api/auth/login', { data: { username: konto.user, password: konto.pass } });
	expect(login.ok(), `Login HTTP ${login.status()}`).toBeTruthy();
	for (const pfad of ['/api/compare/presets', '/api/locations', '/api/trips']) {
		const r = await api.get(pfad);
		expect(r.ok(), `${pfad} HTTP ${r.status()}`).toBeTruthy();
		const j = await r.json();
		const eintraege: Array<{ id?: unknown; name?: unknown }> = Array.isArray(j) ? j : (j.presets ?? j.items ?? []);
		for (const e of eintraege) {
			if (String(e.name ?? '').startsWith(PRAEFIX)) {
				const d = await api.delete(`${pfad}/${encodeURIComponent(String(e.id))}`);
				console.log(`gelöscht ${pfad} ${String(e.name)} HTTP ${d.status()}`);
			}
		}
	}
});
