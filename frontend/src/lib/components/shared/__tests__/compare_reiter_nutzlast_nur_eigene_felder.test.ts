// TDD RED — Issue #2375 (löst #2381 mit), Epic #2345: jeder selbst
// speichernde Ortsvergleich-Reiter sendet NUR seine Eigenfelder laut
// Feld-Besitz-Tabelle — kein Voll-Spread der (womöglich veralteten) Basis.
//
// Spec: docs/specs/bugfix/compare_konfliktschutz_teilfelder.md
//   Test 1 / AC-7  — exakter Schlüsselsatz je Reiter (Top-Level + display_config)
//   Test 2 / AC-8  — Leerauswahl/Löschen erreicht den Server: `[]`, `end_date: ""`,
//                    `ideal_ranges: {}` stehen im Body (nicht weggelassen)
//   Test 5 / AC-11 — WÄCHTER: geteilte Schlüssel kommen aus dem Live-Zustand
//   Test 7 / AC-10 — WÄCHTER: die Server-Antwort wird über onCompareUpdate Basis
//
// Gemessen wird der TATSÄCHLICH gesendete PUT-Rumpf: echter Speicherweg
// (`erstelle…Speicherung` + echter Controller + Hub-Queue + echtes `api`)
// gegen einen Ersatz-Server, der wie der Go-Handler mergt und die
// ANFRAGE-Rümpfe mitschneidet (goMergeServerPruefstand.ts).
//
// Ausführen:
//   cd frontend && node --import ./test-lib-loader.mjs --experimental-strip-types \
//     --experimental-test-module-mocks --test \
//     src/lib/components/shared/__tests__/compare_reiter_nutzlast_nur_eigene_felder.test.ts

import { test, describe, beforeEach, afterEach } from 'node:test';
import assert from 'node:assert/strict';

import { api } from '../../../api.ts';
import { clearEtagRegistry } from '../../../etagRegistry.ts';
import type { ComparePreset } from '../../../types.ts';
import {
	createGoMergeServer,
	EIGENFELDER,
	schluessel,
	vollerVergleich,
	type GoMergeServer
} from './goMergeServerPruefstand.ts';
import { REITER, reiterAufbau, type Reiter } from './compareReiterAufbauPruefstand.ts';

const ID = 'cp-2375-nutzlast';
const PFAD = `/api/compare/presets/${ID}`;

let server: GoMergeServer;

beforeEach(() => {
	clearEtagRegistry();
	server = createGoMergeServer({ [ID]: vollerVergleich(ID) });
	server.install();
});

afterEach(() => server.restore());

function start(): ComparePreset {
	return vollerVergleich(ID) as unknown as ComparePreset;
}

/** Ein Speichervorgang des Reiters; liefert den EINEN gesendeten PUT-Rumpf. */
async function speichereEinmal(reiter: Reiter, aktion: 'aendern' | 'leeren') {
	await api.get(PFAD);
	const a = reiterAufbau(reiter, start());
	// Vorbedingung: kein Eigenfeld des Snapshots ist `undefined` — sonst fiele
	// ein Schlüssel nur wegen einer lückenhaften Hydration aus dem Body.
	for (const [k, v] of Object.entries(a.zustand)) {
		assert.notEqual(v, undefined, `Messaufbau: Zustandsfeld ${k} ist nach der Hydration undefined`);
	}
	a[aktion]();
	a.speicherung.aenderungMelden();
	await a.ctl.flush();
	const ruempfe = server.putRuempfe();
	assert.equal(ruempfe.length, 1, `Messaufbau: genau EIN PUT erwartet, gesehen ${ruempfe.length}`);
	assert.equal(server.mitschnitt.at(-1)?.status, 200, 'Messaufbau: der PUT muss durchgehen');
	return { body: ruempfe[0], aufbau: a };
}

function pruefeSchluesselsatz(reiter: Reiter, body: Record<string, unknown>): void {
	const soll = EIGENFELDER[reiter];
	assert.deepEqual(
		schluessel(body),
		[...soll.top].sort(),
		`${reiter}: der PUT-Rumpf muss GENAU die Eigenfelder tragen (Feld-Besitz-Tabelle) — ` +
			`Fremdfelder überschreiben die Änderung eines anderen Tabs. Gesendet: ${JSON.stringify(schluessel(body))}`
	);
	if (soll.display === null) {
		assert.equal(
			body.display_config,
			undefined,
			`${reiter}: besitzt keinen display_config-Schlüssel und darf display_config nicht senden`
		);
	} else {
		assert.deepEqual(
			schluessel(body.display_config),
			[...soll.display].sort(),
			`${reiter}: display_config muss GENAU die eigenen Schlüssel tragen. ` +
				`Gesendet: ${JSON.stringify(schluessel(body.display_config))}`
		);
	}
}

describe('Test 1 / AC-7: jeder Reiter sendet ausschließlich seine Eigenfelder', () => {
	for (const reiter of REITER) {
		test(`${reiter}: PUT-Rumpf = exakter Eigenfeld-Satz (kein name/location_ids/profil/schedule/id)`, async () => {
			const { body } = await speichereEinmal(reiter, 'aendern');
			pruefeSchluesselsatz(reiter, body);
			for (const fremd of ['id', 'name', 'location_ids', 'profil', 'schedule', 'previous_schedule', 'empfaenger']) {
				assert.ok(!(fremd in body), `${reiter}: Fremdfeld \`${fremd}\` im PUT-Rumpf`);
			}
		});
	}

	test('alarme: weder official_alerts_enabled noch send_* ; official_warnings nur { enabled }', async () => {
		const { body } = await speichereEinmal('alarme', 'aendern');
		assert.ok(!('official_alerts_enabled' in body), 'Alarme besitzt official_alerts_enabled nicht (gehört Wetter-Metriken)');
		for (const k of ['send_telegram', 'send_sms', 'send_premium_sms']) {
			assert.ok(!(k in body), `Alarme darf ${k} nicht senden`);
		}
		assert.deepEqual(
			schluessel(body.official_warnings),
			['enabled'],
			'official_warnings darf nie `sources` tragen'
		);
	});

	// #3389: der Fall „versand: keine alert_*-Felder“ entfiel mit dem toten Versand-Speicherer;
	// den Feld-Besitz der Zustellung belegt zustellungSpeicherung.test.ts (NIE-Liste).
});

// Test 2 / AC-8 (Leerauswahl und Löschen stehen explizit im Rumpf): kein Fall mehr in dieser Datei.
// #3389: die Fälle „wetterMetriken: Leeren“ und „versand: Bis auf Weiteres“ entfielen mit den toten
// Speicherern; `end_date: ""` belegt zustellungSpeicherung.test.ts (ac10_bis_datum_und_zurueck).
// #3741: die Fälle „wertebereiche: Korridor-Leerung“ (Rumpf und Server-Stand) entfielen mit dem toten
// Wertebereiche-Speicherer. Kein lebender Schreiber besitzt corridors/ideal_ranges mehr; den
// Eigenfeld-Satz des lebenden Reiters Wetter belegt f003_vergleich_speicherer_hub_schlange.test.ts (Fall d).

describe('Test 5 / AC-11 (Wächter): geteilte Schlüssel kommen aus dem Live-Zustand', () => {
	// #3741: die Wertebereiche-Seite beider Wächter entfiel mit dem toten Wertebereiche-Speicherer. Der
	// lebende Reiter Wetter sendet metric_alert_levels gar nicht (f003 Fall d); dass seine Auswahl
	// (active_metrics) live auf dem Server landet, belegt wertebereiche_und_alarme_teilen_den_speicherplatz.test.ts (AC-3).
	test('Wächter: metric_alert_levels — Alarme sendet den Live-Wert, nicht den der Basis', async () => {
		await api.get(PFAD);
		const alarme = reiterAufbau('alarme', start());
		// Live-Zustand geändert (Alarme-Bedienung), Basis bleibt beim Ausgangswert
		const live = { wind_max_kmh: 'sensibel', snow_depth_cm: 'standard' };
		alarme.zustand.metricAlertLevels = { ...live };
		alarme.speicherung.aenderungMelden();
		await alarme.ctl.flush();
		const [a] = server.putRuempfe();
		assert.deepEqual((a.display_config as Record<string, unknown>).metric_alert_levels, live);
		assert.deepEqual(
			(server.stand(ID).display_config as Record<string, unknown>).metric_alert_levels,
			live,
			'der zuletzt bediente Live-Wert steht auf dem Server'
		);
	});
});

describe('Test 7 / AC-10 (Wächter): die gemergte Server-Antwort wird Basis', () => {
	for (const reiter of REITER) {
		test(`Wächter: ${reiter} — nach Erfolg ist die Basis gleich dem Server-Stand`, async () => {
			const { aufbau } = await speichereEinmal(reiter, 'aendern');
			assert.deepEqual(
				aufbau.basis(),
				server.stand(ID),
				'onCompareUpdate muss den gemergten Gesamtdatensatz als Basis übernehmen'
			);
		});
	}
});
