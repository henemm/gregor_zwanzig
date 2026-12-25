// Die vom PO freigegebenen deutschen Texte (Spec begriff_erklaerung_infobox.md,
// Abschnitt „Festgelegte Texte") als LITERALE.
//
// Absicht: Die Tests duerfen ihre Soll-Texte NICHT aus dem Katalog lesen, den sie
// pruefen — sonst bestaetigt sich der Katalog selbst. Aendert jemand einen Text
// in de.json, wird der Test rot, bis die Freigabe nachgezogen ist.

import type { InfoboxAbschnitt } from '../infoboxKeys.ts';

export type Kontext = 'route' | 'vergleich';

/** `info.<reiter>.<kontext>` -> freigegebener Text. */
export const INFO_TEXTE: Record<string, string> = {
	'info.wetter-metriken.route':
		'Kannst du überspringen — Standard: die vom System vorgewählten Wetter-Metriken.',
	'info.wetter-metriken.vergleich':
		'Kannst du überspringen — Standard: die vom System vorgewählten Metriken, dazu Stundenverlauf und 3-Tages-Ausblick (beide an).',
	'info.wertebereiche.route':
		'Kannst du überspringen — Standard: keine Wertebereiche, im Briefing wird nichts hervorgehoben.',
	'info.wertebereiche.vergleich':
		'Kannst du überspringen — Standard: die Wertebereiche werden aus dem Aktivitätsprofil vorbelegt.',
	'info.versand.route':
		'Kannst du überspringen — Standard: E-Mail, Morgen-Briefing um 07:00 Uhr und Abend-Briefing um 18:00 Uhr.',
	'info.versand.vergleich':
		'Kannst du überspringen — Standard: E-Mail, Morgen-Briefing um 07:00 Uhr, kein Enddatum.',
	'info.wegpunkte.route': 'Kannst du überspringen — Standard: keine zusätzlichen Wegpunkte.'
};

/** Die Infobox-Schluessel je Kontext (Pflichtreiter bewusst nicht dabei). Seit #1743 ist
 *  `versand` kein Reiter mehr, sondern ein ABSCHNITT im Reiter Wetter-Metriken — der Schluessel
 *  bleibt; in welchem Reiter er steht, sagt `REITER_DES_ABSCHNITTS`. */
export const REITER_MIT_INFOBOX: Record<Kontext, string[]> = {
	route: ['wetter-metriken', 'wertebereiche', 'versand', 'wegpunkte'],
	vergleich: ['wetter-metriken', 'wertebereiche', 'versand']
};

/** Issue #1743 (AC-19/AC-22): der Reiter, in dem der Infobox-Schluessel beim Anlegen offen ist.
 *  Der Typ `InfoboxAbschnitt` (nach der Umbenennung) wird hier bewusst referenziert — svelte-check
 *  bewacht damit die Umbenennung (AC-22). */
// Issue #2794 S3a (Spec feat_2794_s3a_teil2_leiste.md AC-6): die Infobox-Schluessel bleiben, die
// Anlege-Schritte heissen jetzt Wetter (Metriken, Wertebereiche) und Zustellung (Versand).
export const REITER_DES_ABSCHNITTS: Record<InfoboxAbschnitt, string> = {
	'wetter-metriken': 'wetter',
	wertebereiche: 'wetter',
	versand: 'zustellung',
	wegpunkte: 'wegpunkte',
	wetter: 'wetter',
	zustellung: 'zustellung'
};

export const PFLICHTREITER: Record<Kontext, string[]> = {
	route: ['route', 'etappen'],
	vergleich: ['vergleich', 'orte']
};
