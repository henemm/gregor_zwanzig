// Issue #4150 (Epic #4120, Scheibe S3) — Update-Hinweis zeigt, was neu ist.
// Spec: docs/specs/modules/was_ist_neu.md (AC-16, AC-17, AC-18, AC-19, AC-21)
//
// Fassungswechsel wie in pwa-update-erkennung.spec.ts: echter Byte-Wechsel ueber
// `starteAuslieferung`. Die Notizen der „wartenden“ Version kommen aus einer Antwort auf
// /version-notizen (page.route; die Seite holt sie per fetch, nicht der Worker), weil beide
// Fassungen im Test denselben Bau teilen. Die echte Route prueft server.test.ts.
//
//   cd frontend && npx playwright test e2e/pwa-was-ist-neu-hinweis.spec.ts --project=pwa --reporter=list

import { test, expect, type Page } from '@playwright/test';
import { assertNotProdBaseURL } from './prodUrlGuard.ts';
import { activateServiceWorker, cacheNames, starteAuslieferung, type Auslieferung } from './pwaHelpers.ts';

test.use({ serviceWorkers: 'allow' });
test.beforeEach(({ baseURL }) => assertNotProdBaseURL(baseURL ?? ''));

const hinweis = (page: Page) => page.getByTestId('update-hinweis');

async function mitAuslieferung(fn: (ausl: Auslieferung) => Promise<void>): Promise<void> {
	const ausl = await starteAuslieferung();
	try {
		await fn(ausl);
	} finally {
		await ausl.schliessen();
	}
}

async function programmSpeicher(page: Page): Promise<string | null> {
	const namen = await cacheNames(page);
	return namen.find((n) => n.startsWith('gz-') && !n.startsWith('gz-daten-')) ?? null;
}

/** Hoechste Eintragsnummer der laufenden Fassung (= „meine“ Version). */
async function eigeneNummer(page: Page, origin: string): Promise<number> {
	const k = (await (await page.request.get(`${origin}/version-notizen?lang=de`)).json()) as {
		eintraege: { nummer: number }[];
	};
	return Math.max(...k.eintraege.map((e) => e.nummer));
}

type Antwort = 'aus' | 'abbruch' | 'gleicheBuild' | { eintraege: object[] };

/** Antwort der Notizen-Route fuer die Seite festlegen (vor dem Fassungswechsel). */
async function notizenAnbieten(page: Page, antwort: Antwort): Promise<void> {
	await page.route('**/version-notizen*', async (route) => {
		if (antwort === 'abbruch') return route.abort();
		if (antwort === 'aus') return route.fulfill({ status: 503, body: 'x' });
		const echt = (await (await route.fetch()).json()) as { build: string; lang: string };
		if (antwort === 'gleicheBuild') return route.fulfill({ json: { ...echt, eintraege: [{ nummer: 99, datum: '2026-12-28', satz: 'Falsche Notiz', punkte: [], kanaele: ['app'] }] } });
		return route.fulfill({ json: { build: `${echt.build}-neu`, lang: echt.lang, eintraege: antwort.eintraege } });
	});
}

const eintrag = (nummer: number, satz: string, punkte: string[] = []) => ({
	nummer,
	datum: '2026-12-29',
	satz,
	punkte,
	kanaele: ['app']
});

async function appLaeuft(page: Page, ausl: Auslieferung): Promise<void> {
	await page.clock.install();
	await activateServiceWorker(page, `${ausl.origin}/trips`);
}

async function neueFassungMitHinweis(page: Page, ausl: Auslieferung): Promise<void> {
	await ausl.neueFassungAusliefern();
	await page.clock.fastForward(61_000);
	await page.evaluate(() => document.dispatchEvent(new Event('visibilitychange')));
	await expect(hinweis(page)).toBeVisible({ timeout: 30_000 });
}

test('AC-16 + AC-17: ein neuer Eintrag zeigt Titel und Satz, „Mehr“ klappt die Punkte auf und „Weniger“ zu — vor dem Tipp wird nichts geladen', async ({
	page
}) => {
	await mitAuslieferung(async (ausl) => {
		const n = await (async () => {
			await page.goto(`${ausl.origin}/trips`);
			return eigeneNummer(page, ausl.origin);
		})();
		await notizenAnbieten(page, {
			eintraege: [eintrag(n + 1, 'Neu: Wetter-Karte.', ['Erster Punkt.', 'Zweiter Punkt.'])]
		});
		await appLaeuft(page, ausl);
		const speicherVorher = await programmSpeicher(page);
		await neueFassungMitHinweis(page, ausl);

		await expect(page.getByTestId('update-hinweis-titel')).toHaveText(`Die Version „${n + 1}“ ist bereit`);
		await expect(page.getByTestId('update-hinweis-satz')).toHaveText('Neu: Wetter-Karte.');
		await expect(hinweis(page).getByRole('button', { name: 'Aktualisieren', exact: true })).toBeVisible();
		await expect(page.getByTestId('update-hinweis-punkte')).toHaveCount(0);

		await page.getByTestId('update-hinweis-mehr').click();
		await expect(page.getByTestId('update-hinweis-punkte')).toContainText(['Erster Punkt.', 'Zweiter Punkt.']);
		await expect(page.getByTestId('update-hinweis-mehr')).toHaveText('Weniger');
		await page.getByTestId('update-hinweis-mehr').click();
		await expect(page.getByTestId('update-hinweis-punkte')).toHaveCount(0);
		await expect(page.getByTestId('update-hinweis-mehr')).toHaveText('Mehr');

		expect(await programmSpeicher(page), 'AC-16: vor dem Tipp liegt die neue Fassung nicht im Vorrat').toBe(speicherVorher);
	});
});

test('AC-17: zwei uebersprungene Versionen -> „2 Neuerungen seit deinem letzten Besuch.“, Mehr zeigt beide Saetze', async ({
	page
}) => {
	await mitAuslieferung(async (ausl) => {
		await page.goto(`${ausl.origin}/trips`);
		const n = await eigeneNummer(page, ausl.origin);
		await notizenAnbieten(page, { eintraege: [eintrag(n + 2, 'Satz zwei.'), eintrag(n + 1, 'Satz eins.')] });
		await appLaeuft(page, ausl);
		await neueFassungMitHinweis(page, ausl);

		await expect(page.getByTestId('update-hinweis-titel')).toHaveText(`Die Version „${n + 2}“ ist bereit`);
		await expect(page.getByTestId('update-hinweis-satz')).toHaveText('2 Neuerungen seit deinem letzten Besuch.');
		await page.getByTestId('update-hinweis-mehr').click();
		await expect(page.getByTestId('update-hinweis-punkte')).toContainText(['Satz zwei.', 'Satz eins.']);
	});
});

for (const fall of ['aus', 'abbruch', 'gleicheBuild'] as const) {
	test(`AC-18: Notizen-Route ${fall} -> Standardsatz, „Aktualisieren“ geht trotzdem`, async ({ page }) => {
		await mitAuslieferung(async (ausl) => {
			await notizenAnbieten(page, fall);
			await appLaeuft(page, ausl);
			const speicherVorher = await programmSpeicher(page);
			await neueFassungMitHinweis(page, ausl);

			await expect(page.getByTestId('update-hinweis-satz')).toHaveText('Kleine Verbesserungen und Fehlerbehebungen.');
			await expect(page.getByTestId('update-hinweis-titel')).toHaveCount(0);
			await expect(page.getByTestId('update-hinweis-mehr')).toHaveCount(0);

			await hinweis(page).getByRole('button', { name: 'Aktualisieren', exact: true }).click();
			await expect.poll(() => programmSpeicher(page).catch(() => speicherVorher), { timeout: 30_000 }).not.toBe(speicherVorher);
		});
	});
}

test('AC-19: Auslieferung ohne neuen Eintrag -> Hinweis wie heute mit Standardsatz', async ({ page }) => {
	await mitAuslieferung(async (ausl) => {
		await page.goto(`${ausl.origin}/trips`);
		const n = await eigeneNummer(page, ausl.origin);
		await notizenAnbieten(page, { eintraege: [eintrag(n, 'Schon bekannt.')] });
		await appLaeuft(page, ausl);
		await neueFassungMitHinweis(page, ausl);

		await expect(page.getByTestId('update-hinweis-satz')).toHaveText('Kleine Verbesserungen und Fehlerbehebungen.');
		await expect(page.getByText('Neue Version verfügbar')).toBeVisible();
	});
});

test('AC-21: „Später“ blendet aus, nach dem Neuladen meldet sich der Hinweis wieder', async ({ page }) => {
	await mitAuslieferung(async (ausl) => {
		await page.goto(`${ausl.origin}/trips`);
		const n = await eigeneNummer(page, ausl.origin);
		await notizenAnbieten(page, { eintraege: [eintrag(n + 1, 'Neu: etwas.')] });
		await appLaeuft(page, ausl);
		await neueFassungMitHinweis(page, ausl);

		await hinweis(page).getByRole('button', { name: 'Später', exact: true }).click();
		await expect(hinweis(page)).toHaveCount(0);

		await page.reload();
		await expect(hinweis(page)).toBeVisible({ timeout: 30_000 });
		await expect(page.getByTestId('update-hinweis-satz')).toHaveText('Neu: etwas.');
	});
});
