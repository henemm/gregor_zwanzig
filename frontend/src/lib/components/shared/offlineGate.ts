// offlineGate — Issue #2131 (AC-9, AC-10, AC-11).
// Spec: docs/specs/modules/pwa_offline_ansicht_letzter_stand.md, Abschnitt H.
//
// Reine Funktion nach dem Vorbild `alarme-tab/premiumSmsAlarmGate.ts`:
// Eingang ist ein Zustand, Ausgang `{ disabled, hint }`. Kein Netz-, kein
// DOM-Zugriff — node:testbar.
//
// Zwei Sperrgruende, bewusst getrennt gefuehrt:
//   * `ausSpeicher` — die Ansicht stammt aus dem Gerätespeicher. Jeder
//     Schreibversuch darauf waere ohnehin unzustellbar; das steht schon im
//     HTML, ein Laufzeit-Netzcheck ist dafuer nicht noetig.
//   * `offline` — das Netz ist nachweislich weg, obwohl die Ansicht live
//     geladen wurde (AC-11).
//
// Das gesperrte Element bleibt SICHTBAR und traegt seine Begruendung
// (ADR-0034: kennzeichnen statt weglassen) — versteckt waere vorgespiegelte
// Abwesenheit statt ehrlicher Sperre.

import { tr } from '../../i18n/index.ts';

export interface OfflineGate {
	/** Bedienelement gesperrt. */
	disabled: boolean;
	/** Begruendung der Sperre; `null`, wenn bedienbar. */
	hint: string | null;
	/**
	 * Dieselbe Begruendung in Kurzform, fuer den Hinweis AN der Bedien-Gruppe
	 * (AC-9: „tragen jeweils eine sichtbare Begruendung"). Der volle Satz steht
	 * einmal oben; ihn an jeder der mehreren Dutzend Gruppen zu wiederholen
	 * waere unlesbar und verdeckte genau die Elemente, die er erklaert.
	 */
	kurz: string | null;
}

export interface Verbindungszustand {
	offline?: boolean;
	ausSpeicher?: boolean;
}

/**
 * Katalogschluessel der Sperr-Texte (#3791, ADR-0104): die Texte selbst stehen
 * im Katalog (`messages/{de,en}/layout.json`), aufgeloest wird beim Ableiten,
 * damit die Oberflaechensprache gilt.
 */
/** AC-9: die Ansicht kommt aus dem Gerätespeicher. */
export const OFFLINE_HINT_AUS_SPEICHER = 'bausteine.offline.hint_aus_speicher';

/** AC-11: live geladen, dann Netzverlust. */
export const OFFLINE_HINT_NETZ_WEG = 'bausteine.offline.hint_netz_weg';

/** Kurzform am Element (AC-9), Fall „Ansicht aus dem Gerätespeicher". */
export const OFFLINE_KURZ_AUS_SPEICHER = 'bausteine.offline.kurz_aus_speicher';

/** Kurzform am Element (AC-9), Fall „Netz weg" (AC-11). */
export const OFFLINE_KURZ_NETZ_WEG = 'bausteine.offline.kurz_netz_weg';

export function deriveOfflineGate(
	zustand: Verbindungszustand | null | undefined
): OfflineGate {
	// Kein Zustand: es gibt keinen dritten, unbekannten Fall — der Store setzt
	// beide Werte synchron beim Start. Ein fehlendes Argument ist deshalb ein
	// Programmfehler des Aufrufers und wird als „nicht gesperrt" behandelt,
	// nicht als Sperre der gesamten Oberflaeche.
	if (!zustand) return { disabled: false, hint: null, kurz: null };
	if (zustand.ausSpeicher === true) {
		return {
			disabled: true,
			hint: tr(OFFLINE_HINT_AUS_SPEICHER),
			kurz: tr(OFFLINE_KURZ_AUS_SPEICHER)
		};
	}
	if (zustand.offline === true) {
		return {
			disabled: true,
			hint: tr(OFFLINE_HINT_NETZ_WEG),
			kurz: tr(OFFLINE_KURZ_NETZ_WEG)
		};
	}
	return { disabled: false, hint: null, kurz: null };
}
