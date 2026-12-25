// Issue #2521 S1 — Lookup-Map fuer Infobox-Texte.
// Spec: docs/specs/modules/begriff_erklaerung_infobox.md (Entscheidung 1).
//
// Die Texte werden ueber eine Map indexiert mit Kontext und Reiter gewaehlt,
// NICHT ueber neue Kontext-Verzweigungen (Ratsche
// context_herkunft_zweige_eingefroren). `t()` interpoliert nicht, deshalb
// gibt es je Kontext einen vollstaendigen Katalogschluessel.
import type { MessageKey } from '$lib/i18n';

export type InfoboxKontext = 'route' | 'vergleich';
export type InfoboxAbschnitt = 'wetter-metriken' | 'wertebereiche' | 'versand' | 'wegpunkte' | 'wetter' | 'zustellung';

// Issue #2794 S3a: die Anlege-Schritte `wetter`/`zustellung` zeigen bis Teil-PR 3/S3b
// die Texte ihrer bisherigen Bausteine (Metrik-Auswahl bzw. Versand) — kein neuer Text.
const INFOBOX_KEYS: Record<InfoboxKontext, Partial<Record<InfoboxAbschnitt, MessageKey>>> = {
	route: {
		'wetter-metriken': 'info.wetter-metriken.route',
		wertebereiche: 'info.wertebereiche.route',
		versand: 'info.versand.route',
		wegpunkte: 'info.wegpunkte.route',
		wetter: 'info.wetter-metriken.route',
		zustellung: 'info.versand.route'
	},
	vergleich: {
		'wetter-metriken': 'info.wetter-metriken.vergleich',
		wertebereiche: 'info.wertebereiche.vergleich',
		versand: 'info.versand.vergleich',
		wetter: 'info.wetter-metriken.vergleich',
		zustellung: 'info.versand.vergleich'
	}
};

/** Katalogschluessel der Infobox fuer Kontext und Reiter (undefined = keine Infobox). */
export function infoboxKey(context: InfoboxKontext, reiter: InfoboxAbschnitt): MessageKey | undefined {
	return INFOBOX_KEYS[context]?.[reiter];
}
