// Staging-Abnahme Issue #3358 — Vorlage im Reiter Wetter folgt beim ANLEGEN der Fortbewegung
// (Spec docs/specs/modules/fix_3358_vorlage_folgt_fortbewegung.md, AC-1 und AC-2).
//
// Der Ablauf bleibt im Anlege-Editor: Pflichtangaben (Name, Datum, GPX), Fortbewegung wählen, Reiter Wetter
// öffnen. Es wird NICHT gespeichert, also bleibt nichts auf Staging zurück. Die angezeigte Vorlage wird
// sprachunabhängig am `data-aktiv`-Merkmal der Vorlagen-Option im geöffneten Auswahlmenü gelesen.
//
//   ssh henemm-pruefen spec-run playwright.3358-vorlage-fortbewegung.staging.config.ts e2e/vorlage-fortbewegung-3358.staging.spec.ts [--lang en]

import { test, expect, type Locator, type Page } from '@playwright/test';
import { assertNotProdBaseURL } from './prodUrlGuard';
import { anlegenPflicht } from './helpers';
import { DESKTOP, WT, vorlageImReiterWaehlen } from './s3a2794-teil3.helpers';

test.describe.configure({ mode: 'serial' });

test.beforeAll(() => {
	assertNotProdBaseURL(process.env.GZ_SVELTE_BASE ?? 'https://staging.gregor20.henemm.com');
});

const einName = (k: string) => `E2E-GZ-3358-${k}-${Date.now().toString(36)}`;

async function reiterOeffnen(page: Page, id: 'route' | 'wetter'): Promise<void> {
	const knopf = page.getByTestId(`trip-new-tab-${id}`);
	await expect(knopf).not.toHaveAttribute('aria-disabled', 'true', { timeout: 15_000 });
	await knopf.click();
}

/** Legt die Pflichtangaben an und bleibt im Anlege-Editor (nichts wird gespeichert). */
async function anlegeEditor(page: Page, kennung: string): Promise<void> {
	await page.setViewportSize(DESKTOP);
	await anlegenPflicht(page, 'route', { name: einName(kennung) });
	await reiterOeffnen(page, 'route');
}

async function fortbewegungWaehlen(page: Page, fortbewegung: 'fuss' | 'rad' | 'mtb' | 'ski'): Promise<void> {
	const chip = page.locator('.tn-desktop').getByTestId(`tempo-fortbewegung-${fortbewegung}`);
	await chip.click();
	await expect(chip).toHaveAttribute('aria-pressed', 'true');
}

async function wetterReiter(page: Page): Promise<Locator> {
	await reiterOeffnen(page, 'wetter');
	const reiter = page.locator('.tn-desktop').getByTestId(WT.tab);
	await expect(reiter).toBeVisible({ timeout: 15_000 });
	await expect(reiter.getByTestId(WT.laden)).toHaveCount(0, { timeout: 15_000 });
	return reiter;
}

/** Öffnet das Vorlagenmenü, prüft die aktive Vorlage und schließt es wieder. */
async function erwarteVorlage(reiter: Locator, vorlageId: string, meldung: string): Promise<void> {
	const picker = reiter.getByTestId(WT.picker);
	await picker.click();
	await expect(reiter.getByTestId(WT.vorlageOption(vorlageId)), meldung).toHaveAttribute('data-aktiv', 'true');
	await expect(reiter.locator('[data-testid^="wetter-vorlage-option-"][data-aktiv="true"]'), `${meldung}: genau eine aktive`).toHaveCount(1);
	await picker.click();
}

for (const [fortbewegung, vorlage] of [
	['mtb', 'radtour'],
	['ski', 'skitouren']
] as const) {
	test(`AC-1: Fortbewegung ${fortbewegung} wählt im Reiter Wetter die Vorlage ${vorlage} vor`, async ({ page }) => {
		await anlegeEditor(page, `ac1-${fortbewegung}`);
		await fortbewegungWaehlen(page, fortbewegung);
		const reiter = await wetterReiter(page);
		await erwarteVorlage(reiter, vorlage, `AC-1: ${fortbewegung} → ${vorlage}`);
	});
}

test('AC-2: selbst gewählte Vorlage bleibt, wenn danach die Fortbewegung wechselt', async ({ page }) => {
	await anlegeEditor(page, 'ac2');
	let reiter = await wetterReiter(page);
	await vorlageImReiterWaehlen(page, 'skitouren');
	await erwarteVorlage(reiter, 'skitouren', 'AC-2 Messaufbau: Vorlage selbst gewählt');

	await reiterOeffnen(page, 'route');
	await fortbewegungWaehlen(page, 'mtb');
	reiter = await wetterReiter(page);
	await erwarteVorlage(reiter, 'skitouren', 'AC-2: Fortbewegung MTB hat die selbst gewählte Vorlage überschrieben');
});
