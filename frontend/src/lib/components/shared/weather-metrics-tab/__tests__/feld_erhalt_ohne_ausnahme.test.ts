// Issue #3020 R1, AC-2 (Ersatz für die mit #3357 gelöschte Fassung von #2422 S2a AC-7, dazu `sms_threshold`):
// Read-Modify-Write statt Replace (CLAUDE.md „Daten-Schema-Reworks“, BUG-DATALOSS-GR221, #102).
//
// Der LEBENDE Speicherweg des Reiters Wetter (wetterTabSpeicherung.tripNutzlast/vergleichNutzlast, Stand aus
// wetterZustand.standAusAbo) lässt an jedem Metrik-Eintrag jedes Feld stehen, das die Bedienung nicht ändert — auch
// Altfelder ohne lebende Bedienung (`format_mode`, `morning_enabled`, `evening_enabled`,
// `use_friendly_format`) und künftige, dem Frontend unbekannte.
// Issue #4023 (Spec docs/specs/fast/fix-4023-sms-threshold.md, AC-2): EINZIGE Ausnahme ist `sms_threshold` — wirkungslos
// seit #2792/#3819, fällt beim Speichern an jedem Metrik-Eintrag gezielt weg (mit und ohne Bedienung).
// Bestand: `tests/fixtures/einstellung_auslieferung/golden_c.json` (INPUT, keine eingefrorene Erwartung).
// Pfadregel #1409: alle Pfade relativ zu DIESER Datei.

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import path from 'node:path';

import { aufgeloestVon, live } from '../../wetter-tab/__tests__/wetterTabDaten.ts';
import { vorlagenAusTemplates } from '../../wetter-tab/ampelModell.ts';
import { tripNutzlast, vergleichNutzlast } from '../../wetter-tab/wetterTabSpeicherung.ts';
import { mitMetrik, ohneMetrik, standAusAbo, type AboSicht, type WetterStand } from '../../wetter-tab/wetterZustand.ts';

type Eintrag = Record<string, unknown>;
const HIER = path.dirname(fileURLToPath(import.meta.url));
const FIXTURES = path.resolve(HIER, '../../../../../../../tests/fixtures/einstellung_auslieferung');
const golden = (name: string): { display_config: { metrics: Eintrag[] } & Record<string, unknown> } & Record<string, unknown> =>
	JSON.parse(readFileSync(path.join(FIXTURES, name), 'utf-8'));

/** #2988: dieselben Vorlagen wie die Auflösung (Python-Kern). */
const VORLAGEN = vorlagenAusTemplates(live().templates);
const TRAEGER = ['morning_enabled', 'evening_enabled', 'format_mode'] as const;
const WEG = 'sms_threshold';
/** Erwartung unabhängig vom Code: Eintrag ohne `sms_threshold`. */
const ohneWeg = (m: Eintrag): Eintrag => Object.fromEntries(Object.entries(m).filter(([k]) => k !== WEG));
type Geste = (s: WetterStand) => WetterStand;
const GESTEN: Record<string, Geste> = {
	'ohne Aenderung': (s) => s,
	'andere Metrik abgewaehlt': (s) => ohneMetrik(s, 'wind'),
	'Metrik hinzugefuegt': (s) => mitMetrik(s, 'dewpoint', 'route'),
	'Tagesfenster geaendert': (s) => ({ ...s, tagesfenster: { start: 6, end: 20 } })
};

/** Nutzlast des Reiters Wetter (Trip) nach der Geste. */
function tripMetriken(abo: unknown, geste: Geste): Eintrag[] {
	const stand = geste(standAusAbo('route', abo as AboSicht, aufgeloestVon(abo)));
	const n = tripNutzlast({ client: null as never, stand: () => stand, vorlagen: () => VORLAGEN, abo: () => abo as AboSicht });
	return n.weatherConfig.metrics as Eintrag[];
}
const nachId = (liste: Eintrag[]) => new Map(liste.map((m) => [m.metric_id as string, m]));

describe('#3020 AC-2 Trip: Eintragsfelder überleben das Speichern aus dem Reiter Wetter', () => {
	for (const [name, geste] of Object.entries(GESTEN)) {
		test(`display_config.metrics: morning_enabled/evening_enabled/format_mode überleben das Speichern (${name})`, () => {
			const abo = { id: 'golden-c', ...golden('golden_c.json') };
			const gebaut = nachId(tripMetriken(abo, geste));
			const bestand = abo.display_config.metrics;
			for (const feld of TRAEGER) assert.ok(bestand.some((m) => m[feld] !== undefined), `Vakuum-Schutz: golden_c trägt kein ${feld}`);
			for (const original of bestand) {
				const neu = gebaut.get(original.metric_id as string);
				assert.ok(neu, `${original.metric_id} fehlt im Rumpf`);
				for (const feld of TRAEGER) assert.deepEqual(neu![feld], original[feld], `${original.metric_id}.${feld}`);
			}
		});

		test(`#4023 AC-2: sms_threshold fehlt in jedem Eintrag der gesendeten Nutzlast (${name})`, () => {
			const abo = { id: 'golden-c', ...golden('golden_c.json') };
			assert.ok(abo.display_config.metrics.some((m) => m[WEG] !== undefined), `Vakuum-Schutz: golden_c trägt kein ${WEG}`);
			const mit = tripMetriken(abo, geste).filter((m) => WEG in m).map((m) => m.metric_id);
			assert.deepEqual(mit, [], `${WEG} noch in der Nutzlast: ${mit}`);
		});

		test(`jeder Eintrag ausser dem geänderten bleibt vollständig, auch unbekannte Felder (${name})`, () => {
			const abo = { id: 'golden-c', ...golden('golden_c.json') };
			for (const m of abo.display_config.metrics) m.kuenftiges_feld = { tief: [m.metric_id] };
			const gebaut = nachId(tripMetriken(abo, geste));
			for (const original of abo.display_config.metrics) {
				const abgewaehlt = name === 'andere Metrik abgewaehlt' && original.metric_id === 'wind';
				const erwartet = ohneWeg(original);
				assert.deepEqual(gebaut.get(original.metric_id as string), abgewaehlt ? { ...erwartet, enabled: false } : erwartet);
			}
		});
	}

	test('abwählen und wieder hinzufügen: übrige Felder des Eintrags bleiben, sms_threshold fällt weg', () => {
		const abo = { id: 'golden-c', ...golden('golden_c.json') };
		const aus = { ...abo, display_config: { ...abo.display_config, metrics: tripMetriken(abo, (s) => ohneMetrik(s, 'precipitation')) } };
		const an = nachId(tripMetriken(aus, (s) => mitMetrik(s, 'precipitation', 'route'))).get('precipitation');
		const original = abo.display_config.metrics.find((m) => m.metric_id === 'precipitation')!;
		assert.equal(original.sms_threshold, 0.1, 'Messaufbau: Schwelle gespeichert');
		assert.deepEqual({ ...an, order: undefined, bucket: undefined }, { ...ohneWeg(original), order: undefined, bucket: undefined });
	});

	test('zwei Nutzer mit verschiedenen Werten: jede Nutzlast trägt nur die eigenen Felder, keine Schwelle', () => {
		const abo = (user_id: string, schwelle: number) => {
			const a = { id: `trip-${user_id}`, user_id, ...golden('golden_c.json') };
			const e = a.display_config.metrics.find((m) => m.metric_id === 'precipitation')!;
			e.sms_threshold = schwelle;
			e.kuenftiges_feld = `eigen-${user_id}`;
			return a;
		};
		const [anna, bruno] = [abo('gz3020-anna', 1.5), abo('gz3020-bruno', 7)];
		const standA = standAusAbo('route', anna as AboSicht, aufgeloestVon(anna));
		const standB = standAusAbo('route', bruno as AboSicht, aufgeloestVon(bruno)); // B öffnet, bevor A speichert
		const eintrag = (a: unknown, s: WetterStand) =>
			nachId(
				tripNutzlast({ client: null as never, stand: () => s, vorlagen: () => VORLAGEN, abo: () => a as AboSicht }).weatherConfig.metrics as Eintrag[]
			).get('precipitation')!;
		const [a, b] = [eintrag(anna, standA), eintrag(bruno, standB)];
		assert.deepEqual([a.kuenftiges_feld, b.kuenftiges_feld], ['eigen-gz3020-anna', 'eigen-gz3020-bruno']);
		assert.deepEqual([WEG in a, WEG in b], [false, false], 'sms_threshold fällt bei beiden Nutzern weg');
	});
});

describe('#3020 AC-2 Orte: Einträge von active_metrics überleben das Speichern aus dem Reiter Wetter', () => {
	const ABO = {
		id: 'cp-golden',
		display_config: {
			active_metrics: [
				{ metric_id: 'temperature', aggregation: 'max', sms_threshold: 3, kuenftiges_feld: ['x'] },
				{ metric_id: 'temperature', aggregation: 'min' },
				{ metric_id: 'wind', aggregation: 'max', format_mode: 'symbol' }
			],
			telegram_style: 'kurzform',
			hourly_metrics: ['wind']
		}
	};
	function nutzlast(geste: Geste, abo: object = ABO) {
		const stand = geste(standAusAbo('vergleich', abo as unknown as AboSicht, aufgeloestVon(abo)));
		return vergleichNutzlast({
			client: null as never,
			stand: () => stand,
			vorlagen: () => VORLAGEN,
			abo: () => abo as unknown as AboSicht,
			aggregationFuer: () => 'max'
		}).display_config as Record<string, unknown>;
	}

	test('ohne Änderung und mit neuer Metrik: Bestandseinträge vollständig (ohne sms_threshold) und in ihrer Folge', () => {
		const ohne = ABO.display_config.active_metrics.map((m) => ohneWeg(m));
		assert.deepEqual(nutzlast((s) => s).active_metrics, ohne);
		assert.deepEqual(nutzlast((s) => mitMetrik(s, 'gust', 'vergleich')).active_metrics, [
			...ohne,
			{ metric_id: 'gust', aggregation: 'max' }
		]);
	});

	for (const [name, geste] of Object.entries(GESTEN)) {
		test(`#4023 AC-2: sms_threshold aus display_config.metrics des Orte-Abos steht nicht in der Nutzlast (${name})`, () => {
			const abo = {
				...ABO,
				display_config: {
					...ABO.display_config,
					metrics: [{ metric_id: 'wind', enabled: true, morning_enabled: true, format_mode: 'raw', sms_threshold: 9, kuenftiges_feld: 'k' }]
				}
			};
			const gesendet = nutzlast(geste, abo);
			assert.ok(!JSON.stringify(gesendet).includes(WEG), `${WEG} in der Nutzlast: ${JSON.stringify(gesendet)}`);
			// Der Reiter sendet `display_config.metrics` gar nicht (Server mischt feldweise); die Einträge behalten ihre Felder im Bestand.
			assert.ok(!('metrics' in gesendet), 'display_config.metrics fährt nicht mit');
		});
	}

	test('fremde display_config-Schlüssel fahren nicht mit (der Server mischt, nichts wird ersetzt)', () => {
		assert.deepEqual(Object.keys(nutzlast((s) => ohneMetrik(s, 'wind'))).sort(), ['active_metrics', 'ampel']);
	});
});
