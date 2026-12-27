// TDD RED — Issue #4020 Scheibe B2, AC-2 (+ Zusatz AC-3 „ohne Regeln wird nichts abgeleitet“): die
// Kind→Elter-Regeln des Reiters Wetter kommen aus `GET /api/metrics` (Felder `abgeleitet_von`,
// `ableitung_rang` je Eintrag), nicht aus einer Frontend-Kopie (die Paar-Konstante in `metricsEditor.ts`
// entfällt, ADR-0127 Nr. 3). `ableitungsRegeln(eig)` bildet daraus `{child, parent}[]` in der Folge der
// Katalog-Tabelle `metric_catalog.ABGELEITETE_GROESSEN`; ohne Katalog `[]`.
//
// Das Soll stammt aus Python (die Tabelle selbst), das Ist aus der Fixture der echten Antwort
// (`tests/fixtures/api_metrics_4020.json`, erzeugt mit `uv run python -m tests.helpers.api_metrics_fixture_4020`)
// und aus der Live-Antwort von `get_metrics()`. Kein Mock, keine Frontend-Liste der Paare.
//
// Spec: docs/specs/modules/ausnahmeliste_frontend_scheibe_b2.md (AC-2, AC-3)
//
//   cd frontend && npm test -- src/lib/components/shared/wetter-tab/__tests__/ableitungsregeln_aus_api_4020.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';
import { execFileSync } from 'node:child_process';

import * as modell from '../ampelModell.ts';
import { eigenschaftenAusKatalog, type MetrikEigenschaften, type TripMetrikEintrag } from '../ampelModell.ts';
import { REPO, fixture, live, type Json } from './wetterTabDaten.ts';

type Regel = { child: string; parent: string };
type Modell = Record<string, unknown>;

/** Soll: die Katalog-Tabelle selbst (Python `ABGELEITETE_GROESSEN`), in ihrer Folge. */
const PY_TABELLE = [
	'import sys, json',
	"sys.path.insert(0, 'src'); sys.path.insert(0, '.')",
	'from app.metric_catalog import ABGELEITETE_GROESSEN',
	"print(json.dumps([{'child': k, 'parent': e} for k, e in ABGELEITETE_GROESSEN]))"
].join('\n');
const SOLL: Regel[] = JSON.parse(execFileSync('uv', ['run', 'python3', '-c', PY_TABELLE], { cwd: REPO, encoding: 'utf-8' }).trim());

const FIXTURE: Record<string, Json[]> = fixture('api_metrics_4020.json').metrics;

function ableitungsRegeln(eig: Record<string, MetrikEigenschaften>): Regel[] {
	const f = (modell as Modell).ableitungsRegeln;
	assert.equal(typeof f, 'function', 'ampelModell.ableitungsRegeln fehlt');
	return (f as (e: Record<string, MetrikEigenschaften>) => Regel[])(eig);
}

/** Die Ableitungsfelder je Metrik-ID — die Projektion, auf die es für die Regeln ankommt. */
function ableitungsFelder(antwort: Record<string, Json[]>): [string, unknown, unknown][] {
	return Object.values(antwort).flatMap((l) => l.map((e: Json) => [e.id, e.abgeleitet_von ?? null, e.ableitung_rang ?? null] as [string, unknown, unknown]));
}

describe('#4020 B2 AC-2: Ableitungsregeln aus /api/metrics', () => {
	test('Vorbedingung: die Katalog-Tabelle trägt sechs Paare', () => {
		assert.equal(SOLL.length, 6);
	});

	test('Fixture entspricht der echten Antwort (IDs, Folge, Ableitungsfelder) — sonst neu erzeugen', () => {
		assert.deepEqual(ableitungsFelder(FIXTURE), ableitungsFelder(live().metrics));
	});

	test('Fixture der echten Antwort: genau die sechs Kind→Elter-Paare in Tabellenfolge', () => {
		assert.deepEqual(ableitungsRegeln(eigenschaftenAusKatalog(FIXTURE)), SOLL);
	});

	test('Live-Antwort von get_metrics(): genau die sechs Paare in Tabellenfolge', () => {
		assert.deepEqual(ableitungsRegeln(eigenschaftenAusKatalog(live().metrics)), SOLL);
	});

	test('Folge kommt aus ableitung_rang, nicht aus der Einfügefolge des Katalogs', () => {
		const eig = eigenschaftenAusKatalog(FIXTURE);
		const umgedreht = Object.fromEntries(Object.entries(eig).reverse());
		assert.deepEqual(ableitungsRegeln(umgedreht), SOLL);
	});

	test('ohne Katalog ergibt sich eine leere Regelliste', () => {
		assert.deepEqual(ableitungsRegeln({}), []);
		assert.deepEqual(ableitungsRegeln(eigenschaftenAusKatalog({})), []);
	});
});

describe('#4020 B2 AC-3: Ableitung mit Regeln als Parameter', () => {
	const mitAbgeleiteten = modell.mitAbgeleiteten as unknown as (e: TripMetrikEintrag[], r: Regel[]) => TripMetrikEintrag[];
	const auswahlMitAbgeleiteten = modell.auswahlMitAbgeleiteten as unknown as (a: string[], r: Regel[]) => string[];
	const routeAbleitung = modell.AUSWAHL_ABLEITUNG.route as unknown as (a: string[], r: Regel[]) => string[];

	test('ohne Regeln wird nichts abgeleitet (gespeicherte Einträge)', () => {
		const eintraege: TripMetrikEintrag[] = [{ metric_id: 'temperature', enabled: true, bucket: 'b', order: 1 }];
		assert.deepEqual(mitAbgeleiteten(eintraege, []), eintraege);
	});

	test('ohne Regeln wird nichts abgeleitet (Auswahl, Vorlage, „+“)', () => {
		assert.deepEqual(auswahlMitAbgeleiteten(['temperature', 'wind_chill'], []), ['temperature', 'wind_chill']);
		assert.deepEqual(routeAbleitung(['temperature', 'wind_chill'], []), ['temperature', 'wind_chill']);
	});

	test('mit den Regeln der Antwort: Kinder in Tabellenfolge, Werte vom ersten Elter (wie bisher)', () => {
		const regeln = ableitungsRegeln(eigenschaftenAusKatalog(FIXTURE));
		const aus = mitAbgeleiteten([{ metric_id: 'temperature', enabled: true, bucket: 'b', order: 1 }], regeln);
		const kinder = SOLL.filter((r) => r.parent === 'temperature').map((r) => r.child);
		assert.deepEqual(aus, [
			{ metric_id: 'temperature', enabled: true, bucket: 'b', order: 1 },
			...kinder.map((metric_id) => ({ metric_id, enabled: true, bucket: 'b', order: 1 }))
		]);
	});

	test('mit den Regeln der Antwort: Kind direkt hinter seinem Elter (#3047 p5c)', () => {
		const regeln = ableitungsRegeln(eigenschaftenAusKatalog(FIXTURE));
		const kinder = (p: string) => SOLL.filter((r) => r.parent === p).map((r) => r.child);
		assert.deepEqual(auswahlMitAbgeleiteten(['temperature', 'wind', 'wind_chill'], regeln), [
			'temperature', ...kinder('temperature'), 'wind', 'wind_chill', ...kinder('wind_chill')
		]);
	});
});
