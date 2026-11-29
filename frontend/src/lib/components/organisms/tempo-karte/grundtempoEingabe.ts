// #3527 AC-2a (Adversary F001/F005): strikte Eingabe des Grundtempos im Textfeld der Tempo-Karte.
// Das Feld ist type=text (sprachrichtiges Komma, Mockup „4,0 km/h“), daher prüft diese reine Funktion
// selbst: nur Ziffern mit höchstens einem Dezimaltrenner (Komma oder Punkt), gerundet auf die angezeigte
// Genauigkeit (0,1), innerhalb des erlaubten Bereichs. Anzeige und gespeicherter Wert sind so gleich.
// Spec: docs/specs/modules/feat_3527_optik_paket.md (AC-2a).
import type { Tempo } from '$lib/types';
import { MIN_GRUNDTEMPO_KMH, MAX_GRUNDTEMPO_KMH } from '$lib/utils/naismith';

const MUSTER = /^\d+([.,]\d+)?$/;

/** Gerundeter Grundtempo-Wert (0,1) oder null, wenn die Eingabe ungültig oder außerhalb des Bereichs ist. */
export function parseGrundtempo(roh: string): number | null {
	const s = roh.trim();
	if (!MUSTER.test(s)) return null;
	const v = Math.round(Number(s.replace(',', '.')) * 10) / 10;
	if (!Number.isFinite(v) || v < MIN_GRUNDTEMPO_KMH || v > MAX_GRUNDTEMPO_KMH) return null;
	return v;
}

/** Sprachrichtige Anzeige mit einer Nachkommastelle („4,0“ / „4.0“). */
export function formatGrundtempo(kmh: number, locale: string): string {
	return new Intl.NumberFormat(locale === 'en' ? 'en-GB' : 'de-DE', {
		minimumFractionDigits: 1,
		maximumFractionDigits: 1
	}).format(kmh);
}

/**
 * Handler für change/blur am Grundtempo-Feld: übernimmt eine gültige Eingabe (onchange mit gerundetem
 * Wert) und schreibt in jedem Fall den gültigen, formatierten Wert zurück ins Feld.
 */
export function grundtempoEingabe(
	feld: { value: string },
	tempo: Tempo,
	locale: string,
	onchange?: (tempo: Tempo) => void
): void {
	const v = parseGrundtempo(feld.value);
	if (v === null) {
		feld.value = formatGrundtempo(tempo.grundtempo_kmh, locale);
		return;
	}
	feld.value = formatGrundtempo(v, locale);
	if (v !== tempo.grundtempo_kmh) onchange?.({ ...tempo, grundtempo_kmh: v });
}
