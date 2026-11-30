// Issue #2276 Scheibe S3 (Epic #2345) — Speicherweg des Wertebereiche-Reiters
// im Ortsvergleich-Hub. Der Reiter speichert SELBST über den Speicher-Controller
// der Seite (schedule/flush/retryConflict), wie Alarme (S2) und die Trip — der
// zweite Weg (Wrapper `.hub-corridor-wrap` + `<svelte:window onpointerup>` →
// alte Hub-Commit-Funktion) ist entfallen.
//
// Spec: docs/specs/modules/rework_2276_s3_wertebereiche.md
//
// AC-7: dieses Modul lädt zur Laufzeit NICHT die Compare-Hub-Klebeschicht
// (aufgeloest in Issue #2276 S6f) — aus `compare/` kommen nur Typen.
// Nutzlast-Baustein ist `buildComparePresetSavePayload` (Design Punkt 2 + 9).
//
// Kein Browser-/SvelteKit-Import — lauffähig unter node --experimental-strip-types.

import type { ActivityProfile, ComparePreset, Corridor } from '../../../types.ts';
import type { IdealRange } from './corridorEditorState.ts';
import type { SaveFn, SaveStatus } from '../../../stores/saveStatusStore.svelte.ts';
import { merkeNutzlast } from '../../../stores/nutzlastStand.ts';
import type { PutClient } from '../tripSpeicherung.ts';
import { buildComparePresetSavePayload, waehleEigenfelder } from '../../compare/compareEditorSave.ts';
import { materializeActiveMetricKeys } from '../weather-metrics-tab/compareMetricOrder.ts';

/** Plain-Snapshot der 4 persistenzrelevanten Wertebereiche-Felder. */
export interface CorridorSnapshot {
	corridors: Corridor[];
	idealRanges: Record<string, IdealRange>;
	activeMetricKeys: string[];
	metricAlertLevels: Record<string, string>;
}

/** Wizard-Zustand, den der Wertebereiche-Reiter liest/schreibt (Teilmenge von
 *  `CompareFeldsatz`, compareEditorSave.ts:568 — bewusst locker typisiert, kein Laufzeit-Import). */
export type WertebereicheZustand = object;

function felder(ws: WertebereicheZustand): Record<string, unknown> {
	return ws as Record<string, unknown>;
}

/** Aktueller Wertebereiche-Stand von `ws` als entkoppelte Kopie (JSON-Rundreise
 *  löst Svelte-$state-Proxies auf). `activeMetricKeys` materialisiert (#1366). */
export function corridorSnapshotAus(ws: WertebereicheZustand): CorridorSnapshot {
	const f = felder(ws);
	return merkeRoh(f, JSON.parse(
		JSON.stringify({
			corridors: f.corridors ?? [],
			idealRanges: f.idealRanges ?? {},
			activeMetricKeys: materializeActiveMetricKeys((f.activeMetricKeys as string[] | null | undefined) ?? null),
			metricAlertLevels: f.metricAlertLevels ?? {}
		})
	) as CorridorSnapshot);
}

/**
 * EINZIGE Erzeugerin der Wertebereiche-Nutzlast: Voll-Spread über `preset`
 * (Go-Merge mergt `display_config` nur auf Ebene 1), die vier Korridor-Felder
 * aus `current` — `metricAlertLevels` LIVE aus dem Zustand (AC-3), nie aus
 * einer eingefrorenen Preset-Kopie. Alle übrigen Felder laufen durch dieselben
 * Rückfälle wie der abgeschaffte Hub-PUT-Pfad (Lesenormalisierung #1373).
 */
export function baueWertebereichNutzlast(
	preset: ComparePreset,
	current: CorridorSnapshot
): { url: string; body: ComparePreset } {
	const displayConfig = (preset.display_config as Record<string, unknown>) ?? {};
	const voll = buildComparePresetSavePayload(preset, {
		name: preset.name,
		activityProfile: (preset.profil as ActivityProfile) ?? null,
		pickedIds: preset.location_ids ?? [],
		region: (displayConfig.region as string) ?? '',
		idealRanges: current.idealRanges,
		activeMetricKeys: current.activeMetricKeys,
		metricAlertLevels: current.metricAlertLevels,
		channelThresholds: preset.alert_channel_thresholds as Record<string, string> | undefined,
		corridors: current.corridors,
		// #3276: keine Altschluessel (hourly_/outlook_*) mehr durchreichen.
		hourlyEnabled: preset.hourly_enabled,
		dayWindowStartHour: preset.day_window_start_hour ?? undefined,
		dayWindowEndHour: preset.day_window_end_hour ?? undefined
	});
	// Issue #2375: NUR die Wertebereiche-Eigenfelder. `ideal_ranges` wird IMMER
	// gesendet (auch `{}`) — buildComparePresetSavePayload lässt leere weg, ein
	// weggelassener Schlüssel bliebe beim Go-Merge wirkungslos (Lösch-Semantik).
	return waehleEigenfelder(voll, ['corridors'], ['active_metrics', 'metric_alert_levels'], {
		ideal_ranges: current.idealRanges
	});
}

/**
 * Liefert `null`, wenn sich der Wertebereiche-Snapshot seit dem letzten
 * gespeicherten Stand NICHT verändert hat (kein unnötiger PUT), sonst die
 * fertige Nutzlast. `before === null` ⇒ der aktuelle Stand ist die Baseline.
 */
export function flushPendingCorridorSave(
	preset: ComparePreset,
	current: CorridorSnapshot,
	before: CorridorSnapshot | null
): { url: string; body: ComparePreset } | null {
	const baseline = before ?? current;
	if (JSON.stringify(current) === JSON.stringify(baseline)) return null;
	return baueWertebereichNutzlast(preset, current);
}

/**
 * Diff-basierter Rollback (Design Punkt 5): ein Feld wird nur zurückgesetzt,
 * wenn `ws` noch exakt den Wert trägt, den DIESER gescheiterte Vorgang
 * gesendet hat — ein zwischenzeitlicher Alarme-Edit an `metricAlertLevels`
 * überlebt.
 */
export function rollbackCorridorSnapshot(
	ws: WertebereicheZustand,
	before: CorridorSnapshot,
	attempted: CorridorSnapshot
): void {
	const target = felder(ws);
	const aktuell = corridorSnapshotAus(ws);
	for (const field of ['corridors', 'idealRanges', 'activeMetricKeys', 'metricAlertLevels'] as const) {
		if (JSON.stringify(aktuell[field]) === JSON.stringify(attempted[field])) {
			target[field] = field === 'activeMetricKeys' && rohAuswahl.has(before) ? rohAuswahl.get(before) : before[field];
		}
	}
}

export interface WertebereicheVergleichSpeicherungOptionen {
	client: PutClient;
	zustand: WertebereicheZustand;
	/** Basis — als Getter, damit sie ERST bei Ausführung in der Queue gelesen wird. */
	preset: () => ComparePreset;
	/** Hub-Queue (`hubPutQueue.enqueue`) — Serialisierung mit den Nachbar-Reitern. */
	enqueueHubWrite: <T>(fn: () => Promise<T>) => Promise<T>;
	/** Basis-Rückmeldung nach Erfolg (`currentPreset` im Hub). */
	onCompareUpdate: (antwort: ComparePreset) => void;
	saveController: SaveStatus;
}

/**
 * Orchestrierung des Wertebereiche-Speicherns im Ortsvergleich (Muster
 * `erstelleAlarmeVergleichSpeicherung`, S2). Anfangs-Baseline = der Stand von
 * `zustand` beim Erzeugen (nach der Hydration, Design Punkt 6).
 *
 * `aenderungMelden()`: ohne Unterschied zur Baseline wird ein eigener, noch
 * ausstehender Vorgang verworfen — sonst `schedule(SaveFn)`. Die SaveFn liest
 * Basis und Stand erst bei Ausführung in der Queue, reicht `init` (keepalive)
 * an den PUT durch (AC-10), rollt nur bei Nicht-412 zurück (AC-5) und wirft den
 * Fehler weiter, damit der Controller `conflict`/`error` anzeigt.
 */
export function erstelleWertebereicheVergleichSpeicherung(opt: WertebereicheVergleichSpeicherungOptionen): {
	aenderungMelden(): void;
} {
	const { client, zustand, enqueueHubWrite, saveController } = opt;
	let zuletztGespeichert: CorridorSnapshot = corridorSnapshotAus(zustand);
	let eigenerVorgangAussteht = false;

	const saveFn: SaveFn = async (init) => {
		eigenerVorgangAussteht = false;
		await enqueueHubWrite(async () => {
			// Nachschieben im selben Vorgang (S2 F005): „Gespeichert" erst bei Server == UI.
			for (;;) {
				const current = corridorSnapshotAus(zustand);
				const before = zuletztGespeichert;
				const payload = flushPendingCorridorSave(opt.preset(), current, before);
				if (!payload) return;
				try {
					// Fix-Loop 3 (F201): die GESENDETE Nutzlast bleibt am Funktionsobjekt (Seitenstand-Fortschreibung bei 412).
					merkeNutzlast(saveFn, payload.body);
					const antwort = await client.put<ComparePreset>(payload.url, payload.body, init);
					zuletztGespeichert = current;
					opt.onCompareUpdate(antwort);
				} catch (e) {
					if ((e as { status?: number })?.status !== 412 && !saveController.imWiederholen) {
						rollbackCorridorSnapshot(zustand, before, current);
					}
					throw e;
				}
			}
		});
	};

	return {
		aenderungMelden(): void {
			const current = corridorSnapshotAus(zustand);
			if (JSON.stringify(current) === JSON.stringify(zuletztGespeichert)) {
				if (eigenerVorgangAussteht) {
					eigenerVorgangAussteht = false;
					saveController.cancel();
					saveController.markPristine();
				}
				return;
			}
			eigenerVorgangAussteht = true;
			saveController.schedule(saveFn);
		}
	};
}

/** Erzeugungs-Bedingung der Vergleichs-Speicherung im Editor (AC-9, AC-12):
 *  nur im Ortsvergleich-Hub (vergleich + Zustand + Basis + Controller). */
export function wertebereicheVergleichSpeicherungAktiv(p: {
	context: string;
	zustand: unknown;
	preset: unknown;
	saveController: unknown;
}): boolean {
	return p.context === 'vergleich' && !!p.zustand && !!p.preset && !!p.saveController;
}

/**
 * Issue #2276 S6d: Bruecke zwischen den WERTPROPS der Wertebereiche-Organismen
 * und diesem (unveraenderten) Speicherweg. Seit S6d halten
 * `CorridorEditor(Mobile).svelte` keine Wizard-Referenz mehr — sie reichen ihre
 * Props herein, und HIER, an genau einer Stelle, treffen Wertprops und
 * Speicherweg aufeinander.
 *
 * Gelesen wird IMMER frisch (`werte()` je Zugriff): ein einmal gebautes Objekt
 * saehe nach der ersten Aenderung veraltete Werte, und der Diff-Gate-Vergleich
 * fiele dann stumm aus — der Hub speicherte die vorletzte Fassung.
 * Geschrieben wird ausschliesslich vom diff-basierten Rollback
 * (`rollbackCorridorSnapshot`) — `setzen` meldet das an den Halter des Zustands
 * weiter; kein Bedienelement schreibt hierueber.
 *
 * Anders als `alarmZustandsBruecke` (S6c) braucht es hier KEINE Namensumleitung:
 * die vier Felder heissen im Speicherweg genauso wie die Wertprops
 * (`corridors`, `idealRanges`, `activeMetricKeys`, `metricAlertLevels`).
 *
 * PLATZIERUNG unterhalb Zeile 200 ist Pflicht, keine Vorliebe (Spec, Auflage
 * A2): weiter oben verschoebe sie den eingefrorenen Ratschen-Eintrag
 * `wertebereicheVergleichSpeicherung.ts:200` nach unten.
 */
export function corridorZustandsBruecke(
	werte: () => Record<string, unknown>,
	setzen?: (feld: string, wert: unknown) => void
): WertebereicheZustand {
	return new Proxy({} as WertebereicheZustand, {
		get: (_ziel, feld) => werte()[feld as string],
		set: (_ziel, feld, wert) => {
			setzen?.(feld as string, wert);
			return true;
		}
	});
}

/** Reiter des Ortsvergleich-Hubs, die SELBST über den einen Speicher-Platz des
 *  Controllers speichern (Design Punkt 4). Issue #2276 S4: 'wetter-metriken'
 *  ergaenzt (kombinierte Wetter-Metriken/Layout-Orchestrierung); S5: 'versand'
 *  (Versand-Reiter speichert seit dem Wegfall des Wrapper-Divs selbst). Issue #2287:
 *  Wertebereiche heisst jetzt in beiden Hubs `wertebereiche` (vormals `idealwerte`).
 *  Issue #1743: `versand` ist kein Reiter mehr — der Versand-Abschnitt gehoert zum
 *  Reiter `wetter-metriken` (beide Besitzer werden beim Verlassen gesendet). */
// Issue #2794 S3a: Reiter `wetter` (Metrik-Auswahl + Wertebereiche) und `zustellung`
// (Versand, Alarme, Zustellungs-Bloecke) ersetzen alarme/wertebereiche/wetter-metriken.
export const SELBST_SPEICHERNDE_VERGLEICH_REITER: readonly string[] = [
	'wetter',
	'zustellung'
];

/**
 * Generischer Flush-Guard vor dem Reiterwechsel (TripTabs-Muster): verlässt
 * der Nutzer einen selbst speichernden Reiter, wird dessen ausstehende
 * Änderung gesendet, BEVOR der Wechsel freigegeben wird (AC-4, S2 AC-6).
 */
export async function sichereSelbstSpeichererVorReiterwechsel(
	aktiverReiter: string,
	zielReiter: string,
	saveController?: SaveStatus
): Promise<void> {
	if (!SELBST_SPEICHERNDE_VERGLEICH_REITER.includes(aktiverReiter)) return;
	if (zielReiter === aktiverReiter || !saveController) return;
	await saveController.flush();
}

// #3067: Rohwert der Metrik-Auswahl je Schnappschuss (`null` = „nie eingestellt"), nur für den
// Rollback. Bewusst NICHT im Schnappschuss selbst: Änderungsvergleich und Nutzlast bleiben gleich.
const rohAuswahl = new WeakMap<CorridorSnapshot, unknown>();
function merkeRoh(f: Record<string, unknown>, snap: CorridorSnapshot): CorridorSnapshot {
	rohAuswahl.set(snap, Array.isArray(f.activeMetricKeys) ? [...(f.activeMetricKeys as string[])] : null);
	return snap;
}
