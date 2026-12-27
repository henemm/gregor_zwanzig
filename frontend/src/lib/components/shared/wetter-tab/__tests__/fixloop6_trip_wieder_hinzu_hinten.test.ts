// Fix-Loop 6 Issue #2794 S3a Teil-PR 3, Adversary-Befund F002 (zweite Ursache AC-19, Kontext route):
// Ein per „−“ deaktivierter und per „+“ wieder aufgenommener Trip-Eintrag blieb in `metrics[]`
// an seinem alten Platz. Spec AC-19 („hinten angehaengt“) und AC-37 („neue Metriken hinten“)
// verlangen hinten; der Vergleich haengt bereits hinten an (Code-Teilung Trip/Vergleich).
//
// Tech-Lead-Entscheidung (fix-loop-5.md): ein im Bestand `enabled: false` stehender Eintrag, der
// jetzt in der Auswahl steht, gilt als neu hinzugefuegt → ans Ende (Auswahl-Reihenfolge, zusammen
// mit echten Neuen) und behaelt ALLE uebrigen Felder (Feld-Eigentum Spec §(e), Read-Modify-Write).
// Nicht ausgewaehlte bleiben deaktiviert an ihrem Platz.
//
// Gemessen ueber die oeffentliche Schreib-Funktion `tripSpeicherPayload` (das, was der Reiter PUTtet).
//
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types \
//     --experimental-test-module-mocks --test src/lib/components/shared/wetter-tab/__tests__/fixloop6_trip_wieder_hinzu_hinten.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';

import { tripSpeicherPayload } from '../ampelSchreiben.ts';
import { fixtureRegeln } from './wetterTabDaten.ts';

/** #4020 B2: Kind→Elter-Regeln aus der Fixture der echten `/api/metrics`-Antwort. */
const REGELN = await fixtureRegeln();

type Eintrag = { metric_id: string; enabled: boolean } & Record<string, unknown>;

function speichern(bestand: Eintrag[], auswahl: string[]): Eintrag[] {
	const p = tripSpeicherPayload({
		vorlage: { template: 'wandern', metrics: {} },
		aufgeloest: { template: 'wandern', metrics: {} },
		auswahl,
		regeln: REGELN,
		displayConfig: { metrics: structuredClone(bestand) },
		warnFelder: {},
		warnungenAn: false,
		radarAn: true, // #2800: Pflichtfeld der Trip-Eingabe, hier ohne Bedeutung
		tagesfenster: { start: 6, end: 20 }
	});
	return p.weatherConfig.metrics as Eintrag[];
}

// #3047 E7: Elter-Groesse ohne Kind-Ableitung (Temperatur leitet Nacht-Tiefst/Tagestief/-hoch ab, die
// der Schreiber seitdem ausdruecklich aus- oder einschaltet) — die Folge-Regel bleibt so isoliert gemessen.
const A = { metric_id: 'gust', enabled: true, format_mode: 'raw' };
const WIND_AUS = { metric_id: 'wind', enabled: false, sms_threshold: 12, use_friendly_format: true };
const B = { metric_id: 'humidity', enabled: true };

describe('F002/AC-19/AC-37 route: wieder aufgenommene Metrik steht hinten', () => {
	test('deaktivierter Bestandseintrag in der Auswahl wandert ans Ende und behaelt seine Felder', () => {
		const metrics = speichern([A, WIND_AUS, B], ['gust', 'humidity', 'wind']);
		assert.deepEqual(metrics.map((e) => e.metric_id), ['gust', 'humidity', 'wind'], 'Wind nicht hinten angehaengt');
		const wind = metrics.find((e) => e.metric_id === 'wind');
		// #4023 AC-2: sms_threshold fällt beim Speichern weg, die übrigen Felder bleiben.
		assert.deepEqual(wind, { metric_id: 'wind', enabled: true, use_friendly_format: true }, 'Felder von Wind verloren, nicht aktiviert oder sms_threshold nicht verworfen');
		assert.equal(metrics.length, 3, 'Eintrag doppelt');
	});

	test('wieder aufgenommene und echt neue Metriken stehen hinten in Auswahl-Reihenfolge', () => {
		const metrics = speichern([A, WIND_AUS, B], ['gust', 'dewpoint', 'humidity', 'wind']);
		assert.deepEqual(metrics.map((e) => e.metric_id), ['gust', 'humidity', 'dewpoint', 'wind']);
		assert.deepEqual(metrics[2], { metric_id: 'dewpoint', enabled: true });
	});

	test('nicht ausgewaehlter deaktivierter Eintrag bleibt an seinem Platz deaktiviert', () => {
		const metrics = speichern([A, WIND_AUS, B], ['gust', 'humidity']);
		assert.deepEqual(metrics.map((e) => e.metric_id), ['gust', 'wind', 'humidity']);
		// #4023 AC-2: auch ohne Bedienung faellt sms_threshold weg, die uebrigen Felder bleiben.
		assert.deepEqual(metrics[1], { metric_id: 'wind', enabled: false, use_friendly_format: true }, 'deaktivierter Eintrag veraendert oder sms_threshold nicht verworfen');
	});

	test('unveraenderte Auswahl aendert die Reihenfolge nicht', () => {
		const bestand = [A, B, { metric_id: 'wind', enabled: true, sms_threshold: 12 }];
		const metrics = speichern(bestand, ['gust', 'humidity', 'wind']);
		assert.deepEqual(metrics, [A, B, { metric_id: 'wind', enabled: true }], 'Reihenfolge geändert oder sms_threshold nicht verworfen (#4023)');
	});

	test('entfernte Metrik bleibt an ihrem Platz, nur deaktiviert', () => {
		const metrics = speichern([A, { metric_id: 'wind', enabled: true, sms_threshold: 12 }, B], ['gust', 'humidity']);
		assert.deepEqual(metrics.map((e) => e.metric_id), ['gust', 'wind', 'humidity']);
		assert.deepEqual(metrics[1], { metric_id: 'wind', enabled: false }, 'nicht deaktiviert oder sms_threshold nicht verworfen (#4023)');
	});
});
