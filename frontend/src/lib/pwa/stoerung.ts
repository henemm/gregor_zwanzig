// Issue #4128 (PWA-07, Epic #4125) — „Kein Netz“ und „Dienst gestört“ trennen.
// Spec: docs/specs/modules/pwa_dienst_gestoert.md, Abschnitt A.
//
// Reine Weiche ohne Browser-Abhaengigkeit: der Service Worker entscheidet hier,
// ob eine Serverantwort als Dienststoerung gilt. Die Unterscheidung beruht auf
// dem Status der Antwort (Vorbild `netz.js`, PWA-06): ein Netzfehler hat gar
// keinen Status und bleibt Sache der Offline-Seite.

/** Was der Service Worker mit einer Antwort der Positivliste (Regel 2) tut. */
export type AntwortWahl = 'durchreichen' | 'abgelegt' | 'stoerung';

/** `true` genau fuer ganzzahlige Status 500–599. */
export function istDienstStoerung(status: number): boolean {
	return Number.isInteger(status) && status >= 500 && status <= 599;
}

/**
 * Regel 2: unter 500 durchreichen; bei Dienststoerung hat ein abgelegter
 * Stand Vorrang (wie ohne Netz), sonst die Stoerungsseite.
 */
export function antwortWahl({
	status,
	hatAbgelegt
}: {
	status: number;
	hatAbgelegt: boolean;
}): AntwortWahl {
	if (!istDienstStoerung(status)) return 'durchreichen';
	return hatAbgelegt ? 'abgelegt' : 'stoerung';
}
