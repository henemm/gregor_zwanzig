// TDD RED — Issue #3067 (Epic #3047): Orte-Vergleich, Altbestand ohne
// `active_metrics` ("nie eingestellt" = null). Scheitert das Speichern einer
// Wertebereiche-Änderung, muss der Editor-Zustand danach wieder "nie
// eingestellt" sein — nicht die materialisierte Vollauswahl (Editor ≠ Mail).
//
// Ausführen:
//   cd frontend && npm test -- src/lib/components/shared/wetter-tab/__tests__/wertebereiche_vergleich_rollback_nie_eingestellt_3067.test.ts

import { test, describe } from 'node:test';
import assert from 'node:assert/strict';

import type { ComparePreset } from '../../../../types.ts';
import { createPutQueue } from '../../../compare/compareHubPersistenz.ts';
import {
	corridorSnapshotAus,
	rollbackCorridorSnapshot,
	erstelleWertebereicheVergleichSpeicherung
} from '../wertebereicheVergleichSpeicherung.ts';
import { createController, hydrierterWs, makePreset } from './wertebereicheVergleichPruefstand.ts';

const PRESET_ID = 'cp-3067';

function altbestandOhneActiveMetrics(): ComparePreset {
	const p = makePreset(PRESET_ID);
	const dc = { ...(p.display_config as Record<string, unknown>) };
	delete dc.active_metrics;
	return { ...p, display_config: dc } as ComparePreset;
}

function aufbau(fehler: boolean) {
	const preset = altbestandOhneActiveMetrics();
	const ws = hydrierterWs(preset);
	ws.activeMetricKeys = null; // Zustand des Editors für Altbestand (#3061)
	const ctl = createController(PRESET_ID);
	const queue = createPutQueue();
	const speicherung = erstelleWertebereicheVergleichSpeicherung({
		client: {
			put: async (_u: string, body: unknown) => {
				if (fehler) throw Object.assign(new Error('Netz'), { status: 500 });
				return { ...preset, ...(body as object) };
			}
		} as never,
		zustand: ws,
		preset: () => preset,
		enqueueHubWrite: (fn) => queue.enqueue(fn),
		onCompareUpdate: () => {},
		saveController: ctl
	});
	return { ws, ctl, speicherung };
}

describe('#3067: gescheitertes Speichern lässt "nie eingestellt" nicht zur Vollauswahl werden', () => {
	test('Altbestand: Wertebereich ändern, Speichern scheitert → activeMetricKeys bleibt null', async () => {
		const { ws, ctl, speicherung } = aufbau(true);
		// Nutzer ändert einen Wertebereich, nicht die Metrik-Auswahl.
		ws.idealRanges = { ...(ws.idealRanges as object), snow_depth_cm: { min: 80, max: 200 } };
		speicherung.aenderungMelden();
		try {
			await ctl.flush();
		} catch {
			/* Fehler ist erwartet */
		}
		assert.equal(ws.activeMetricKeys ?? null, null, 'nie eingestellt muss nach dem Rollback null bleiben');
	});

	test('AC-2: gespeicherte Auswahl bleibt nach gescheitertem Speichern exakt erhalten', async () => {
		const { ws, ctl, speicherung } = aufbau(true);
		ws.activeMetricKeys = ['wind_max_kmh', 'snow_depth_cm'];
		// Baseline neu aufbauen: Speicherung nach Setzen der Auswahl erzeugen.
		const preset = altbestandOhneActiveMetrics();
		const queue = createPutQueue();
		const s2 = erstelleWertebereicheVergleichSpeicherung({
			client: { put: async () => { throw Object.assign(new Error('Netz'), { status: 500 }); } } as never,
			zustand: ws,
			preset: () => preset,
			enqueueHubWrite: (fn) => queue.enqueue(fn),
			onCompareUpdate: () => {},
			saveController: ctl
		});
		void speicherung;
		ws.idealRanges = { ...(ws.idealRanges as object), snow_depth_cm: { min: 80, max: 200 } };
		s2.aenderungMelden();
		try {
			await ctl.flush();
		} catch {
			/* erwartet */
		}
		assert.deepEqual(ws.activeMetricKeys, ['wind_max_kmh', 'snow_depth_cm']);
	});

	test('Gegenprobe: erfolgreiches Speichern lässt den Zustand unverändert', async () => {
		const { ws, ctl, speicherung } = aufbau(false);
		ws.idealRanges = { ...(ws.idealRanges as object), snow_depth_cm: { min: 80, max: 200 } };
		speicherung.aenderungMelden();
		await ctl.flush();
		assert.equal(ws.activeMetricKeys ?? null, null);
	});
});

describe('#3067: Rohwert ist vom Editor-Zustand entkoppelt', () => {
	test('AC-2: In-place-Änderung der Auswahl nach dem Schnappschuss ändert den Rollback-Wert nicht', () => {
		const ws = hydrierterWs(altbestandOhneActiveMetrics());
		const liste = ['wind_max_kmh', 'snow_depth_cm'];
		ws.activeMetricKeys = liste;
		const before = corridorSnapshotAus(ws as never);
		liste.push('temp_max_c'); // Editor mutiert dieselbe Liste weiter
		const attempted = corridorSnapshotAus(ws as never);
		rollbackCorridorSnapshot(ws as never, before, attempted);
		assert.deepEqual(ws.activeMetricKeys, ['wind_max_kmh', 'snow_depth_cm']);
	});
});
