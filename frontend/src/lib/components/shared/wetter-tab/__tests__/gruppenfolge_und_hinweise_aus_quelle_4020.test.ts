// TDD RED — Issue #4020 Scheibe B1 (Ausnahmeliste Frontend, ADR-0127 Nr. 3): der Reiter Wetter (Trip und Orte)
// bezieht Gruppenfolge und Hinweis-Menge aus der einzigen Quelle statt aus eigenen Listen.
//   AC-2: Gruppenfolge = kleinster `rang` je Gruppe aus `/api/metrics` (Rückfall: Erstauftreten), echte Antwort
//         ergibt Python `metric_catalog.WETTER_GRUPPEN`. Ersetzt `GRUPPEN_FOLGE` in ampelModell.ts.
//   AC-3: Hinweis genau für die Metriken mit Textschlüssel `wetter.hinweis.<id>` im Textkatalog, Untertitel de/en
//         gleich wie vor der Änderung (Fixture `tests/fixtures/untertitel_reiter_wetter_vor_4020.json`, erfasst auf
//         390b0f95c). Ersetzt `HINWEIS_IDS` in ampelModell.ts.
//
// Spec: docs/specs/modules/ausnahmeliste_frontend_scheibe_b1.md
//
//   cd frontend && npm test -- src/lib/components/shared/wetter-tab/__tests__/gruppenfolge_und_hinweise_aus_quelle_4020.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';
import { REPO, ampelModell, fixture, live, wetterKatalog, type Json } from './wetterTabDaten.ts';

const KONTEXTE = ['route', 'vergleich'] as const;

/** Python `metric_catalog.WETTER_GRUPPEN` (die Gruppenfolge des Reiters), live gelesen, keine Abschrift. */
function wetterGruppen(): string[] {
	const py = ['import sys, json', "sys.path.insert(0, 'src')", 'from app.metric_catalog import WETTER_GRUPPEN', 'print(json.dumps(list(WETTER_GRUPPEN)))'].join('\n');
	return JSON.parse(execFileSync('uv', ['run', 'python3', '-c', py], { cwd: REPO, encoding: 'utf-8' }).trim());
}

/** Eigenschaft einer Testmetrik in Antwortform (wie `eigenschaftenAusKatalog` sie liefert). */
function eigen(id: string, group: string, rang?: number): Json {
	const e: Json = { id, group, alertable: true, is_precursor: false, allowed_sides: null, display_only: false, unit: '' };
	if (rang !== undefined) e.rang = rang;
	return e;
}

const gruppenFolge = (m: Json, auswahl: string[], eig: Json): string[] =>
	(m.zeilenGruppen(auswahl, eig) as Array<{ gruppe: string }>).map((g) => g.gruppe);

describe('#4020 B1 AC-2: Gruppenfolge folgt `rang` aus /api/metrics', () => {
	test('echte /api/metrics-Antwort: Gruppenfolge über alle Metriken = WETTER_GRUPPEN', async () => {
		const m = await ampelModell();
		const eig = m.eigenschaftenAusKatalog(live().metrics);
		const soll = wetterGruppen();
		assert.deepEqual(gruppenFolge(m, Object.keys(eig), eig), soll);
		// Auswahl in umgekehrter Reihenfolge: die Folge kommt aus `rang`, nicht aus der Auswahl.
		assert.deepEqual(gruppenFolge(m, Object.keys(eig).reverse(), eig), soll);
	});

	test('Gruppen ordnen sich nach dem kleinsten `rang` ihrer Metriken, nicht nach einer festen Liste', async () => {
		const m = await ampelModell();
		// Wind-Gruppe trägt den kleinsten Rang, Temperatur den größten: eine feste Folge (Temperatur zuerst) wäre falsch.
		const eig = {
			wind: eigen('wind', 'wind', 1),
			gust: eigen('gust', 'wind', 7),
			precipitation: eigen('precipitation', 'precip_thunder', 3),
			temperature: eigen('temperature', 'temperature', 9),
			visibility: eigen('visibility', 'sky_visibility', 5)
		};
		assert.deepEqual(gruppenFolge(m, ['temperature', 'visibility', 'precipitation', 'gust', 'wind'], eig), [
			'wind',
			'precip_thunder',
			'sky_visibility',
			'temperature'
		]);
	});

	test('Rückfall ohne `rang`: Gruppen in der Reihenfolge ihres ersten Auftretens', async () => {
		const m = await ampelModell();
		const eig = {
			visibility: eigen('visibility', 'sky_visibility'),
			wind: eigen('wind', 'wind'),
			temperature: eigen('temperature', 'temperature')
		};
		assert.deepEqual(gruppenFolge(m, ['visibility', 'wind', 'temperature'], eig), ['sky_visibility', 'wind', 'temperature']);
	});

	test('Gruppen ohne jeden `rang` stehen hinter den Gruppen mit Rang, in Reihenfolge des Erstauftretens', async () => {
		const m = await ampelModell();
		const eig = {
			neu_b: eigen('neu_b', 'gruppe_b'),
			wind: eigen('wind', 'wind', 4),
			neu_a: eigen('neu_a', 'gruppe_a'),
			temperature: eigen('temperature', 'temperature', 2)
		};
		assert.deepEqual(gruppenFolge(m, ['neu_b', 'wind', 'neu_a', 'temperature'], eig), ['temperature', 'wind', 'gruppe_b', 'gruppe_a']);
	});
});

describe('#4020 B1 AC-3: Hinweis-Menge = Textschlüssel `wetter.hinweis.<id>`', () => {
	test('ampelModell führt keine eigene Hinweis-Liste mehr (HINWEIS_IDS entfällt)', async () => {
		const m = await ampelModell();
		assert.equal(m.HINWEIS_IDS, undefined, 'HINWEIS_IDS ist noch exportiert, die Hinweis-Menge kommt nicht aus dem Textkatalog');
	});

	test('echte Antwort: genau 12 Metriken bekommen ihren eigenen Hinweis, jeweils mit existierendem Textschlüssel', async () => {
		const m = await ampelModell();
		const eig = m.eigenschaftenAusKatalog(live().metrics);
		const de = wetterKatalog('de');
		const en = wetterKatalog('en');
		const mitHinweis = Object.keys(eig).filter((id) => m.hinweisSchluessel(id, eig[id], 'route') === `wetter.hinweis.${id}`);
		assert.equal(mitHinweis.length, 12, `Metriken mit eigenem Hinweis: ${mitHinweis.join(', ')}`);
		for (const id of mitHinweis) {
			assert.ok(`wetter.hinweis.${id}` in de, `de: wetter.hinweis.${id} fehlt`);
			assert.ok(`wetter.hinweis.${id}` in en, `en: wetter.hinweis.${id} fehlt`);
		}
		// Jede Metrik der Antwort mit Textschlüssel (und ohne Vorrang-Hinweis) bekommt ihn auch.
		for (const id of Object.keys(eig)) {
			const e = eig[id];
			if (e.is_precursor || e.display_only || e.threshold_relative) continue;
			assert.equal(`wetter.hinweis.${id}` in de, mitHinweis.includes(id), `${id}: Textschlüssel und Hinweis passen nicht`);
		}
	});

	test('Metrik ohne Textschlüssel bekommt keinen Hinweis, nur ihre Einheit', async () => {
		const m = await ampelModell();
		const e = { ...eigen('humidity', 'sky_visibility'), unit: '%' };
		for (const ctx of KONTEXTE) {
			assert.equal(m.hinweisSchluessel('humidity', e, ctx), null, `${ctx}: Hinweis ohne Textschlüssel`);
			assert.equal(m.untertitel('humidity', e, (k: string) => k, ctx), '%', `${ctx}: Untertitel`);
		}
	});

	test('Untertitel aller Metriken in de und en, Trip und Orte, gleich wie vor der Änderung', async () => {
		const m = await ampelModell();
		const eig = m.eigenschaftenAusKatalog(live().metrics);
		const vorher = fixture('untertitel_reiter_wetter_vor_4020.json').untertitel as Record<string, Record<string, Record<string, string>>>;
		for (const lang of ['de', 'en'] as const) {
			const kat = wetterKatalog(lang);
			for (const ctx of KONTEXTE) {
				const jetzt = Object.fromEntries(
					Object.keys(eig)
						.sort()
						.map((id) => [id, m.untertitel(id, eig[id], (k: string) => kat[k] ?? `?${k}`, ctx)])
				);
				assert.deepEqual(jetzt, vorher[lang][ctx], `${lang}/${ctx}: Untertitel weichen ab`);
			}
		}
	});
});
