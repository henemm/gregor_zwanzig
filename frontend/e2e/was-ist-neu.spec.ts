// E2E — Issue #4148 (Epic #4120, PWA-27/BED-09): Seite „Was ist neu“, Menüpunkt am
// Handy und am Rechner, echte Version im Menüfuß, Merker im Gerät.
// Spec: docs/specs/modules/was_ist_neu.md (AC-3, AC-4, AC-6, AC-7, AC-9, AC-10)
//
// Ausführen: cd frontend && npx playwright test e2e/was-ist-neu.spec.ts

import { test, expect, type Page } from '@playwright/test';
import { login } from './helpers.js';

const MOBIL = { width: 393, height: 852 };
const DESKTOP = { width: 1440, height: 900 };
const MERKER = 'gz-version-gesehen';
const VERSION = { de: /Die Version „(\d+)“ · \d{2}\.\d{2}\.\d{4}/, en: /The version “(\d+)” · \d{1,2} [A-Z][a-z]{2} \d{4}/ };

async function sprache(page: Page, lang: 'de' | 'en'): Promise<void> {
	const r = await page.request.put('/api/auth/profile', { data: { language: lang } });
	expect(r.ok(), `Sprache ${lang}: HTTP ${r.status()}`).toBeTruthy();
}
const nummer = (text: string, lang: 'de' | 'en' = 'de') => Number(VERSION[lang].exec(text)?.[1]);

test.beforeEach(async ({ page }) => {
	await login(page);
});

test('AC-3/4/7 mobil: Konto-Menü nennt die echte Version, Punkt führt zur Liste, neueste oben', async ({ page }) => {
	await page.setViewportSize(MOBIL);
	await page.goto('/');
	await page.getByTestId('konto-kreis').click();
	const version = page.getByTestId('konto-sheet-version');
	await expect(version).toHaveText(VERSION.de);
	const imMenue = nummer(await version.innerText());

	const punkt = page.getByTestId('konto-sheet-neuigkeiten');
	await expect(punkt).toHaveText('Was ist neu');
	expect((await punkt.boundingBox())!.height).toBeGreaterThanOrEqual(44);
	await punkt.click();

	await expect(page).toHaveURL(/\/neuigkeiten$/);
	await expect(page.getByTestId('konto-sheet')).toHaveCount(0);
	await expect(page.getByRole('heading', { level: 1 })).toHaveText('Was ist neu');
	await expect(page.getByText('Alles, was sich für dich geändert hat, in der App und in Mail, Telegram und SMS.')).toBeVisible();
	const koepfe = (await page.getByTestId('neuigkeit-version').allInnerTexts()).map((s) => nummer(s));
	expect(koepfe[0]).toBe(imMenue);
	expect(koepfe).toEqual([...koepfe].sort((a, b) => b - a));
	// Kein waagerechtes Rollen auf dem Handy.
	expect(await page.evaluate(() => document.documentElement.scrollWidth <= window.innerWidth)).toBe(true);
});

test('AC-3/7 Rechner: Benutzermenü führt zur Seite und nennt dieselbe Version', async ({ page }) => {
	await page.setViewportSize(DESKTOP);
	await page.goto('/');
	const sidebar = page.getByTestId('desktop-sidebar');
	await sidebar.getByTestId('benutzermenue-knopf').click();
	await expect(sidebar.getByTestId('benutzermenue-version')).toHaveText(VERSION.de);
	const imMenue = nummer(await sidebar.getByTestId('benutzermenue-version').innerText());
	await sidebar.getByRole('link', { name: 'Was ist neu' }).click();
	await expect(page).toHaveURL(/\/neuigkeiten$/);
	await expect(page.getByTestId(`neuigkeit-${imMenue}`)).toBeVisible();
	await expect(sidebar.getByTestId('benutzermenue-version')).toHaveCount(0);
});

test('AC-6 Englisch: Menü und Seite ohne deutsche Texte', async ({ page }) => {
	await sprache(page, 'en');
	try {
		await page.setViewportSize(MOBIL);
		await page.goto('/');
		await page.getByTestId('konto-kreis').click();
		await expect(page.getByTestId('konto-sheet-version')).toHaveText(VERSION.en);
		await page.getByTestId('konto-sheet-neuigkeiten').click();
		await expect(page.getByRole('heading', { level: 1 })).toHaveText('What’s new');
		await expect(page.getByTestId('neuigkeit-version').first()).toHaveText(VERSION.en);
		await expect(page.getByTestId('neuigkeit-1')).toContainText('New in the account menu: “What’s new”.');
	} finally {
		await sprache(page, 'de');
	}
});

test('AC-9: Erstbesuch ohne Merker zeigt keinen Hinweis und merkt still die aktuelle Version', async ({ page }) => {
	await page.setViewportSize(MOBIL);
	await page.goto('/');
	await page.evaluate((k) => localStorage.removeItem(k), MERKER);
	await page.reload();
	await expect(page.getByTestId('konto-kreis')).toBeVisible();
	await expect(page.getByTestId('update-hinweis')).toHaveCount(0);
	await expect.poll(() => page.evaluate((k) => localStorage.getItem(k), MERKER)).toMatch(/^[1-9]\d*$/);
});

test('AC-10: Öffnen der Seite merkt die aktuelle Version, Neuladen ändert daran nichts', async ({ page }) => {
	await page.setViewportSize(MOBIL);
	await page.goto('/');
	await page.evaluate((k) => localStorage.setItem(k, '0'), MERKER);
	await page.reload();
	await expect(page.getByTestId('konto-kreis')).toBeVisible();
	// Ein älterer Merker bleibt stehen, solange die Liste nicht gelesen ist.
	expect(await page.evaluate((k) => localStorage.getItem(k), MERKER)).toBe('0');
	await page.goto('/neuigkeiten');
	const oben = nummer(await page.getByTestId('neuigkeit-version').first().innerText());
	await expect.poll(() => page.evaluate((k) => localStorage.getItem(k), MERKER)).toBe(String(oben));
	await page.reload();
	await expect(page.getByTestId('neuigkeit-version').first()).toBeVisible();
	await expect(page.getByTestId('update-hinweis')).toHaveCount(0);
	expect(await page.evaluate((k) => localStorage.getItem(k), MERKER)).toBe(String(oben));
});
