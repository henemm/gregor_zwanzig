import { test, expect } from '@playwright/test';
import { login } from './helpers.js';

// #3207 (tote Tests mitentfernen): die vier Fälle zur gruppierten Orts-Seitenleiste
// auf /compare (group-header, group-checkbox, group-section, Auf-/Zuklappen, Orte
// ohne Gruppe) sind entfernt — GroupSection.svelte ist mit #2288 gelöscht, /compare
// ist seit #439 eine Listen-Übersicht ohne Orts-Seitenleiste (0 Treffer für
// group-header/group-checkbox/group-section in frontend/src). Die Gruppierung der
// Orte bewacht heute src/lib/components/compare/__tests__/step2_orte_library_grouping.test.ts.
// Es bleibt der Fall zum Gruppen-Feld im Orts-Formular (Funktion lebt:
// LocationForm.svelte, id="location-group" / data-testid="location-form-group").
// #2942: Das Gruppenfeld ist eine Auswahl (Select-Baustein, ADR-0111) — die Id
// sitzt am Auslöser-Knopf, ein <input id="group"> gibt es nicht mehr.

test.describe('F76 Phase C2: Orts-Gruppen', () => {
	test.beforeEach(async ({ page }) => {
		await login(page);
	});

	test('LocationForm has group input field', async ({ page }) => {
		/**
		 * GIVEN: User opens location form
		 * WHEN: Form is displayed
		 * THEN: The group select (trigger #location-group) is present
		 */
		await page.goto('/locations');
		// Click "Neuer Ort" to open the form
		await page.click('button:has-text("Neuer Ort"), button:has-text("Hinzufügen")');
		const groupSelect = page.locator('#location-group');
		await expect(groupSelect).toBeVisible();
	});
});
