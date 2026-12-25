// Issue #2276 Scheibe S3 (Epic #2345) — Reiterwechsel-Guard des Ortsvergleich-Hubs.
// Verlässt der Nutzer einen selbst speichernden Reiter, wird dessen ausstehende
// Änderung über den Speicher-Controller der Seite gesendet, bevor der Wechsel
// freigegeben wird (Aufrufer: CompareTabs.svelte).
//
// Issue #3741: die frühere Wertebereiche-Speicherung dieses Moduls ist entfernt;
// der Wertebereiche-Reiter speichert über wetterTabSpeicherung.ts.
//
// Kein Browser-/SvelteKit-Import — lauffähig unter node --experimental-strip-types.

import type { SaveStatus } from '../../../stores/saveStatusStore.svelte.ts';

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
