// #4129 (PWA-09): Speichern bleibt bei offener Bildschirmtastatur sichtbar.
// Vorbild: event-planer:paula/web/app.js#tastaturMessen. iOS und Android legen die
// Tastatur ueber die Seite; die Seite (Layout-Viewport) behaelt ihre Hoehe, nur der
// sichtbare Ausschnitt (visualViewport) schrumpft. Ein Fuss mit `position: sticky;
// bottom: 0` haengt dann hinter der Tastatur. Hier wird der verdeckte Streifen
// gemessen und als `--tastatur` (px) an <html> gesetzt; der Fuss rueckt um ihn hoch.

export interface SichtMasse {
	/** window.innerHeight (Layout-Viewport) */
	innerHeight: number;
	/** visualViewport.height */
	height: number;
	/** visualViewport.offsetTop */
	offsetTop: number;
	/** visualViewport.scale */
	scale: number;
}

/**
 * Wie viele px am unteren Rand verdeckt die Tastatur? 0 = keine Anpassung.
 * Nur bei fokussiertem Eingabefeld, ohne Pinch-Zoom, und nur wenn wirklich eine
 * Tastatur-Hoehe fehlt (> 120 px); bleibt kaum Hoehe uebrig (Handy quer), bleibt
 * alles, wie es ist.
 */
export function tastaturAbstand(m: SichtMasse, feldFokus: boolean): number {
	const fehlt = m.innerHeight - m.height;
	const an = feldFokus && m.scale < 1.05 && fehlt > 120 && m.height > 300;
	return an ? Math.max(0, Math.round(m.innerHeight - m.height - m.offsetTop)) : 0;
}

const EINGABE = 'input, textarea, select, [contenteditable=""], [contenteditable="true"]';

/** Misst fortlaufend und setzt `--tastatur`. Gibt die Abmeldefunktion zurueck. */
export function starteTastaturMessung(win: Window, doc: Document): () => void {
	const sicht = win.visualViewport;
	if (!sicht) return () => {};
	const messen = () => {
		const aktiv = doc.activeElement;
		const fokus = !!aktiv && aktiv.matches?.(EINGABE) === true;
		const px = tastaturAbstand(
			{ innerHeight: win.innerHeight, height: sicht.height, offsetTop: sicht.offsetTop, scale: sicht.scale },
			fokus
		);
		doc.documentElement.style.setProperty('--tastatur', px + 'px');
	};
	const ereignisse = ['resize', 'scroll'] as const;
	for (const e of ereignisse) sicht.addEventListener(e, messen);
	doc.addEventListener('focusin', messen);
	doc.addEventListener('focusout', messen);
	messen();
	return () => {
		for (const e of ereignisse) sicht.removeEventListener(e, messen);
		doc.removeEventListener('focusin', messen);
		doc.removeEventListener('focusout', messen);
		doc.documentElement.style.removeProperty('--tastatur');
	};
}
