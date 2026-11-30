// Issue #3358 (Spec feat_3196_trip_tempo_etappen.md, AC-7): beim ANLEGEN eines Trips folgt die
// Vorlagen-Vorbelegung im Reiter Wetter der gewaehlten Fortbewegung. Reine Funktion, kein Netz,
// kein Browser-Import (laeuft unter node --experimental-strip-types). Die Zuordnung stammt
// unveraendert aus dem frueheren WeatherMetricsTab (Issue #932, #3196).

import type { Fortbewegung, Tempo } from '../../../types.ts';

export const FORTBEWEGUNG_ZU_VORLAGE: Record<Fortbewegung, string> = {
	fuss: 'alpen-trekking',
	rad: 'radtour',
	mtb: 'radtour',
	ski: 'skitouren'
};

/**
 * Vorlagen-ID zur Fortbewegung; `null`, wenn kein Tempo gesetzt ist, die Fortbewegung unbekannt
 * ist oder die Vorlage im Katalog fehlt (dann bleibt die Vorbelegung, wie sie ist).
 */
export function vorlageFuerFortbewegung(tempo: Tempo | undefined | null, vorlagen: Record<string, unknown>): string | null {
	const id = tempo ? FORTBEWEGUNG_ZU_VORLAGE[tempo.fortbewegung] : undefined;
	return id && id in vorlagen ? id : null;
}
