// TDD RED — Issue #3009 (Abnahme Ganzseite), AC-4 der Spec docs/specs/modules/feat_3009_abnahme_ganzseite.md:
// Im Ein-Ort-Vergleich steht kein sichtbarer Text mit Mehrzahlformulierungen wie „alle Orte"
// (englisches Pendant eingeschlossen).
//
// Befund (Staging, Kontext ort1): Karte „Wetter" auf dem Reiter Übersicht zeigt
// „N Metriken im Briefing, für alle Orte nebeneinander. Kein Score, kein Ranking." auch bei genau einem Ort.
//
// Vertrag: deriveVergleichKennzahlen(...).wertebereicheKarte.beschreibungLang nutzt bei genau EINEM
// auflösbaren Ort (dieselbe Zahl wie die Orte-Karte) vergleich.hub.wertebereiche_lang_ein_ort
// („… für diesen Ort." / „… for this location."); bei 0 oder ≥ 2 Orten bleibt der bisherige Text.
//
//   cd frontend && npm test -- src/lib/components/shared/__tests__/abnahme3009_ein_ort_wertebereiche.test.ts

import { test, describe, afterEach } from 'node:test';
import assert from 'node:assert/strict';
import { register } from 'node:module';
import { dirname, join, resolve } from 'node:path';
import { fileURLToPath, pathToFileURL } from 'node:url';
import { live, vergleichsKatalogFetch } from '../wetter-tab/__tests__/wetterTabDaten.ts';

const HIER = dirname(fileURLToPath(import.meta.url));
const SHARED = resolve(HIER, '..');
const FRONTEND = resolve(SHARED, '..', '..', '..', '..');
const basis = pathToFileURL(FRONTEND + '/').href;
register(pathToFileURL(join(FRONTEND, 'test-env-dynamic-private-stub-hooks.mjs')).href, basis);
register(pathToFileURL(join(FRONTEND, 'test-app-environment-stub-hooks.mjs')).href, basis);

type Json = any; // eslint-disable-line @typescript-eslint/no-explicit-any
const lade = async (p: string): Promise<Json> => import(pathToFileURL(p).href);
const modell = () => lade(join(SHARED, 'hub-uebersicht', 'hubUebersichtModell.ts'));
const ampelModell = () => lade(join(SHARED, 'wetter-tab', 'ampelModell.ts'));
const i18n = () => lade(join(FRONTEND, 'src', 'lib', 'i18n', 'index.ts'));

afterEach(async () => (await i18n()).locale.set('de'));

async function vorlagen(): Promise<Json> {
	return (await ampelModell()).vorlagenAusTemplates(live().templates);
}

async function katalog(): Promise<Json> {
	const { loadCompareSelectionEntries } = await lade(join(SHARED, 'wetter-tab', 'compareMetricCatalogLoader.ts'));
	const zurueck = vergleichsKatalogFetch();
	try {
		return (await ampelModell()).altSchluesselAusKatalog(await loadCompareSelectionEntries());
	} finally {
		zurueck();
	}
}

async function dreiMetriken(): Promise<string[]> {
	const v = await vorlagen();
	const imKatalog = new Set(Object.values(await katalog()).map((e: Json) => e.metric_id));
	const ids = Object.keys(v.allgemein?.metrics ?? (Object.values(v)[0] as Json)?.metrics ?? {}).filter((id) => imKatalog.has(id));
	assert.ok(ids.length >= 3, 'Fixtur-Schutz: Vorlage braucht mindestens drei Metriken');
	return ids.slice(0, 3);
}

function preset(locationIds: string[], activeMetrics: string[]): Json {
	return {
		id: 'cp-3009-ein-ort',
		name: 'Ein Ort',
		location_ids: locationIds,
		schedule: 'daily',
		profil: 'wandern',
		hour_from: 6,
		hour_to: 18,
		empfaenger: [],
		forecast_hours: 48,
		created_at: '2026-11-28T00:00:00Z',
		display_config: { active_metrics: activeMetrics }
	};
}

const orte = (n: number) =>
	Array.from({ length: n }, (_, i) => ({ rank: i + 1, loc: { id: `l${i + 1}`, name: `Ort ${i + 1}` } }));

async function lang(sprache: 'de' | 'en', anzahlOrte: number, metriken: string[]): Promise<string> {
	const m = await modell();
	(await i18n()).locale.set(sprache);
	const p = preset(orte(anzahlOrte).map((o) => o.loc.id), metriken);
	return m.deriveVergleichKennzahlen(p, 'active', null, orte(anzahlOrte), await vorlagen(), await katalog()).wertebereicheKarte
		.beschreibungLang;
}

const MEHRZAHL = [/alle Orte/i, /all locations/i, /nebeneinander/i, /side by side/i];

describe('#3009 AC-4: Karte „Wetter" im Ein-Ort-Vergleich ohne Mehrzahlformulierung', () => {
	test('DE, 1 Ort, 3 Metriken ⇒ „3 Metriken im Briefing für diesen Ort."', async () => {
		const s = await lang('de', 1, await dreiMetriken());
		for (const r of MEHRZAHL) assert.doesNotMatch(s, r);
		assert.equal(s, '3 Metriken im Briefing für diesen Ort.');
	});

	test('DE, 1 Ort, 1 Metrik ⇒ echter Singular', async () => {
		const [eine] = await dreiMetriken();
		assert.equal(await lang('de', 1, [eine]), '1 Metrik im Briefing für diesen Ort.');
	});

	test('EN, 1 Ort, 3 Metriken ⇒ „3 metrics in the briefing for this location."', async () => {
		const s = await lang('en', 1, await dreiMetriken());
		for (const r of MEHRZAHL) assert.doesNotMatch(s, r);
		assert.equal(s, '3 metrics in the briefing for this location.');
	});

	test('EN, 1 Ort, 1 Metrik ⇒ echter Singular', async () => {
		const [eine] = await dreiMetriken();
		assert.equal(await lang('en', 1, [eine]), '1 metric in the briefing for this location.');
	});

	test('DE/EN, 3 Orte ⇒ bisheriger Text bleibt', async () => {
		const ids = await dreiMetriken();
		assert.equal(await lang('de', 3, ids), '3 Metriken im Briefing, für alle Orte nebeneinander. Kein Score, kein Ranking.');
		assert.equal(await lang('en', 3, ids), '3 metrics in the briefing, side by side for all locations. No score, no ranking.');
	});

	test('1 Ort in location_ids, aber nicht auflösbar (0 Orte in der Orte-Karte) ⇒ bisheriger Text', async () => {
		assert.match(await lang('de', 0, await dreiMetriken()), /für alle Orte nebeneinander/);
	});

	// F001 (Adversary): Die Ortszahl kommt aus den AUFLÖSBAREN Einträgen (wie die Orte-Karte),
	// nicht aus der Rohliste und nicht aus preset.location_ids.
	async function langMit(locationIds: string[], aufgeloest: Json[]): Promise<string> {
		const m = await modell();
		(await i18n()).locale.set('de');
		return m.deriveVergleichKennzahlen(preset(locationIds, await dreiMetriken()), 'active', null, aufgeloest, await vorlagen(), await katalog())
			.wertebereicheKarte.beschreibungLang;
	}

	test('Eintrag ohne loc plus ein auflösbarer Ort ⇒ Ein-Ort-Text (Rohliste zählt nicht)', async () => {
		const s = await langMit(['l1'], [{ rank: 1 }, { rank: 2, loc: { id: 'l1', name: 'Ort 1' } }]);
		assert.equal(s, '3 Metriken im Briefing für diesen Ort.');
	});

	test('zwei location_ids, nur eine auflösbar ⇒ Ein-Ort-Text (location_ids zählen nicht)', async () => {
		const s = await langMit(['l1', 'l2'], [{ rank: 1, loc: { id: 'l1', name: 'Ort 1' } }, { rank: 2 }]);
		assert.equal(s, '3 Metriken im Briefing für diesen Ort.');
	});
});
