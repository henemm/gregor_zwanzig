// E2E — Issue #4136 (Epic #4125, PWA-26): Barrierefreiheit der Hauptansichten mit dem vollen
// axe-Regelsatz (axe-core, Standardumfang inkl. Best-Practice-Regeln; kein withTags-Filter).
//
// Bestehende Verstoesse werden NICHT hier repariert, sondern in e2e/axe-ausnahmen.json gefuehrt
// (je Ansicht+Breite+Regel die hoechste erlaubte Knotenzahl, plus das Issue unter #4125, das
// den Befund behebt). Ratsche in beide Richtungen:
//   * neuer Verstoss oder mehr Knoten als eingetragen  -> rot
//   * eingetragener Verstoss tritt nicht mehr auf       -> rot (Eintrag loeschen, Liste schrumpft nur)
// Ausfuehren: cd frontend && npx playwright test e2e/axe-hauptansichten.spec.ts
// Liste neu messen: AXE_MESSEN=1 npx playwright test e2e/axe-hauptansichten.spec.ts
import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';
import { readFileSync, writeFileSync } from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const AUSNAHMEN_PFAD = path.join(path.dirname(fileURLToPath(import.meta.url)), 'axe-ausnahmen.json');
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

type Eintrag = { max: number; issue: string };
type Ausnahmen = Record<string, Record<string, Eintrag>>;
const messen = process.env.AXE_MESSEN === '1';
const ausnahmen: Ausnahmen = JSON.parse(readFileSync(AUSNAHMEN_PFAD, 'utf8'));
const gemessen: Record<string, Record<string, number>> = {};

test.describe('Barrierefreiheit (axe) der Hauptansichten', () => {
	for (const breite of BREITEN) {
		for (const ansicht of ANSICHTEN) {
			const schluessel = `${ansicht} @${breite.name}`;
			test(`axe: ${schluessel}`, async ({ page }) => {
				await page.setViewportSize({ width: breite.width, height: breite.height });
				await page.goto(ansicht);
				await page.waitForLoadState('networkidle');
				const ergebnis = await new AxeBuilder({ page }).analyze();
				const je: Record<string, number> = {};
				for (const v of ergebnis.violations) je[v.id] = v.nodes.length;
				gemessen[schluessel] = je;
				if (messen) return;

				const erlaubt = ausnahmen[schluessel] ?? {};
				const neu = Object.entries(je)
					.filter(([id, n]) => n > (erlaubt[id]?.max ?? 0))
					.map(([id, n]) => `${id}: ${n} Knoten (erlaubt ${erlaubt[id]?.max ?? 0})`);
				expect(neu, `Neue axe-Verstoesse auf ${schluessel}`).toEqual([]);
				const behoben = Object.keys(erlaubt).filter((id) => !(id in je));
				expect(
					behoben,
					`Eintraege in axe-ausnahmen.json fuer ${schluessel} sind behoben: bitte loeschen (Ratsche)`
				).toEqual([]);
			});
		}
	}

	test.afterAll(() => {
		if (!messen) return;
		const neu: Ausnahmen = {};
		for (const [schluessel, je] of Object.entries(gemessen).sort(([a], [b]) => a.localeCompare(b))) {
			for (const [id, n] of Object.entries(je)) {
				(neu[schluessel] ??= {})[id] = { max: n, issue: ausnahmen[schluessel]?.[id]?.issue ?? '' };
			}
		}
		writeFileSync(AUSNAHMEN_PFAD, JSON.stringify(neu, null, 2) + '\n');
	});
});

test('axe-ausnahmen.json: jeder Eintrag verweist auf sein Issue', () => {
	const ohneIssue = Object.entries(ausnahmen).flatMap(([s, je]) =>
		Object.entries(je)
			.filter(([, e]) => !/^#\d+$/.test(e.issue))
			.map(([id]) => `${s} / ${id}`)
	);
	expect(ohneIssue).toEqual([]);
});
