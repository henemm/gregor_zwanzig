// Issue #2793 S2b (Spec feat_2793_s2_alarm_stufenwechsel.md §6): Vorlagen-Rueckfall eines
// Abos, von shared/wetter-tab/vorlageName.ts benutzt. Die nur lesbare Tabelle „Alarm ab" des
// alten Alarme-Bausteins ist mit #3969 geloescht; die Stufe zeigt der Reiter Wetter (ampelModell.ts).
//
// Reine Funktion, EIN Code fuer Trip und Vergleich (context="route"|"vergleich").
// Kein Browser-/SvelteKit-Import — lauffaehig unter node --experimental-strip-types.

const PROFIL_ZU_VORLAGE: Record<string, string> = { summer_trekking: 'alpen-trekking' };
export const STANDARD_VORLAGE = 'allgemein';

type AmpelLike = { template?: unknown; metrics?: Record<string, { alarm_ab?: unknown } | null> } | null | undefined;
export type VorlagenAmpeln = Record<string, AmpelLike>;

/** Vorlagen-ID wie Python `app.ampel._aufloesen`: `ampel.template` ->
 *  Trip `preset_name` -> Vergleichs-`profil` -> „allgemein". Unbekannte IDs
 *  fallen auf „allgemein" (die Vorlagenliste kennt der Aufrufer). */
export function vorlageIdFuer(
	ampel: AmpelLike,
	presetName: string | null | undefined,
	profil: string | null | undefined,
	bekannt: VorlagenAmpeln
): string {
	const kandidaten: unknown[] = [ampel?.template, presetName];
	if (profil) {
		const key = String(profil).trim().toLowerCase();
		kandidaten.push(PROFIL_ZU_VORLAGE[key] ?? key);
	}
	for (const k of kandidaten) {
		if (typeof k === 'string' && k) return k in bekannt ? k : STANDARD_VORLAGE;
	}
	return STANDARD_VORLAGE;
}
