// Issue #3718 (Epic #2791): Reiter Wetter zeigt für Trips OHNE eigene Anzeige-Einstellung dieselbe Grundauswahl wie
// Karte und Mail. Spec: docs/specs/modules/fix_3718_reiter_grundauswahl_ohne_anzeige.md (Variante A2), AC-1 bis AC-7.
//
// ── Schnittstelle, die dieser Test festlegt (für die Umsetzung) ─────────────────────────────────────────────────────
//
//   ampelModell.ts:
//     export type Grundauswahl = { quelle: 'display_config' | 'weather_config' | 'profil'; metrics: string[] };
//     AuswahlQuellen += { grundauswahl?: Grundauswahl | null }   // Feld `grundauswahl` der Antwort
//                                                                 // GET /api/briefings/{id}/placements (Python, A2)
//     auswahlLesen('route', dc, …, { grundauswahl }):
//       dc === undefined (Schlüssel fehlt) oder dc = { placements: {…} } (nur Tabelle, loader `_nur_placements`)
//         → genau `grundauswahl.metrics` (Server-/Lader-Folge, KEINE zusätzliche Ableitung von Kind-Größen);
//       dc = {} / { metrics: [] } / null → Register-Standard wie bisher, auch wenn eine `grundauswahl` mitkommt
//         (die Form des Abos entscheidet, nicht `quelle`).
//
//   wetterZustand.ts:
//     standAusAbo(context, abo, aufgeloest, alt, quellen) reicht `abo.display_config` so weiter, dass „Schlüssel fehlt“
//     und `{}` unterscheidbar bleiben (heute `?? {}`), und nutzt `quellen.grundauswahl` im route-Zweig wie oben.
//     AC-7: Braucht der route-Zweig die Server-Grundauswahl (display_config fehlt oder nur placements, kein
//     `alsVorlage`) und ist `quellen.grundauswahl` undefined/null (nicht geladen / Abruf gescheitert), wirft
//     standAusAbo einen Fehler mit `name === 'GrundauswahlFehlt'` (exportierte Klasse `GrundauswahlFehlt`) — kein
//     stiller Register-Standard. Der Reiter fängt ihn in `laden()` (phase = 'fehler'); Hub-Zähler/`neuGeladen`
//     müssen ihn ebenso behandeln.
//
//   Unverändert: Vergleich (context='vergleich') ignoriert `grundauswahl`; Anlege-Kette (`alsVorlage`) ebenso und
//   wirft nie.
//
//   cd frontend && npm test -- src/lib/components/shared/wetter-tab/__tests__/grundauswahl_ohne_anzeige_3718.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';

import { aufgeloestVon, live, liveVergleichsKatalog, type Json } from './wetterTabDaten.ts';
import { ebene1 } from './ausgabeOrakel.ts';
import {
	altSchluesselAusKatalog,
	auswahlLesen,
	eigenschaftenAusKatalog,
	registerStandard,
	vergleichsKatalogIds,
	vorlagenAusTemplates
} from '../ampelModell.ts';
import { toCompareSelectionEntries } from '../../weather-metrics-tab/compareMetricSelection.ts';
import { tripNutzlast } from '../wetterTabSpeicherung.ts';
import * as Z from '../wetterZustand.ts';

const LIVE = live();
const EIG = eigenschaftenAusKatalog(LIVE.metrics);
const VORLAGEN = vorlagenAusTemplates(LIVE.templates);
const ALT = altSchluesselAusKatalog(toCompareSelectionEntries(liveVergleichsKatalog()));
const STANDARD = registerStandard(EIG);
const AUFG = aufgeloestVon({ id: 't3718' });

/** Von Hand aus WEATHER_TEMPLATES['wandern'] (src/app/metric_catalog.py), Lader-Folge (= Katalog-Folge), wie
 *  tests/tdd/test_3718_grundauswahl_placements.py. */
const WANDERN = ['temperature', 'temperature_night', 'humidity', 'wind', 'gust', 'precipitation', 'rain_probability', 'cloud_total', 'sunshine', 'uv_index'];
const G_PROFIL = { quelle: 'profil', metrics: WANDERN } as const;
const G_WC = { quelle: 'weather_config', metrics: ['temperature', 'wind', 'precipitation'] } as const;
const TABELLE = { rows: [{ metric_id: 'wind', cells: { email: { state: 'on' } } }] };

// Ohne display_config (Schlüssel fehlt) und mit display_config nur aus placements (#3122 B2b).
const OHNE: Json = { id: 't3718-ohne', aggregation: { profile: 'wandern' }, report_config: {} };
const NUR_TAB: Json = { id: 't3718-tab', aggregation: { profile: 'wandern' }, report_config: {}, display_config: { placements: TABELLE } };

const q = (extra: Json = {}) => ({ eig: EIG, ...extra }) as never;
const stand = (abo: Json, extra: Json = {}, context: 'route' | 'vergleich' = 'route') =>
	Z.standAusAbo(context, abo, AUFG, context === 'vergleich' ? ALT : {}, q(extra));
const istGrundauswahlFehlt = (e: unknown) => {
	assert.equal((e as Error)?.name, 'GrundauswahlFehlt', `falscher Fehler: ${String(e)}`);
	return true;
};

describe('#3718 AC-1/2/3: ohne Anzeige-Einstellung gilt die Server-Grundauswahl', () => {
	test('Messaufbau: Profil-Vorlage wandern weicht vom Register-Standard ab', () => {
		assert.ok(STANDARD.length > 0);
		assert.notDeepEqual([...WANDERN].sort(), [...STANDARD].sort());
	});

	test('AC-1: display_config fehlt, Profil wandern → standAusAbo zeigt genau grundauswahl.metrics', () => {
		assert.deepEqual(stand(OHNE, { grundauswahl: G_PROFIL }).auswahl, WANDERN);
	});

	test('AC-2: display_config nur aus placements → standAusAbo zeigt genau grundauswahl.metrics', () => {
		assert.deepEqual(stand(NUR_TAB, { grundauswahl: G_PROFIL }).auswahl, WANDERN);
	});

	test('AC-3: weather_config ohne display_config → Auswahl der Migration (quelle weather_config)', () => {
		const abo = { ...OHNE, weather_config: { trip_id: 'x', enabled_metrics: ['temp_max_c', 'wind_max_kmh', 'precip_sum_mm'] } };
		assert.deepEqual(stand(abo, { grundauswahl: G_WC }).auswahl, G_WC.metrics);
	});

	test('auswahlLesen (route): undefined bzw. nur placements + grundauswahl → grundauswahl.metrics', () => {
		assert.deepEqual(auswahlLesen('route', undefined, AUFG.ampel, {}, q({ grundauswahl: G_PROFIL })), WANDERN);
		assert.deepEqual(auswahlLesen('route', { placements: TABELLE }, AUFG.ampel, {}, q({ grundauswahl: G_PROFIL })), WANDERN);
	});
});

describe('#3718 AC-4: leere Anzeige-Einstellung bleibt Register-Standard (Kontrolle)', () => {
	for (const [name, dc] of [['{}', {}], ['metrics: []', { metrics: [] }], ['null', null]] as const)
		test(`display_config ${name} → Register-Standard trotz mitgelieferter grundauswahl`, () => {
			const abo = { ...OHNE, display_config: dc };
			assert.deepEqual(stand(abo, { grundauswahl: G_PROFIL }).auswahl, STANDARD);
			assert.deepEqual(stand(abo).auswahl, STANDARD, 'ohne Server-Antwort ebenso (kein Fehler)');
		});

	test('eigene metrics-Liste gewinnt vor grundauswahl (Kontrolle)', () => {
		const abo = { ...OHNE, display_config: { metrics: [{ metric_id: 'wind', enabled: true }, { metric_id: 'gust', enabled: true }] } };
		assert.deepEqual(stand(abo, { grundauswahl: G_PROFIL }).auswahl, ['wind', 'gust']);
	});
});

describe('#3718 AC-5: Öffnen speichert nichts und ändert nichts still', () => {
	test('standAusAbo verändert weder Abo noch grundauswahl', () => {
		const abo = JSON.parse(JSON.stringify(NUR_TAB));
		const g = JSON.parse(JSON.stringify(G_PROFIL));
		const vorher = JSON.stringify([abo, g]);
		stand(abo, { grundauswahl: g });
		assert.equal(JSON.stringify([abo, g]), vorher);
	});

	test('der unveränderte Erst-Stand ergibt als Nutzlast genau die Grundauswahl (kein stiller Wechsel der Mail)', () => {
		const s = stand(NUR_TAB, { grundauswahl: G_PROFIL });
		const n = tripNutzlast({ client: null as never, stand: () => s, vorlagen: () => VORLAGEN, abo: () => NUR_TAB });
		const aktiv = (n.weatherConfig.metrics as Json[]).filter((m) => m.enabled).map((m) => m.metric_id);
		assert.deepEqual(aktiv, WANDERN);
	});
});

describe('#3718 AC-6: genau eine Änderung speichert Grundauswahl ± diese Metrik, placements bleiben', () => {
	function gespeichert(s: Z.WetterStand): Json {
		const n = tripNutzlast({ client: null as never, stand: () => s, vorlagen: () => VORLAGEN, abo: () => NUR_TAB });
		return ebene1(NUR_TAB.display_config, n.weatherConfig as Record<string, unknown>);
	}
	const aktiv = (dc: Json) => (dc.metrics as Json[]).filter((m) => m.enabled).map((m) => m.metric_id);

	test('hinzufügen: dewpoint', () => {
		const s0 = stand(NUR_TAB, { grundauswahl: G_PROFIL });
		assert.ok(!WANDERN.includes('dewpoint'), 'Messaufbau');
		const dc = gespeichert(Z.mitMetrik(s0, 'dewpoint', 'route'));
		assert.deepEqual(aktiv(dc), [...WANDERN, 'dewpoint']);
		assert.deepEqual(dc.placements, TABELLE, 'placements unverändert');
	});

	test('entfernen: humidity', () => {
		const s0 = stand(NUR_TAB, { grundauswahl: G_PROFIL });
		const dc = gespeichert(Z.ohneMetrik(s0, 'humidity'));
		assert.deepEqual(aktiv(dc), WANDERN.filter((m) => m !== 'humidity'));
		assert.deepEqual(dc.placements, TABELLE, 'placements unverändert');
	});
});

describe('#3718 AC-7: Server-Grundauswahl fehlt/gescheitert → kein Register-Standard', () => {
	test('display_config fehlt, keine grundauswahl → GrundauswahlFehlt', () => {
		assert.throws(() => stand(OHNE), istGrundauswahlFehlt);
	});
	test('display_config fehlt, grundauswahl null (Abruf gescheitert) → GrundauswahlFehlt', () => {
		assert.throws(() => stand(OHNE, { grundauswahl: null }), istGrundauswahlFehlt);
	});
	test('nur placements, keine grundauswahl → GrundauswahlFehlt', () => {
		assert.throws(() => stand(NUR_TAB), istGrundauswahlFehlt);
	});
	test('Klasse GrundauswahlFehlt ist exportiert', () => {
		assert.equal(typeof (Z as Json).GrundauswahlFehlt, 'function');
	});
});

describe('#3718 Kontrolle: Vergleich und Anlege-Kette unverändert', () => {
	test('Vergleich ohne display_config bzw. {}: Register-Standard (alle Katalog-Größen), grundauswahl wirkungslos, kein Fehler', () => {
		const soll = vergleichsKatalogIds(ALT);
		assert.ok(soll.length > 0, 'Messaufbau');
		for (const abo of [{ id: 'v3718' }, { id: 'v3718', display_config: {} }]) {
			assert.deepEqual(stand(abo, {}, 'vergleich').auswahl, soll);
			assert.deepEqual(stand(abo, { grundauswahl: G_PROFIL }, 'vergleich').auswahl, soll);
		}
	});

	test('Anlege-Kette (alsVorlage) ohne display_config: wirft nie, grundauswahl wirkungslos', () => {
		const ohne = stand(OHNE, { alsVorlage: true });
		assert.ok(ohne.auswahl.length > 0, 'Messaufbau');
		assert.deepEqual(stand(OHNE, { alsVorlage: true, grundauswahl: G_PROFIL }).auswahl, ohne.auswahl);
	});
});
