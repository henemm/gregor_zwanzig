// Issue #4127 (PWA-05) — woanders geaenderten Trip/Ortsvergleich in eine offene
// Detailseite uebernehmen, ohne Eingaben zu stoeren und ohne den If-Match-Schutz
// auszuhebeln: Daten und Speicherstempel wechseln nur GEMEINSAM.

import { getMitFassung } from '../api.ts';
import { getKnownEtag, legeStempelZurueck } from '../etagRegistry.ts';

export interface FremdeFassung<T> {
	id: string;
	path: string;
	/** Wahr, solange getippt wird, ein Fenster offen ist oder Speicherungen ausstehen. */
	belegt: () => boolean;
	/** `neuAufbauen` ist falsch, wenn der Server nur den bereits bekannten Stand liefert. */
	uebernehmen: (daten: T, neuAufbauen: boolean) => void;
	takt?: number;
}

/** Holt und uebernimmt, sobald frei; versucht es sonst erneut. Liefert den Abbruch. */
export function uebernehmeSobaldFrei<T>(f: FremdeFassung<T>): () => void {
	let beendet = false;
	let uhr: ReturnType<typeof setTimeout> | undefined;
	const spaeter = () => {
		uhr = setTimeout(versuch, f.takt ?? 1000);
	};
	async function versuch(): Promise<void> {
		if (beendet) return;
		if (f.belegt()) return spaeter();
		const vorher = getKnownEtag(f.id);
		try {
			const frisch = await getMitFassung<T>(f.path);
			if (beendet) return;
			if (!frisch.inRegistry) return spaeter();
			if (f.belegt()) {
				// Nicht uebernommen: alten Stempel behalten, sonst ueberschriebe die
				// gerade begonnene Eingabe die fremde Aenderung ohne Konfliktmeldung.
				legeStempelZurueck(f.id, vorher);
				return spaeter();
			}
			f.uebernehmen(frisch.daten, frisch.etag !== vorher);
		} catch {
			// Abgebrochene Antwort: `send` kann den Stempel schon uebernommen haben.
			legeStempelZurueck(f.id, vorher);
			spaeter();
		}
	}
	void versuch();
	return () => {
		beendet = true;
		clearTimeout(uhr);
	};
}
