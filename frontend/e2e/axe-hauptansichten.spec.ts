// E2E — Issue #4136 / #4176 (Epic #4125, PWA-26): Textkontrast der Hauptansichten (axe-core, Regel
// `color-contrast`, WCAG AA 4.5:1). Hoher Kontrast = Lesbarkeit (design_system.md, PO-Regel).
// Es gibt keine Ausnahmeliste: jede Fundstelle macht den Test rot.
// Die uebrigen axe-Regeln werden bewusst nicht geprueft (PO-Entscheid 2026-12-29, #4177-#4180 not planned).
// Ausfuehren: cd frontend && npx playwright test e2e/axe-hauptansichten.spec.ts
import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

// Hauptansichten ohne eigene Daten (der Offline-Stack startet mit leerer Datenwurzel).
const ANSICHTEN = [
	'/',
	'/trips',
	'/trips/new',
	'/compare',
	'/compare/new',
	'/locations',
	'/account',
	'/hilfe',
	'/funktionen',
	'/neuigkeiten'
] as const;
const BREITEN = [
	{ name: 'desktop', width: 1280, height: 800 },
	{ name: 'mobil', width: 390, height: 844 }
] as const;

test.describe('Textkontrast (axe color-contrast) der Hauptansichten', () => {
	for (const breite of BREITEN) {
		for (const ansicht of ANSICHTEN) {
			test(`kontrast: ${ansicht} @${breite.name}`, async ({ page }) => {
				await page.setViewportSize({ width: breite.width, height: breite.height });
				await page.goto(ansicht);
				await page.waitForLoadState('networkidle');
				const ergebnis = await new AxeBuilder({ page }).withRules(['color-contrast']).analyze();
				const fundstellen = ergebnis.violations.flatMap((v) =>
					v.nodes.map((n) => `${n.target.join(' ')} -- ${n.any[0]?.message ?? ''} -- ${n.html}`)
				);
				expect(fundstellen, `Zu geringer Textkontrast auf ${ansicht} @${breite.name}`).toEqual([]);
			});
		}
	}
});
