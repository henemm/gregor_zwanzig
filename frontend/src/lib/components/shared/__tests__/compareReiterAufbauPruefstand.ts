// Gemeinsamer Prüfstand: baut für den selbst speichernden Ortsvergleich-Reiter
// Alarme (Versand und Wetter-Metriken seit #3389, Wertebereiche seit #3741 entfernt) den
// echten Speicherweg auf — echtes `erstelle…Speicherung`, echte Hydration,
// echter SaveStatus-Controller mit Kennung {typ:'vergleich', id}, echte
// Hub-Queue, Transport über `api` (Issue #2375). KEINE Testdatei.
//
// Importiert NUR Exporte, die heute schon existieren — ein von der Spec neu
// verlangter Baustein (`buildComparePresetPartialPayload`) wird hier bewusst
// NICHT importiert, sonst scheiterte jede Datei, die diesen Prüfstand lädt,
// schon beim Laden statt an der Zusicherung.

import { api } from '../../../api.ts';
import { clearEtagRegistry } from '../../../etagRegistry.ts';
import {
	createGoMergeServer,
	vollerVergleich,
	type GoMergeServer,
	type MitschnittEintrag
} from './goMergeServerPruefstand.ts';
import type { ComparePreset } from '../../../types.ts';
import type { SaveStatus } from '../../../stores/saveStatusStore.svelte.ts';
import { createPutQueue } from '../../compare/compareHubPersistenz.ts';
import { hydrateAlarmFieldsFromPreset } from '../../compare/compareHubHydration.ts';
import type { PutClient } from '../tripSpeicherung.ts';
import { erstelleAlarmeVergleichSpeicherung } from '../alarmeVergleichSpeicherung.ts';
import { createController } from './versandVergleichPruefstand.ts';

// Issue #3389: die Reiter `versand` und `wetterMetriken` entfielen mit ihren toten
// Speicherern; gespeichert wird dort über den Zustellungs-Speicherer.
// Issue #3741: der Reiter `wertebereiche` entfiel mit dem toten Wertebereiche-Speicherer;
// der Reiter Wetter speichert über wetterTabSpeicherung.ts.
export type Reiter = 'alarme';
export const REITER: Reiter[] = ['alarme'];

export interface ReiterAufbau {
	zustand: Record<string, unknown>;
	ctl: SaveStatus;
	speicherung: { aenderungMelden(): void };
	/** aktuelle Basis (`currentPreset` im Hub) */
	basis(): ComparePreset;
	/** eine Änderung an EINEM Eigenfeld, wie der Nutzer sie auslöst */
	aendern(): void;
	/** Leerauswahl bzw. Löschen (Test 2) — nur wo die Spec es verlangt */
	leeren(): void;
}

export function reiterAufbau(
	reiter: Reiter,
	start: ComparePreset,
	client: PutClient = api,
	/** F501: mehrere Reiter teilen wie im Hub EINEN Controller und EINE Schreib-Queue */
	geteilt?: { ctl: SaveStatus; queue: ReturnType<typeof createPutQueue> }
): ReiterAufbau {
	let basis = start;
	const ctl = geteilt?.ctl ?? createController(start.id);
	const queue = geteilt?.queue ?? createPutQueue();
	const gemeinsam = {
		client,
		preset: () => basis,
		enqueueHubWrite: <T>(fn: () => Promise<T>) => queue.enqueue(fn),
		onCompareUpdate: (p: ComparePreset) => {
			basis = p;
		},
		saveController: ctl
	};

	const zustand: Record<string, unknown> = {};
	hydrateAlarmFieldsFromPreset(zustand, start, []);
	const speicherung = erstelleAlarmeVergleichSpeicherung({ ...gemeinsam, zustand });
	return {
		zustand,
		ctl,
		speicherung,
		basis: () => basis,
		aendern() {
			zustand.radarAlertEnabled = !(zustand.radarAlertEnabled as boolean);
		},
		leeren() {
			zustand.metricAlertLevels = {};
		}
	};
}

/**
 * Zwei-Tab-Konflikt im Kern nachgestellt (Issue #2375, Test 6): Tab B hat den
 * Vergleich geladen (ETag bekannt), Tab A ändert danach den NAMEN, B speichert
 * eine eigene Reiter-Änderung ⇒ 412 ⇒ „Nochmal speichern" (`retryConflict`).
 * Der Ersatz-Server mergt wie Go. Installiert und entfernt ihn selbst
 * (verschachtelungsfest über einem ggf. schon installierten fakeTripServer).
 */
export async function konfliktMitFremdemNamen(
	reiter: Reiter,
	id: string
): Promise<{
	server: GoMergeServer;
	aufbau: ReiterAufbau;
	erster: MitschnittEintrag;
	retryRumpf: Record<string, unknown>;
	zustandNach412: string;
}> {
	clearEtagRegistry();
	const server = createGoMergeServer({ [id]: vollerVergleich(id) });
	server.install();
	try {
		await api.get(`/api/compare/presets/${id}`);
		server.fremdSchreiben(id, { name: 'Fremd von A' });
		const aufbau = reiterAufbau(reiter, vollerVergleich(id) as unknown as ComparePreset);
		aufbau.aendern();
		aufbau.speicherung.aenderungMelden();
		await aufbau.ctl.flush();
		const erster = server.mitschnitt.filter((e) => e.method === 'PUT')[0];
		const zustandNach412 = aufbau.ctl.state;
		await aufbau.ctl.retryConflict();
		const retry = server.mitschnitt.filter((e) => e.method === 'PUT').at(-1)!;
		return { server, aufbau, erster, retryRumpf: retry.anfrage as Record<string, unknown>, zustandNach412 };
	} finally {
		server.restore();
	}
}
