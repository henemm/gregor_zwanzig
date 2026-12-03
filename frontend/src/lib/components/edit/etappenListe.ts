// Issue #3007 (Epic #2913): Inhalte der Etappen-Listenzeile im Hub (Mockup Fassung 3, viewEtappen
// Z. 577-587): „E{n} · Start → Ziel“, Zweitzeile „x km · ↑y m“, Meta „Gehzeit h:mm“.
// Reine Funktionen ohne DOM; Texte über die übergebene Katalogfunktion (`$t`) in der Nutzersprache.
// Gehzeit aus der vorhandenen Rechnung des Editors (computeArrivalTimes mit dem Trip-Tempo, DAV #3196), damit sie
// mit den Ankunftszeiten der Wegpunkte übereinstimmt (AC-11).
// Spec: docs/specs/modules/feat_3007_etappen_orte_listen.md (AC-10 bis AC-12).
import type { Stage, Tempo } from '$lib/types';
import type { Lang, MessageKey } from '$lib/i18n';
import { computeHeaderStats } from '../email-preview/headerStats.ts';
import { computeArrivalTimes, istGueltigesGrundtempo, stageTempo } from '../../utils/naismith.ts';
import { isPauseStage } from '../shared/wizardHelpers.ts';

type Katalog = (key: MessageKey, params?: Record<string, string | number>) => string;

export interface EtappenZeile {
	titel: string;
	zweitzeile?: string;
	meta?: string;
	/** Issue #3197: Etappe trägt ein gültiges eigenes Grundtempo. */
	eigenesTempo?: boolean;
	/** Issue #3197: Knopf „Tempo ändern“ (nur Etappe mit Wegpunkten, Pausentag ohne). */
	tempoAendern?: boolean;
	/** Issue #16: Häkchen „Nacht nach dieser Etappe überwachen“ (nur Etappe mit Wegpunkten) und sein Stand. */
	nachtWacheMoeglich?: boolean;
	nachtWache?: boolean;
}

function zahl(lang: Lang, wert: number, nachkomma: number): string {
	const loc = lang === 'en' ? 'en-GB' : 'de-DE';
	return new Intl.NumberFormat(loc, { minimumFractionDigits: nachkomma, maximumFractionDigits: nachkomma }).format(wert);
}

const minuten = (hhmm: string): number => Number(hhmm.slice(0, 2)) * 60 + Number(hhmm.slice(3));

/** Gehzeit in Minuten: letzte minus erste Ankunft (über Mitternacht fortgezählt); null ohne Strecke. */
export function gehzeitMinuten(stage: Stage, tempo: Tempo): number | null {
	const ankunft = computeArrivalTimes(stage, stage.start_time, tempo);
	if (ankunft.length < 2) return null;
	const d = minuten(ankunft[ankunft.length - 1]) - minuten(ankunft[0]);
	return d < 0 ? d + 24 * 60 : d;
}

/** `h:mm` (Protokollform, in beiden Sprachen gleich). */
export function dauerText(min: number): string {
	return `${Math.floor(min / 60)}:${String(min % 60).padStart(2, '0')}`;
}

/** Zweitzeile „x km · ↑y m“ (AC-12): fehlt ein Teil, entfällt nur er (kein verwaistes „·“);
 *  fehlen beide, keine Zweitzeile. Maßgeblich ist der angezeigte, gerundete Wert.
 *  #3527: auch Quelle der Handy-Etappenkarte (StageCardM), damit das Zahlformat sprachrichtig ist. */
export function kennzahlen(stage: Stage, lang: Lang, t: Katalog): string | undefined {
	const s = computeHeaderStats(stage);
	const hatKm = Math.round(s.distanceKm * 10) > 0;
	const aufstieg = Math.round(s.ascentM);
	const km = zahl(lang, s.distanceKm, 1);
	const hoch = zahl(lang, aufstieg, 0);
	if (hatKm && aufstieg > 0) return t('trip.hub.etappe_kennzahlen', { km, aufstieg: hoch });
	if (hatKm) return `${km} km`;
	return aufstieg > 0 ? `↑${hoch} m` : undefined;
}

/** Zeileninhalt der Etappe an Position `index` (0-basiert). Pausentag: nur Titel.
 *  `tempo` ist das Trip-Tempo; die Gehzeit rechnet mit dem Etappen-Tempo (#3197). */
export function etappenZeile(stage: Stage, index: number, lang: Lang, t: Katalog, tripTempo: Tempo): EtappenZeile {
	const n = index + 1;
	const wps = stage.waypoints ?? [];
	if (isPauseStage(stage) || wps.length < 2) {
		const name = stage.name?.trim() || t('bausteine.etappe.pausentag');
		return { titel: t('trip.hub.etappe_titel_name', { n, name }) };
	}
	const titel = t('trip.hub.etappe_titel', { n, start: wps[0].name, ziel: wps[wps.length - 1].name });
	const dauer = gehzeitMinuten(stage, stageTempo(stage, tripTempo));
	const meta = dauer === null ? undefined : t('trip.hub.etappe_gehzeit', { dauer: dauerText(dauer) });
	return {
		titel,
		zweitzeile: kennzahlen(stage, lang, t),
		meta,
		eigenesTempo: istGueltigesGrundtempo(stage.grundtempo_kmh),
		tempoAendern: true,
		nachtWacheMoeglich: true,
		nachtWache: stage.night_watch === true
	};
}

/** Fix-Runde 3 (#3007, Adversary F002): Aufteilung der Listenzeilen um den offenen Editor.
 *  `vor` = Zeilen bis einschließlich der offenen (ohne offene Zeile: alle), `nach` = alle übrigen
 *  in Reihenfolge; zusammen genau `stages`, keine Zeile doppelt oder verloren. */
export function etappenAufteilung<T>(stages: readonly T[], offenIndex: number): { vor: T[]; nach: T[] } {
	if (offenIndex < 0 || offenIndex >= stages.length) return { vor: [...stages], nach: [] };
	return { vor: stages.slice(0, offenIndex + 1), nach: stages.slice(offenIndex + 1) };
}
