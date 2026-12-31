// E2E — Issue #4197: Fortbewegung am Ortsvergleich (Reiter Wetter). Wahl speichert selbst,
// steht nach dem Neuladen und veraendert sonst nichts (Vorlage, Auswahl, Grenzen).
import { test, expect } from '@playwright/test';
import { hubApiPath, seedHub } from './helpers';
import { oeffneWetter } from './s3a2794-teil3.helpers';

test('Orte: „Rad“ waehlen, neu laden, steht — sonst nichts veraendert', async ({ page }) => {
	const hub = await seedHub(page.request, 'vergleich');
	try {
		const pfad = hubApiPath('vergleich', hub.id);
		const lies = async () => (await (await page.request.get(pfad)).json()) as Record<string, unknown>;
		const vorher = await lies();

		let reiter = await oeffneWetter(page, 'vergleich', hub.id);
		const rad = () => reiter.getByTestId('tempo-fortbewegung-rad');
		await expect(reiter.locator('[data-testid^="tempo-fortbewegung-"][aria-pressed="true"]')).toHaveCount(0);
		await rad().click();
		await expect(rad()).toHaveAttribute('aria-pressed', 'true');
		await expect.poll(async () => (await lies()).fortbewegung).toBe('rad');

		await page.reload();
		reiter = await oeffneWetter(page, 'vergleich', hub.id);
		await expect(rad()).toHaveAttribute('aria-pressed', 'true');

		const nachher = await lies();
		for (const feld of ['display_config', 'profil', 'location_ids', 'corridors']) {
			expect(nachher[feld], feld).toEqual(vorher[feld]);
		}
	} finally {
		await hub.aufraeumen();
	}
});
