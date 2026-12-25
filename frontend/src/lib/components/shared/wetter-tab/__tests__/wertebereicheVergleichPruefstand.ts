// Gemeinsamer Prüfstand aus den Wertebereiche-Speichertests im Ortsvergleich
// (Issue #2276 Scheibe S3, Epic #2345). KEINE Testdatei (kein `.test.ts`) —
// nur Aufbauhilfen.
//
// Issue #3741: mit dem toten Wertebereiche-Speicherer entfielen die Aufbauhilfen
// ohne Importeur (Preset-Fixture, Hub-Hydration, Bedienungs-Nachbau, Korridor-Leser).
// Es bleibt der Controller-Aufbau (Importeure: zustellungSpeicherung.test.ts,
// kanalStilSpeicherung.test.ts).

import { SaveStatus } from '../../../../stores/saveStatusStore.svelte.ts';

/** Echte SaveStatus-Instanz ohne Konstruktor (Runen-Felder, s. saveStatus.test.ts),
 *  MIT Kennung {typ:'vergleich', id} — sonst läuft `retryConflict()` leer. */
export function createController(id: string): SaveStatus {
	const inst = Object.create(SaveStatus.prototype) as SaveStatus;
	const f = inst as unknown as Record<string, unknown>;
	f.state = 'idle';
	f.savedAt = null;
	f.error = null;
	f._timer = null;
	f._pendingFn = null;
	f._inflight = null;
	f._lastFailed = null;
	f._unresolvedError = null;
	f._tripId = id;
	f._resourceKind = 'vergleich';
	return inst;
}
