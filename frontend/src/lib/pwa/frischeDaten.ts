// Issue #4127 (PWA-05) — frische Daten bei Rueckkehr in die App.
// Vorbild: event-planer:paula/web/app.js#frisch (Baustein frisch.js, unveraendert).
//
// Bei Rueckkehr (sichtbar, Fokus, online) und alle 30 s fragt die App den Dienst
// nur „gibt es Neues?" (GET /api/stand). Erst wenn der Stand gestiegen ist, werden
// die Seitendaten neu geladen (invalidateAll) — ohne Neuladen der Seite. Waehrend
// eine Eingabe offen ist oder eine Speicherung aussteht, wartet das Neuzeichnen
// (hoechstens eine Sekunde nach Ende der Eingabe). Der Stand beim Start ist der
// Ausgangsstand und zeichnet nichts neu.
//
// Bewusst svelte-frei, damit der Ablauf ohne Layout pruefbar ist: alles
// Umgebungsabhaengige kommt als Parameter herein.

import { frischHalten } from './frisch.js';
import type { FrischDaten } from './frisch.d';

export interface FrischeDatenAbhaengigkeiten {
	/** Fragt den Dienst nach dem Stand der Nutzerdaten. */
	standHolen: () => Promise<FrischDaten>;
	/** Laedt die Daten der aktuellen Seite neu (invalidateAll). */
	neuLaden: () => void | Promise<unknown>;
	/** Wahr, solange eine Speicherung ausssteht oder laeuft. */
	speicherungOffen?: () => boolean;
	/** Ort der Eingabepruefung; Vorgabe: das globale document. */
	dokument?: Pick<Document, 'activeElement' | 'querySelector'>;
	takt?: number;
}

/** Wahr, solange der Nutzer in einem Feld steht oder ein Fenster offen ist. */
export function eingabeOffen(
	dok: Pick<Document, 'activeElement' | 'querySelector'>
): boolean {
	const a = dok.activeElement as HTMLElement | null;
	if (a) {
		const tag = a.tagName;
		if (tag === 'INPUT' || tag === 'TEXTAREA' || tag === 'SELECT' || a.isContentEditable) return true;
	}
	return dok.querySelector('dialog[open], [role="dialog"]') !== null;
}

export async function starteFrischeDaten(d: FrischeDatenAbhaengigkeiten) {
	const dok = d.dokument ?? document;
	// Ausgangsstand VOR dem Start des Bausteins holen: was die Seite jetzt zeigt, gilt
	// als aktuell. Scheitert das (Start ohne Netz), beginnt der Baustein bei -1 — dann
	// folgt beim ersten Erfolg einmal ein harmloses Neuladen der Daten.
	let basis = -1;
	try {
		basis = (await d.standHolen()).stand;
	} catch {
		/* Start ohne Netz: Baustein fragt beim naechsten Anlass von selbst */
	}
	return frischHalten({
		holen: () => d.standHolen(),
		uebernehmen: () => {
			void d.neuLaden();
		},
		stoert: () => eingabeOffen(dok) || (d.speicherungOffen?.() ?? false),
		stand: basis,
		takt: d.takt
	});
}
