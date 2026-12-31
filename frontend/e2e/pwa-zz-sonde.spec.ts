// VORUEBERGEHEND (#4174): Sonde, ob WebKit den Cache-Inhalt verliert, sobald alle
// Fenster zu sind -- fluechtiger Kontext gegen Kontext mit Profilordner. Vor dem
// Merge entfernen.
import * as fs from 'node:fs';
import * as os from 'node:os';
import * as path from 'node:path';
import { test, webkit, type BrowserContext, type Page } from '@playwright/test';
import { AUTH_STATE, activateServiceWorker, starteAuslieferung } from './pwaHelpers.ts';

test.use({ serviceWorkers: 'allow' });

async function stand(page: Page) {
	return page.evaluate(async () => {
		const speicher: Record<string, number> = {};
		for (const name of await caches.keys()) speicher[name.slice(0, 14)] = (await (await caches.open(name)).keys()).length;
		const pfade: Record<string, string> = {};
		for (const name of []) {
			const k = await (await caches.open(name)).keys();
			pfade[name.slice(0, 14)] = k.slice(0, 6).map((r) => new URL(r.url).pathname.slice(-28)).join(' ');
		}
		const log: string[] = [];
		const c = await caches.open('sonde');
		for (const r of await c.keys()) log.push(`${new URL(r.url).pathname.slice(7, 20)} ${await (await c.match(r))!.text()}`);
		return {
			log: log.sort(),
			speicher,
			offline: !!(await caches.match('/offline.html')),
			aktiv: !!(await navigator.serviceWorker.getRegistration())?.active,
			wartet: !!(await navigator.serviceWorker.getRegistration())?.waiting
		};
	});
}

for (const art of ['fluechtig'] as const) {
	for (const update of [1, 2, 3, 4, 5, 6]) {
		test(`SONDE ${art} update=${update}`, async ({ browser }) => {
			test.setTimeout(120_000);
			const ausl = await starteAuslieferung();
			const dir = fs.mkdtempSync(path.join(os.tmpdir(), 'gz-sonde-'));
			let context: BrowserContext;
			if (art === 'profil') {
				context = await webkit.launchPersistentContext(dir, { serviceWorkers: 'allow' });
				await context.addCookies(JSON.parse(fs.readFileSync(AUTH_STATE, 'utf8')).cookies);
			} else {
				context = await browser.newContext({ storageState: AUTH_STATE, serviceWorkers: 'allow' });
			}
			const bericht: Record<string, unknown> = {};
			try {
				const erste = await context.newPage();
				await activateServiceWorker(erste, `${ausl.origin}/trips`);
				if (update) {
					await ausl.neueFassungAusliefern();
					await erste.evaluate(async () => {
						await (await navigator.serviceWorker.getRegistration())?.update();
					});
					await erste.waitForTimeout(3_000);
				}
				bericht.vorher = await stand(erste);
				const dritte = art === 'profil' ? await context.newPage() : null;
				await dritte?.goto('about:blank');
				await erste.close();
				const marke = ausl.marke();
				const zweite = await context.newPage();
				await zweite.waitForTimeout(2_000);
				await zweite.goto(`${ausl.origin}/manifest.webmanifest`).catch((e: Error) => {
					bericht.goto = e.message.slice(0, 120);
				});
				const nach = ausl.abrufeSeit(marke);
				bericht.abrufe = [nach.length, nach.slice(0, 8)];
				bericht.nachher = await stand(zweite).catch((e: Error) => e.message.slice(0, 120));
			} finally {
				await context.close();
				await ausl.schliessen();
				fs.rmSync(dir, { recursive: true, force: true });
			}
			throw new Error(`BERICHT ${JSON.stringify(bericht)}`);
		});
	}
}
