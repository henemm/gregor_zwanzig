// Issue #2276 Scheibe S3 (Epic #2345), umgestellt mit #3741: im Ortsvergleich-Hub speichern die
// Reiter Wetter (Wertebereiche, Metrik-Auswahl) und Zustellung (Alarme) SELBST über DENSELBEN
// Speicher-Controller der Seite und DIESELBE Hub-Schlange. Bis #3741 lief die Wetter-Seite über den
// toten Wertebereiche-Speicherer (ohne Produktionsaufrufer, entfernt); heute misst der Test den
// lebenden Speicherer des Reiters Wetter (`SPEICHERER.vergleich`, wetterTabSpeicherung.ts), so wie
// CompareTabs.svelte ihn verdrahtet.
//
// Spec: docs/specs/modules/rework_2276_s3_wertebereiche.md
//   AC-3 (Metrik entfernen + Alarm-Stufe ändern im selben Hub-Besuch: beide bleiben,
//         unabhängig von der Reihenfolge)
//   AC-4 (Reiterwechsel Wetter → Zustellung mit ausstehender Änderung verliert nichts)
// Spec #3741: docs/specs/modules/rework_3741_wertebereiche_speicherung_entfernen.md (AC-7)
//
// #3741 entfallene Fälle (lebender Nachweis):
//   - Gegenprobe „ohne Flush verdrängt ein Vorgang den anderen": galt nur für den toten Speicherer;
//     am lebenden Weg kommen beide an (rework_3020_vergleich_parallele_schreiber.test.ts).
//   - Liste enthält wetter/zustellung, gleicher Reiter, ohne Controller: Duplikate von
//     vergleich_flush_guard_neue_kennungen.test.ts und alarme_vergleich_flush_beim_reiterwechsel.test.ts.
//   - „Alarm-Stufe wird LIVE vom Wertebereiche-PUT mitgenommen": der lebende Reiter Wetter sendet
//     metric_alert_levels gar nicht (f003_vergleich_speicherer_hub_schlange.test.ts Fall d,
//     p14_ac6_stufen_bleiben_beim_abwaehlen.test.ts).
//
// Prüfort ≠ Wirkort: dass CompareTabs.handleValueChange den Guard wirklich abwartet, misst die
// E2E-Spec hub-wertebereiche-speichert-selbst.spec.ts.
//
// Ausführen:
//   cd frontend && npm test -- src/lib/components/shared/wetter-tab/__tests__/wertebereiche_und_alarme_teilen_den_speicherplatz.test.ts

import { test, describe, beforeEach, afterEach } from 'node:test';
import assert from 'node:assert/strict';

import { api } from '../../../../api.ts';
import { clearEtagRegistry } from '../../../../etagRegistry.ts';
import { createGoMergeServer, vollerVergleich, type GoMergeServer } from '../../__tests__/goMergeServerPruefstand.ts';
import { createController } from '../../__tests__/versandVergleichPruefstand.ts';
import type { ComparePreset } from '../../../../types.ts';
import { createPutQueue } from '../../../compare/compareHubPersistenz.ts';
import { hydrateAlarmFieldsFromPreset } from '../../../compare/compareHubHydration.ts';
import { erstelleAlarmeVergleichSpeicherung } from '../../alarmeVergleichSpeicherung.ts';
import { sichereSelbstSpeichererVorReiterwechsel } from '../wertebereicheVergleichSpeicherung.ts';
import { aufgeloestVon, live } from './wetterTabDaten.ts';
import { vorlagenAusTemplates } from '../ampelModell.ts';
import { mitAlarmAb, ohneMetrik, standAusAbo, type AboSicht, type WetterStand } from '../wetterZustand.ts';
import { SPEICHERER } from '../wetterTabSpeicherung.ts';

const ID = 'cp-2276-s3-slot';
const PFAD = `/api/compare/presets/${ID}`;
const vorlagen = vorlagenAusTemplates(live().templates);

function abo(): Record<string, unknown> {
	const v = vollerVergleich(ID);
	const dc = v.display_config as Record<string, unknown>;
	dc.active_metrics = [
		{ metric_id: 'temperature', aggregation: 'max' },
		{ metric_id: 'wind', aggregation: 'max' },
		{ metric_id: 'gust', aggregation: 'max' }
	];
	dc.ampel = { template: 'allgemein' };
	return v;
}

let server: GoMergeServer;

beforeEach(async () => {
	clearEtagRegistry();
	server = createGoMergeServer({ [ID]: abo() });
	server.install();
	await api.get(PFAD);
});

afterEach(() => server.restore());

const puts = () => server.mitschnitt.filter((e) => e.method === 'PUT');
const gespeichert = () => server.stand(ID);
const dc = (body: Record<string, unknown>) => body.display_config as Record<string, unknown>;
const metrikIds = (stand: Record<string, unknown>) =>
	((dc(stand).active_metrics as Array<{ metric_id: string }>) ?? []).map((m) => m.metric_id);

/** Der Hub: EIN Controller, EINE Hub-Schlange, EINE Seiten-Basis, zwei lebende Selbst-Speicherer. */
function hub() {
	let seite = abo() as AboSicht;
	const ctl = createController(ID);
	const queue = createPutQueue();
	let wetterStand: WetterStand = standAusAbo('vergleich', seite, aufgeloestVon(seite));
	const wetter = SPEICHERER.vergleich({
		client: api,
		stand: () => wetterStand,
		vorlagen: () => vorlagen,
		abo: () => seite,
		saveController: ctl,
		enqueueHubWrite: (fn) => queue.enqueue(fn),
		uebernehmen: (a) => {
			seite = a as AboSicht;
		},
		neuGeladen: () => {}
	});
	const alarmZustand: Record<string, unknown> = {};
	hydrateAlarmFieldsFromPreset(alarmZustand, seite as unknown as ComparePreset, []);
	const alarme = erstelleAlarmeVergleichSpeicherung({
		client: api,
		zustand: alarmZustand,
		preset: () => seite as unknown as ComparePreset,
		enqueueHubWrite: (fn) => queue.enqueue(fn),
		onCompareUpdate: (p) => {
			seite = p as unknown as AboSicht;
		},
		saveController: ctl
	});
	return {
		ctl,
		wetterAendern(f: (s: WetterStand) => WetterStand) {
			wetterStand = f(wetterStand);
			wetter.melden();
		},
		alarmeAendern(f: (z: Record<string, unknown>) => void) {
			f(alarmZustand);
			alarme.aenderungMelden();
		}
	};
}

describe('AC-4: Reiterwechsel Wetter → Zustellung mit ausstehender Änderung verliert nichts', () => {
	test('Wetter ändern, sofort zu „zustellung", dort Radar an → BEIDE Änderungen gespeichert, in der richtigen Reihenfolge', async () => {
		const h = hub();

		h.wetterAendern((s) => mitAlarmAb(s, 'gust', 'red'));
		assert.equal(h.ctl.hasPending, true, 'Vorbedingung: die Wetter-Änderung wartet im Entprell-Fenster');

		await sichereSelbstSpeichererVorReiterwechsel('wetter', 'zustellung', h.ctl);

		assert.equal(puts().length, 1, 'die Wetter-Änderung muss VOR dem Reiterwechsel gesendet sein');
		assert.equal(puts()[0].status, 200, 'der PUT muss abgeschlossen sein, bevor der Wechsel weiterläuft');

		h.alarmeAendern((z) => {
			z.radarAlertEnabled = true;
		});
		await h.ctl.flush();

		assert.deepEqual(puts().map((p) => p.status), [200, 200], 'zwei Reiter, zwei Änderungen, zwei angenommene PUTs');
		const stand = gespeichert();
		const ampel = dc(stand).ampel as { metrics?: Record<string, { alarm_ab?: string }> };
		assert.equal(ampel.metrics?.gust?.alarm_ab, 'red', 'die Wetter-Änderung darf vom Alarm-Speichern nicht überschrieben werden');
		assert.equal(stand.radar_alert_enabled, true, 'die Alarm-Änderung muss gespeichert sein');
		assert.equal(h.ctl.state, 'idle');
	});
});

describe('AC-3: Metrik entfernen (Wetter) + Alarm-Stufe ändern (Zustellung) im selben Hub-Besuch', () => {
	for (const reihenfolge of ['alarm-zuerst', 'wetter-zuerst'] as const) {
		test(`${reihenfolge}: die Metrik bleibt entfernt UND die neue Alarm-Stufe bleibt`, async () => {
			const h = hub();
			const alarm = () =>
				h.alarmeAendern((z) => {
					z.metricAlertLevels = { ...(z.metricAlertLevels as Record<string, string>), wind_max_kmh: 'sensibel' };
				});
			const entfernen = () => h.wetterAendern((s) => ohneMetrik(s, 'gust', 'vergleich'));

			if (reihenfolge === 'alarm-zuerst') {
				alarm();
				await sichereSelbstSpeichererVorReiterwechsel('zustellung', 'wetter', h.ctl);
				entfernen();
			} else {
				entfernen();
				await sichereSelbstSpeichererVorReiterwechsel('wetter', 'zustellung', h.ctl);
				alarm();
			}
			await h.ctl.flush();

			assert.deepEqual(puts().map((p) => p.status), [200, 200]);
			const stand = gespeichert();
			assert.ok(!metrikIds(stand).includes('gust'), `die entfernte Metrik ist zurück: ${JSON.stringify(metrikIds(stand))}`);
			assert.ok(metrikIds(stand).includes('wind'), 'die übrige Auswahl muss erhalten bleiben');
			assert.equal(
				(dc(stand).metric_alert_levels as Record<string, string>).wind_max_kmh,
				'sensibel',
				'die gespeicherte Alarm-Stufe wurde vom Wetter-PUT überschrieben'
			);
		});
	}
});
